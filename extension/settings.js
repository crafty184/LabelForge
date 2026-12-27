const $ = (id) => document.getElementById(id);
function say(text) {
  const status = document.querySelector("[role=status]");
  status.textContent = text;
  if (text) status.scrollIntoView({ block: "nearest" });
}
const setupTab = ["#setup", "#ready"].includes(location.hash);
document.documentElement.classList.toggle("tab", setupTab);
// Accept what people paste: no scheme, a trailing slash or a page path.
function typedOrigin(value) {
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(value))
    value =
      (/^(localhost|\d+(\.\d+){3})([:/]|$)/i.test(value)
        ? "http://"
        : "https://") + value;
  return localOrigin(new URL(value).origin);
}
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
  const { draft } = await chrome.storage.session.get("draft");
  $("address").value = draft || server || "";
  $("remove").hidden = !server;
  $("mode").textContent = server ? "Connected" : "Local mode";
  $("privacyNote").textContent = server
    ? "Confirm before sending any label."
    : "No server needed. No label history.";
  $("serverInfo").textContent =
    server ||
    "Optional. Amazon and most labels print without it. A server can save labels and find ones the extension cannot.";
  $("configure").textContent = server
    ? "Manage connection"
    : "Connect a server";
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
  await chrome.storage.session.remove(["connection", "draft"]);
}
async function connect(save) {
  const remember = $("remember").checked;
  let origin;
  try {
    origin = typedOrigin($("address").value.trim());
  } catch {
    return say(
      lanHTTP
        ? "Use an HTTPS address or http:// with localhost or a private IPv4 address."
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
      throw Error("Unsupported LabelForge Server version.");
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
      showStep("ready");
    }
    say(
      (save ? "Connected to " : "Test successful · ") +
        "LabelForge Server v" +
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
    $("remove").hidden = !server;
  }
}
$("address").oninput = () =>
  chrome.storage.session.set({ draft: $("address").value });
$("configure").onclick = async () => {
  const url = chrome.runtime.getURL("settings.html#setup");
  // Return to a setup tab that is already open instead of starting over.
  const [open] = await chrome.runtime.getContexts({
    contextTypes: ["TAB"],
    documentUrls: [url],
  });
  if (open) {
    await chrome.tabs.update(open.tabId, { active: true });
    await chrome.windows.update(open.windowId, { focused: true });
  } else await chrome.tabs.create({ url });
  window.close();
};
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

function show(id) {
  say("");
  for (const pane of document.querySelectorAll("section"))
    pane.hidden = pane.id !== id;
  for (const button of document.querySelectorAll("nav button")) {
    if (button.dataset.view === (id === "setup" ? "settings" : id))
      button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
}
for (const button of document.querySelectorAll("[data-view]"))
  button.onclick = () => show(button.dataset.view);

$("start").onclick = async () => {
  await chrome.tabs.create({ url: chrome.runtime.getURL("preview.html") });
  window.close();
};

async function toolbar() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  // Programmatic openPopup does not grant activeTab. Match our own preview
  // context without requesting access to the user's other tabs.
  const [ownPage] = tab
    ? await chrome.runtime.getContexts({
        contextTypes: ["TAB"],
        tabIds: [tab.id],
        frameIds: [0],
      })
    : [];
  if (
    ownPage?.documentUrl?.split("#")[0] ===
    chrome.runtime.getURL("preview.html")
  ) {
    show("settings");
    return;
  }
  if (!/^(https?|file):/.test(tab?.url || "")) return;
  const run = (action) => chrome.runtime.sendMessage({ action, tabId: tab.id });
  $("hint").textContent = "Checking for a shipping label…";
  if (await run("detect")) return window.close();
  $("hint").textContent =
    "Screen selection captures the visible tab. Crop it in preview before printing.";
  $("capture").disabled = false;
  $("capture").onclick = async () => {
    $("capture").disabled = true;
    if (await run("capture")) return window.close();
    $("capture").disabled = false;
    say("Reopen LabelForge on the page you want to capture.");
  };
}
// The address tells the dropdown whether this tab is still on the setup form.
function showStep(id) {
  history.replaceState(null, "", "#" + id);
  show(id);
  if (id === "ready") {
    pinned();
    document.querySelector("#ready h1").focus();
  }
}
async function pinned() {
  $("pin").hidden = (await chrome.action.getUserSettings()).isOnToolbar;
}
chrome.action.onUserSettingsChanged.addListener(pinned);
$("edit").onclick = () => showStep("setup");
$("done").onclick = async () =>
  chrome.tabs.remove((await chrome.tabs.getCurrent()).id);
if (setupTab) showStep(location.hash.slice(1));
else toolbar();
