// Persistent credentials, when explicitly requested, are extension-page only.
chrome.storage.local.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" });
// Runs in the tab's isolated world, never in the page's JavaScript environment.
function readLabel(amazon) {
  const candidates = [...document.images].filter((img) => {
    const { naturalWidth: w, naturalHeight: h } = img;
    if (!img.getClientRects().length || !w || !h) return false;
    if (amazon) return img.alt === "Return Mailing Label";
    return (
      /shipping label|mailing label|return label/i.test(img.alt) &&
      !/slip|authorization/i.test(img.alt) &&
      Math.min(w, h) >= 400 &&
      Math.abs(Math.max(w, h) / Math.min(w, h) - 1.5) < 0.15
    );
  });
  if (candidates.length !== 1) return null;
  const img = candidates[0];
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  if (canvas.width * canvas.height > 16000000) return null;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(img, 0, 0);
  try {
    const data = canvas.toDataURL("image/png");
    if (data.length < 26000000)
      return { data, kind: amazon ? "Amazon mailing label" : "Label image" };
  } catch {
    /* Cross-origin image. Offer a manual selection. */
  }
  return null;
}

// One-use handoff. Never store pixels, PDF bytes or return URLs on disk.
const jobs = new Map();
async function openPreview(job) {
  const key = crypto.randomUUID();
  jobs.set(key, job);
  setTimeout(() => jobs.delete(key), 30000);
  await chrome.tabs.create({
    url: chrome.runtime.getURL("preview.html#" + key),
  });
}
async function capture(tab, button = false) {
  try {
    const url = new URL(tab.url);
    const amazon =
      url.origin === "https://www.amazon.com" &&
      url.pathname.startsWith("/spr/returns/label/");
    if (
      button &&
      (!amazon ||
        !(await chrome.permissions.contains({
          origins: ["https://www.amazon.com/*"],
        })))
    )
      return false;
    if (!/^https?:$/.test(url.protocol) && url.protocol !== "file:")
      throw Error();
    const [answer] = await chrome.scripting
      .executeScript({
        target: { tabId: tab.id },
        func: readLabel,
        args: [amazon],
      })
      .catch(() => []);
    if (answer?.result) {
      await openPreview(answer.result);
      return true;
    }
    if (button) return false;
    const current = async () =>
      (await chrome.tabs.query({ active: true, windowId: tab.windowId }))[0]
        ?.id === tab.id;
    if (!(await current())) return false;
    const data = await chrome.tabs.captureVisibleTab(tab.windowId, {
      format: "png",
    });
    if (!(await current())) return false;
    await openPreview({
      data,
      kind: "Screen selection",
      select: true,
      pdf:
        /^https?:$/.test(url.protocol) && /\.pdf$/i.test(url.pathname)
          ? url.href
          : null,
    });
    return true;
  } catch {
    if (!button)
      await openPreview({
        error:
          "Open a label in a regular browser tab and try again, or choose a file.",
      });
    return false;
  }
}
chrome.action.onClicked.addListener((tab) => capture(tab));
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (sender.id !== chrome.runtime.id) return;
  if (
    msg.amazon &&
    sender.tab &&
    sender.frameId === 0 &&
    sender.url.startsWith("https://www.amazon.com/spr/returns/label/")
  ) {
    capture(sender.tab, true).then(reply);
    return true;
  }
  if (
    sender.url === chrome.runtime.getURL("preview.html#" + msg.key) &&
    jobs.has(msg.key)
  ) {
    reply(jobs.get(msg.key));
    jobs.delete(msg.key);
  }
});
