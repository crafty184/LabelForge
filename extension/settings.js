const $ = (id) => document.getElementById(id);
const say = (text) =>
  (document.querySelector("[role=status]").textContent = text);
const amazon = { origins: ["https://www.amazon.com/*"] };

if (!lanHTTP)
  $("transportNote").textContent =
    "Use HTTPS for a network server. HTTP works only on this computer via localhost or 127.0.0.1.";
let enabled = false,
  server;
async function load() {
  const config = await connection();
  server = config?.server;
  $("key").value = "";
  $("key").placeholder = server
    ? "Connected · paste a key to replace"
    : "Paste a new key here";
  $("remember").checked = !!(await chrome.storage.local.get("connection"))
    .connection;
  $("address").value = server || "";
  $("remove").disabled = !server;
  enabled =
    (await chrome.permissions.contains(amazon)) &&
    (await chrome.scripting.getRegisteredContentScripts({ ids: ["amazon"] }))
      .length > 0;
  $("toggle").textContent = enabled
    ? "Disable Amazon button"
    : "Enable Amazon button";
}
$("toggle").onclick = async () => {
  if (!enabled && !(await chrome.permissions.request(amazon)))
    return say("Access declined.");
  await chrome.scripting
    .unregisterContentScripts({ ids: ["amazon"] })
    .catch(() => {});
  if (enabled) await chrome.permissions.remove(amazon);
  else
    await chrome.scripting.registerContentScripts([
      {
        id: "amazon",
        matches: ["https://www.amazon.com/spr/returns/label/*"],
        js: ["amazon.js"],
      },
    ]);
  await load();
  say("Reload any open Amazon return pages for the change to take effect.");
};

async function forget() {
  await chrome.storage.local.remove(["server", "connection"]);
  await chrome.storage.session.remove("connection");
}
async function connect(save) {
  const remember = $("remember").checked;
  let origin;
  try {
    origin = localOrigin($("address").value.trim());
  } catch {
    return say(
      lanHTTP
        ? "Use an HTTPS address or http:// with localhost or a private IPv4 address, without a path."
        : "Use an HTTPS server or HTTP on this computer (localhost or 127.0.0.1).",
    );
  }
  const entered = $("key").value.trim();
  if (entered && !/^lf_[A-Za-z0-9_-]{43}$/.test(entered))
    return say("Paste the complete device key from Settings → Security.");
  if (!entered && server !== origin)
    return say("Enter a new key for this server.");
  if (
    origin.startsWith("http:") &&
    !confirm(
      "Send your API key to " +
        origin +
        " over unencrypted HTTP? Continue only on a trusted network.",
    )
  )
    return;
  const granted = await chrome.permissions.request(access(origin));
  if (!granted) return say("Access declined.");
  const previous = await connection();
  const key = entered || (previous?.server === origin && previous.key);
  const config = { server: origin, key };
  let keep = origin === previous?.server;
  try {
    say("Connecting…");
    const status = await requestAPI(config, "status");
    if (status.app !== "LabelForge" || status.api !== 1)
      throw Error("Unsupported LabelForge version.");
    if (save) {
      await forget();
      await (remember ? chrome.storage.local : chrome.storage.session).set({
        connection: config,
      });
      keep = true;
      if (
        previous &&
        previous.server !== origin &&
        new URL(previous.server).hostname !== new URL(origin).hostname
      )
        await chrome.permissions.remove(access(previous.server));
      await load();
    }
    say(
      (save ? "Connected to " : "Test successful · ") +
        "LabelForge v" +
        status.version +
        (save
          ? remember
            ? " · Saved on this computer"
            : " · Session only"
          : " · Click Connect to use this server."),
    );
  } catch (err) {
    say(err.message);
  } finally {
    if (!keep) await chrome.permissions.remove(access(origin)).catch(() => {});
  }
}
async function runConnection(save) {
  const controls = document.querySelectorAll("button,input");
  controls.forEach((input) => (input.disabled = true));
  try {
    await connect(save);
  } finally {
    controls.forEach((input) => (input.disabled = false));
    $("remove").disabled = !server;
  }
}
$("test").onclick = () => runConnection(false);
document.querySelector("form").onsubmit = (event) => {
  event.preventDefault();
  return runConnection(true);
};
$("remove").onclick = async () => {
  const old = server;
  await forget();
  const removed =
    !old || (await chrome.permissions.remove(access(old)).catch(() => false));
  await load();
  say(
    "Disconnected. Revoke the key on the server if you no longer use it." +
      (removed ? "" : " Review remaining site permissions in Chrome."),
  );
};
window.onunhandledrejection = () =>
  say("Check Chrome permissions and try again.");
load();
