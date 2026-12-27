// Only trusted extension pages call this client. No page scripts or cookies.
const lanHTTP = chrome.runtime
  .getManifest()
  .optional_host_permissions.includes("http://*/*");
function localOrigin(value) {
  const url = new URL(value);
  const privateHost =
    /^(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)$/.test(
      url.hostname,
    );
  if (
    (!lanHTTP &&
      url.protocol === "http:" &&
      !["127.0.0.1", "localhost"].includes(url.hostname)) ||
    url.href !== url.origin + "/" ||
    url.hostname === "www.amazon.com" ||
    !/^[a-z0-9.-]+$/.test(url.hostname) ||
    url.hostname.includes("..") ||
    !(url.protocol === "https:" || (url.protocol === "http:" && privateHost))
  )
    throw Error();
  return url.origin;
}
const access = (origin) => ({ origins: [origin + "/*"] });
async function connection() {
  const { connection: session } =
    await chrome.storage.session.get("connection");
  if (session) return session;
  return (await chrome.storage.local.get("connection")).connection;
}
async function requestAPI({ server, key }, path, body, signal) {
  if (localOrigin(server) !== server || !/^lf_[A-Za-z0-9_-]{43}$/.test(key))
    throw Error("Check the address and API key.");
  if (!(await chrome.permissions.contains(access(server))))
    throw Error("Allow this host in LabelForge settings.");
  const timeout = new AbortController();
  const cancel = () => timeout.abort();
  signal?.throwIfAborted();
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, body ? 70000 : 10000);
  try {
    const response = await fetch(server + "/api/v1/" + path, {
      method: body ? "POST" : "GET",
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      referrerPolicy: "no-referrer",
      signal: timeout.signal,
      headers: { "X-API-Key": key },
      body,
    });
    if (response.status === 401)
      throw Error("Check the device key and whether the API is enabled.");
    if (response.status === 403)
      throw Error("Check allowed clients, server address and proxy settings.");
    if (response.status === 422)
      throw Error("Could not process the document. Check the file or crop.");
    if (response.status === 413)
      throw Error("Too large. Choose a file up to 20 MiB.");
    if (response.status === 409) return await response.json();
    if (response.status === 507)
      throw Error("Your LabelForge Server history is full. Clear older labels there.");
    if (response.status === 503 || response.status === 429)
      throw Error(
        "Server busy. Wait for the other label to finish and try again.",
      );
    if (response.status === 404 || response.status === 405)
      throw Error(
        "API not found. Check the server address and update LabelForge Server to 0.7.0 or newer.",
      );
    if (!response.ok)
      throw Error(
        "Server returned " +
          response.status +
          ". Check the server version or try again.",
      );
    return await response.json();
  } catch (err) {
    if (timeout.signal.aborted)
      throw Error(
        "Request timed out. Check that LabelForge Server is running and reachable.",
      );
    if (err instanceof TypeError || err instanceof SyntaxError)
      throw Error(
        "Could not reach LabelForge Server. Check the address, certificate and network access.",
      );
    throw err;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
async function parseInApp(server, blob, signal) {
  if (blob.size > 20 * 1048576)
    throw Error("Choose a smaller file (20 MiB maximum).");
  const config = await connection();
  if (!config || config.server !== server)
    throw Error("Connection changed. Reopen Settings.");
  const { labels } = await requestAPI(config, "parse", blob, signal);
  if (!Array.isArray(labels))
    throw Error("Unexpected response from LabelForge Server.");
  if (labels.length !== 1) return { count: labels.length };
  if (
    typeof labels[0]?.png !== "string" ||
    !labels[0].png.startsWith("iVBOR") ||
    labels[0].png.length > 28000000
  )
    throw Error("Invalid label image from server.");
  const { png, ready, box, angle } = labels[0];
  // The whole image without a turn means the crop was already right.
  const unchanged =
    angle === 0 &&
    Array.isArray(box) &&
    box.length === 4 &&
    box.every((v, i) => Math.abs(v - (i < 2 ? 0 : 1)) < 0.01);
  return { count: 1, png, ready, unchanged };
}
