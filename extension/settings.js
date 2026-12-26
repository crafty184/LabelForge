const $ = (id) => document.getElementById(id);
const say = (text) =>
  (document.querySelector("[role=status]").textContent = text);
const amazon = { origins: ["https://www.amazon.com/*"] };
const access = (origin) => ({ origins: [origin + "/*"] });
let enabled = false,
  server;
async function load() {
  ({ server } = await chrome.storage.local.get("server"));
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
function localOrigin(value) {
  const url = new URL(value);
  if (
    url.protocol !== "http:" ||
    url.href !== url.origin + "/" ||
    !/^(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)$/.test(
      url.hostname,
    )
  )
    throw Error();
  return url.origin;
}
document.querySelector("form").onsubmit = async (event) => {
  event.preventDefault();
  let origin;
  try {
    origin = localOrigin($("address").value);
  } catch {
    return say(
      "Use http://localhost or a private IPv4 address with the port and no path.",
    );
  }
  if (!(await chrome.permissions.request(access(origin))))
    return say("Access declined.");
  if (server && server !== origin)
    await chrome.permissions.remove(access(server));
  await chrome.storage.local.set({ server: origin });
  await load();
  say("Saved. Return to your preview to open a label.");
};
$("remove").onclick = async () => {
  await chrome.permissions.remove(access(server));
  await chrome.storage.local.remove("server");
  await load();
  say("Server disconnected.");
};
window.onunhandledrejection = () =>
  say("Could not change permissions. Check Chrome extension settings.");
load();
