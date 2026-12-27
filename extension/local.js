// Each scan has a fresh heap, a time limit and a bounded input.
let scanner,
  suggestion,
  sheet,
  pageIndex = 1,
  sheetTask,
  renderTask;
function stopScan() {
  scanner?.terminate();
  scanner = null;
  suggestion = null;
  $("accept").hidden = true;
  $("scan").textContent = "";
  $("scan").classList.remove("uncertain");
}
function closeSheet() {
  renderTask?.cancel();
  sheetTask?.destroy().catch(() => {});
  sheetTask = renderTask = sheet = null;
  $("pages").hidden = true;
}
function miniature(source, limit) {
  const scale = Math.min(1, limit / Math.max(source.width, source.height));
  const thumb = document.createElement("canvas");
  thumb.width = Math.max(1, Math.round(source.width * scale));
  thumb.height = Math.max(1, Math.round(source.height * scale));
  const context = thumb.getContext("2d", { willReadFrequently: true });
  context.drawImage(source, 0, 0, thumb.width, thumb.height);
  return context.getImageData(0, 0, thumb.width, thumb.height);
}
// Look for paired rectangular edges around decoded marks, including dashed
// borders and white paper on a dark background. Ambiguous matches stay manual.
function findFrame(source, hits) {
  const { width: w, height: h, data } = miniature(source, 900);
  const rows = new Float32Array(h),
    cols = new Float32Array(w);
  for (let y = 1; y < h; y++)
    for (let x = 1; x < w; x++) {
      const i = (y * w + x) * 4;
      if (Math.abs(data[i] - data[i - 4]) > 65) cols[x]++;
      if (Math.abs(data[i] - data[i - w * 4]) > 65) rows[y]++;
    }
  function peaks(values) {
    const best = [];
    for (const [, i] of Array.from(values, (v, i) => [v, i]).sort(
      (a, b) => b[0] - a[0],
    )) {
      if (values[i] < 12 || best.length === 26) break;
      if (best.every((n) => Math.abs(i - n) > 4)) best.push(i);
    }
    return best.sort((a, b) => a - b);
  }
  const xs = peaks(cols),
    ys = peaks(rows);
  let best = null,
    score = 0;
  for (const l of xs)
    for (const r of xs) {
      if (r - l < 100) continue;
      for (const t of ys)
        for (const b of ys) {
          const W = r - l,
            H = b - t;
          if (H < 100 || Math.abs(Math.max(W, H) / Math.min(W, H) - 1.5) > 0.18)
            continue;
          const sides = [cols[l] / H, cols[r] / H, rows[t] / W, rows[b] / W];
          if (Math.min(...sides) < 0.18) continue;
          const inside = hits.filter((hit) =>
            hit.points.every(
              ([x, y]) =>
                x * w >= l - 2 &&
                x * w <= r + 2 &&
                y * h >= t - 2 &&
                y * h <= b + 2,
            ),
          );
          if (!inside.length) continue;
          const rank =
            inside.length * 5 +
            sides.reduce((n, v) => n + Math.min(1, v), 0) +
            (W * H) / (w * h);
          if (rank > score) {
            score = rank;
            best = [l / w, t / h, (W + 1) / w, (H + 1) / h];
          }
        }
    }
  return best;
}
function scan(auto = false, detect = false) {
  stopScan();
  if (!original || !canvas.width) return;
  const input = miniature(canvas, 2400);
  const worker = (scanner = new Worker("scan.js"));
  if (auto && !selecting) {
    $("print").disabled = $("save").disabled = $("keep").disabled = true;
    document.body.classList.remove("ready");
  }
  $("scan").textContent = "Checking barcodes on this device…";
  const timer = setTimeout(() => finish(null), 12000);
  function finish(hits) {
    clearTimeout(timer);
    if (scanner !== worker) return;
    worker.terminate();
    scanner = null;
    if (auto && !selecting) {
      $("print").disabled = $("save").disabled = false;
      document.body.classList.add("ready");
      offerHelp();
    }
    if (!hits?.length) {
      $("scan").classList.add("uncertain");
      $("scan").textContent = hits
        ? "No readable barcode found. Check the crop or zoom in."
        : "Barcode check unavailable. Review manually.";
      return;
    }
    const carriers = new Set(hits.map((h) => h.carrier).filter(Boolean));
    if (original.carrier) carriers.add(original.carrier);
    const carrier = carriers.size === 1 ? [...carriers][0] + " likely · " : "";
    const angles = new Set(hits.filter((h) => h.linear).map((h) => h.angle));
    const angle = angles.size === 1 ? [...angles][0] : 0;
    const portrait = canvas.height >= canvas.width;
    if (auto && !selecting && angle && portrait === (angle === 180)) {
      draw(copy(), 0, 0, canvas.width, canvas.height, angle);
      controls();
    }
    $("scan").textContent =
      carrier +
      hits.length +
      " barcode" +
      (hits.length === 1 ? "" : "s") +
      " readable" +
      (angles.size > 1 ? " · Check rotation" : "");
    if (detect && selecting && !start) {
      suggestion = findFrame(canvas, hits);
      if (suggestion) {
        displayBox(suggestion);
        $("accept").hidden = false;
        say("Check the orange outline. Use it or drag a different selection.");
      }
    }
  }
  worker.onerror = () => finish(null);
  worker.onmessage = (event) => finish(event.data);
  worker.postMessage(input, [input.data.buffer]);
}
function displayBox(rectangle) {
  const [x, y, w, h] = rectangle.map((v) => v * 100 + "%");
  Object.assign($("box").style, { left: x, top: y, width: w, height: h });
  $("box").hidden = false;
}
function pdfCarrier(text) {
  const carriers = [
    ["USPS", /\bUSPS\b|United States Postal Service/i],
    ["UPS", /\bUPS\b|United Parcel Service/i],
    ["DHL", /\bDHL\b/i],
    ["FedEx", /\bFed\s?Ex\b|Federal Express/i],
  ];
  const found = carriers.filter(([, pattern]) => pattern.test(text));
  return found.length === 1 ? found[0][0] : "";
}
async function openSheet(file) {
  clear();
  const current = generation;
  say("Opening PDF locally…");
  try {
    const pdf = await import("./vendor/pdf.mjs");
    const data = await file.arrayBuffer();
    if (current !== generation) return;
    pdf.GlobalWorkerOptions.workerSrc = chrome.runtime.getURL(
      "vendor/pdf.worker.mjs",
    );
    sheetTask = pdf.getDocument({
      data,
      isEvalSupported: false,
      enableXfa: false,
      disableWorkerRendering: true,
      maxImageSize: 16000000,
      disableAutoFetch: true,
      stopAtErrors: true,
      standardFontDataUrl: chrome.runtime.getURL("vendor/fonts/"),
      wasmUrl: chrome.runtime.getURL("vendor/wasm/"),
      useWorkerFetch: true,
      verbosity: 0,
    });
    const doc = await sheetTask.promise;
    if (current !== generation) return;
    if (doc.numPages > 50) {
      clear();
      say("Choose a PDF with 50 pages or fewer.");
      return;
    }
    sheet = doc;
    sourcePDF = file;
    await renderPage(1);
  } catch (err) {
    if (current !== generation) return;
    clear();
    say(
      err.name === "PasswordException"
        ? "Unlock this PDF before opening it."
        : "Could not render the PDF locally. Try a flattened PDF or capture a visible label.",
    );
  }
}
async function renderPage(number) {
  const current = ++generation;
  stopScan();
  renderTask?.cancel();
  original = null;
  selecting = false;
  controls();
  say("Rendering page " + number + "…");
  try {
    const page = await sheet.getPage(number);
    if (current !== generation) return;
    const unit = page.getViewport({ scale: 1 });
    const scale = Math.min(300 / 72, 3600 / Math.max(unit.width, unit.height));
    const viewport = page.getViewport({ scale });
    const face = document.createElement("canvas");
    face.width = Math.ceil(viewport.width);
    face.height = Math.ceil(viewport.height);
    if (!face.width || !face.height) throw Error();
    renderTask = page.render({
      canvasContext: face.getContext("2d"),
      viewport,
      annotationMode: 0,
    });
    await renderTask.promise;
    const text = (await page.getTextContent()).items
      .map((i) => i.str)
      .join(" ");
    page.cleanup();
    if (current !== generation) return;
    const img = new Image();
    img.src = face.toDataURL("image/png");
    await img.decode();
    if (current !== generation) return;
    pageIndex = number;
    const native =
      Math.abs(
        Math.max(unit.width, unit.height) / Math.min(unit.width, unit.height) -
          1.5,
      ) < 0.025;
    original = {
      img,
      kind: "PDF · Page " + number + " of " + sheet.numPages,
      select: !native,
      found: native,
      carrier: pdfCarrier(text),
    };
    $("pages").hidden = sheet.numPages === 1;
    $("prev").disabled = number === 1;
    $("next").disabled = number === sheet.numPages;
    reset();
  } catch {
    if (current === generation) {
      clear();
      say("Unable to render this page. Try a flattened PDF.");
    }
  }
}
