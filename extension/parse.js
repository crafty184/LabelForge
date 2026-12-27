// Only trusted extension pages call this client. No page scripts or cookies.
function localOrigin(value) {
  const url = new URL(value);
  const privateHost =
    /^(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)$/.test(
      url.hostname,
    );
  if (
    url.href !== url.origin + "/" ||
    url.hostname === "www.amazon.com" ||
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
    throw Error("Allow this host in Companion settings.");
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
    if (!response.ok)
      throw Error(
        "Server returned " +
          response.status +
          ". Check the server version or try again.",
      );
    return await response.json();
  } catch (err) {
    if (
      err instanceof TypeError ||
      err instanceof SyntaxError ||
      timeout.signal.aborted
    )
      throw Error(
        "Could not reach LabelForge. Check the address, certificate and network access.",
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
    throw Error("Unexpected response from LabelForge.");
  if (labels.length !== 1) return { count: labels.length };
  return { count: 1, png: labels[0].png, ready: labels[0].ready };
}
