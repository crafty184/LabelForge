// Use only the app's same-origin, read-only parsing route. No history or learning writes.
async function parseHere(origin, encoded) {
  if (
    location.origin !== origin ||
    location.pathname !== "/" ||
    !document.querySelector("input#files[type=file]") ||
    document.querySelector(".brand")?.textContent.trim() !== "LabelForge"
  )
    return null;
  const response = await fetch("/parse", {
    method: "POST",
    cache: "no-store",
    redirect: "error",
    referrerPolicy: "no-referrer",
    headers: {
      "X-LabelForge": "1",
      "X-Options": JSON.stringify({ limit: 50 }),
    },
    body: Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0)),
    signal: AbortSignal.timeout(65000),
  });
  if (!response.ok) return null;
  const result = await response.json();
  const labels = result.pages?.flatMap((page) => page.labels);
  if (!labels) return null;
  if (labels.length !== 1) return { count: labels.length };
  return { count: 1, png: labels[0].png, ready: labels[0].ready };
}
async function parseInApp(server, blob, signal) {
  if (blob.size > 20 * 1048576)
    throw Error("Choose a smaller file (20 MiB maximum).");
  const encoded = (await asData(blob)).split(",")[1];
  signal.throwIfAborted();
  const tab = await chrome.tabs.create({ url: server + "/", active: false });
  const close = () => chrome.tabs.remove(tab.id).catch(() => {});
  signal.addEventListener("abort", close, { once: true });
  try {
    for (let i = 0; i < 100; i++) {
      const state = await chrome.tabs.get(tab.id);
      if (state.status === "complete" && state.url === server + "/") {
        signal.throwIfAborted();
        const [answer] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: parseHere,
          args: [server, encoded],
        });
        return answer.result;
      }
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  } finally {
    signal.removeEventListener("abort", close);
    await close();
  }
}
