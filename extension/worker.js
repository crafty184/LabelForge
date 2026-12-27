// Persistent credentials, when explicitly requested, are extension-page only.
chrome.storage.local.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" });
// Runs in the tab's isolated world, never in the page's JavaScript environment.
function readLabel(amazon, selectedURL) {
  const shops = [
    [
      "walmart.com",
      "Walmart",
      /return.?shipping|shipping.?label|return.?label|carrier.?label/i,
    ],
    [
      "target.com",
      "Target",
      /return.?label|mailing.?label|ship.?label|return.?shipping/i,
    ],
    [
      "ebay.com",
      "eBay",
      /shipping.?label|postage.?label|return.?label|print.?label/i,
    ],
  ];
  const shop = shops.find(
    ([domain]) =>
      location.hostname === domain || location.hostname.endsWith("." + domain),
  );
  const tags = (img) =>
    [
      img.alt,
      img.title,
      img.getAttribute("aria-label"),
      img.getAttribute("data-testid"),
      img.id,
    ]
      .filter(Boolean)
      .join(" ");
  const candidates = [...document.images].filter((img) => {
    const { naturalWidth: w, naturalHeight: h } = img;
    if (!img.getClientRects().length || !w || !h) return false;
    if (selectedURL) return img.currentSrc === selectedURL;
    if (amazon) return img.alt === "Return Mailing Label";
    if (/slip|authorization|packing|qr.?code/i.test(tags(img))) return false;
    const matched = shop?.[2].test(tags(img));
    return (
      (matched || /shipping label|mailing label|return label/i.test(img.alt)) &&
      Math.min(w, h) >= 400 &&
      Math.abs(Math.max(w, h) / Math.min(w, h) - 1.5) < 0.15
    );
  });
  if (candidates.length !== 1) return null;
  const img = candidates[0];
  if (img.naturalWidth * img.naturalHeight > 16000000) return null;
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;

  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(img, 0, 0);
  try {
    const data = canvas.toDataURL("image/png");
    if (data.length < 26000000) {
      const carrier = ["UPS", "USPS", "FedEx", "DHL"].find((name) =>
        tags(img)
          .split(/[^a-z]+/i)
          .some((word) => word.toUpperCase() === name.toUpperCase()),
      );
      return {
        data,
        carrier,
        found: !selectedURL,
        kind: selectedURL
          ? "Selected image"
          : amazon
            ? "Amazon mailing label"
            : shop
              ? shop[1] + " label"
              : "Label image",
      };
    }
  } catch {
    /* Cross-origin image. Offer a manual selection. */
  }
  return null;
}

// One-use handoff. Never store pixels, PDF bytes or return URLs on disk.
const jobs = new Map();
async function openPreview(job) {
  const key = crypto.randomUUID();
  jobs.set(key, { job, until: Date.now() + 30000 });
  setTimeout(() => jobs.delete(key), 30000);
  await chrome.tabs.create({
    url: chrome.runtime.getURL("preview.html#" + key),
  });
}
async function capture(
  tab,
  button = false,
  selectedURL = null,
  detectOnly = false,
) {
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
        args: [amazon, selectedURL],
      })
      .catch(() => []);
    if (answer?.result) {
      await openPreview(answer.result);
      return true;
    }
    if (button || (detectOnly && !amazon && !/\.pdf$/i.test(url.pathname)))
      return false;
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
    if (!button && !detectOnly)
      await openPreview({
        error:
          "Open a label in a regular browser tab and try again, or choose a file.",
      });
    return false;
  }
}
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (sender.id !== chrome.runtime.id) return;
  if (
    sender.url === chrome.runtime.getURL("settings.html") &&
    ["detect", "capture"].includes(msg.action)
  ) {
    chrome.tabs
      .query({ active: true, lastFocusedWindow: true })
      .then(([tab]) => {
        if (!tab || tab.id !== msg.tabId) return false;
        return capture(tab, false, null, msg.action === "detect");
      })
      .then(reply, () => reply(false));
    return true;
  }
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
    const pending = jobs.get(msg.key);
    reply(Date.now() < pending.until ? pending.job : null);
    jobs.delete(msg.key);
  }
});

// No standing retailer grants. User invocation supplies temporary tab access.
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: "label-image",
      title: "Open image in LabelForge",
      contexts: ["image"],
    });
    chrome.contextMenus.create({
      id: "label-pdf",
      title: "Open PDF in LabelForge",
      contexts: ["link"],
      targetUrlPatterns: ["https://*/*.pdf*", "http://*/*.pdf*"],
    });
  });
});
chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === "label-image" && info.srcUrl)
    return capture(tab, false, info.srcUrl);
  if (info.menuItemId === "label-pdf" && info.linkUrl) {
    const target = new URL(info.linkUrl);
    if (
      ["http:", "https:"].includes(target.protocol) &&
      !target.username &&
      !target.password &&
      /\.pdf$/i.test(target.pathname)
    )
      return openPreview({ link: target.href });
  }
});
