const $ = (id) => document.getElementById(id);
const canvas = $("paper"),
  ctx = canvas.getContext("2d", { alpha: false });
let generation = 0,
  original,
  selecting,
  start,
  sourcePDF,
  pdfURL,
  request,
  server,
  // The label itself is showing, so there is nothing left for a server to find.
  found = false,
  saved = false;
function say(message) {
  $("notice").textContent = message;
}
// Tell people what happens to the label on screen.
function fate(text) {
  $("fate").textContent = original
    ? text || "Not saved. This label disappears when you close this tab."
    : "";
}
function controls() {
  const ready = !!original && !selecting;
  document.body.classList.toggle("ready", ready);
  canvas.classList.toggle("select", !!selecting);
  $("rotate").disabled = $("print").disabled = $("save").disabled = !ready;
  $("crop").disabled = !ready;
  $("reset").disabled = !original;
  for (const id of ["rotate", "crop", "reset", "choose", "original"]) {
    if (id === "choose" || id === "original") $(id).disabled = !!request;
    else if (request) $(id).disabled = true;
  }
  offerHelp();
  $("pages").inert = !!request;
  if (sheet) {
    $("prev").disabled = pageIndex <= 1 || !original;
    $("next").disabled = pageIndex >= sheet.numPages || !original;
  }
  if (!ready) $("details").textContent = "";
  $("frame").hidden = !original;
  $("empty").hidden = !!original || !!sourcePDF || !!pdfURL;
  $("browse").disabled = !!request;
  $("original").hidden = !pdfURL;
  $("box").hidden = true;
  start = null;
  if (ready) {
    const dpi = Math.round(Math.max(canvas.width / 4, canvas.height / 6));
    $("details").textContent =
      canvas.width + " × " + canvas.height + " pixels · " + dpi + " dpi at fit";
    say(
      canvas.width > canvas.height
        ? "Landscape image. Rotate if needed."
        : dpi < 200
          ? "Low resolution. Try zooming in and capturing again."
          : "",
    );
  } else if (selecting)
    say(
      "Drag around the entire label, including its white border. Only your selection can be sent or printed.",
    );
}
function offerHelp() {
  $("keep").hidden = !server;
  $("keep").disabled = !!request || !original || !!selecting || saved;
  $("keep").textContent = saved
    ? "Saved to LabelForge Server"
    : "Save to LabelForge Server";
  $("send").hidden = !!selecting;
  $("whole").hidden = !sourcePDF;
  $("send").disabled = $("whole").disabled = !!request;
  $("help").hidden =
    !server || !original || found || ($("send").hidden && $("whole").hidden);
}
function clear() {
  closeSheet();
  stopScan();
  generation++;
  request?.abort();
  request = original = sourcePDF = pdfURL = selecting = null;
  canvas.width = canvas.height = 0;
  saved = false;
  $("kept").textContent = "";
  fate();
  $("kind").textContent = "Local preview";
  $("details").textContent = "";
  $("file").value = "";
  controls();
  say("Preview cleared. Capture another label or choose a file.");
}
function draw(img, x, y, w, h, rotation) {
  // Any change makes a different label from the one that was saved.
  saved = false;
  $("kept").textContent = "";
  fate();
  canvas.width = rotation % 180 ? h : w;
  canvas.height = rotation % 180 ? w : h;
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.translate(canvas.width / 2, canvas.height / 2);
  ctx.rotate((rotation * Math.PI) / 180);
  ctx.drawImage(img, x, y, w, h, -w / 2, -h / 2, w, h);
  ctx.restore();
}
function reset() {
  const { img, select, kind } = original;
  $("kind").textContent = kind;
  selecting = select;
  found = !!original.found;
  const angle = !select && img.naturalWidth > img.naturalHeight ? 90 : 0;
  draw(img, 0, 0, img.naturalWidth, img.naturalHeight, angle);
  controls();
  scan(true, select);
}
async function show(job) {
  const version = generation;
  const img = new Image();
  img.src = job.data;
  await img.decode();
  if (version !== generation) return;
  if (img.naturalWidth * img.naturalHeight > 25000000) throw Error();
  clear();
  original = {
    img,
    select: job.select,
    kind: job.kind,
    carrier: job.carrier,
    found: job.found,
  };
  pdfURL = job.pdf;
  reset();
}
function copy() {
  const temp = document.createElement("canvas");
  temp.width = canvas.width;
  temp.height = canvas.height;
  temp.getContext("2d").drawImage(canvas, 0, 0);
  return temp;
}
$("rotate").onclick = () => {
  draw(copy(), 0, 0, canvas.width, canvas.height, 90);
  controls();
  scan();
};
$("reset").onclick = reset;
$("crop").onclick = () => {
  stopScan();
  selecting = true;
  controls();
};
function point(e) {
  const r = canvas.getBoundingClientRect();
  return [
    Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)),
    Math.max(0, Math.min(1, (e.clientY - r.top) / r.height)),
  ];
}
function rect(e) {
  const [x, y] = point(e);
  return [
    Math.min(x, start[0]),
    Math.min(y, start[1]),
    Math.abs(x - start[0]),
    Math.abs(y - start[1]),
  ];
}
canvas.onpointerdown = (e) => {
  if (!selecting || !e.isPrimary) return;
  stopScan();
  $("box").hidden = true;
  canvas.setPointerCapture(e.pointerId);
  start = point(e);
};
canvas.onpointermove = (e) => {
  if (!start || !e.isPrimary) return;
  displayBox(rect(e));
};
canvas.onpointercancel = () => controls();
canvas.onpointerup = (e) => {
  if (start && e.isPrimary) applyCrop(rect(e));
};
$("accept").onclick = () => {
  if (suggestion) applyCrop(suggestion, true);
};
$("next").onclick = () => renderPage(pageIndex + 1);
$("prev").onclick = () => renderPage(pageIndex - 1);
function applyCrop(box, detected = false) {
  const [x, y, w, h] = box.map((v, i) =>
    Math.round(v * (i % 2 ? canvas.height : canvas.width)),
  );
  stopScan();
  controls();
  if (Math.min(w, h) < 40) return say("Select a larger area.");
  draw(copy(), x, y, w, h, w > h ? 90 : 0);
  selecting = false;
  found = detected;
  controls();
  scan(true);
}
$("print").onclick = () => window.print();
$("save").onclick = async () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await makePDF(canvas));
  link.download = "label.pdf";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  if (!saved) fate("Downloaded. You can close this tab.");
};
$("keep").onclick = async () => {
  if (!original || selecting || request || saved) return;
  const current = (request = new AbortController());
  const version = generation,
    target = server;
  const note = (text) => ($("kept").textContent = text);
  note("Saving…");
  const held = $("notice").textContent;
  controls();
  try {
    const { signal } = current;
    const { history } = await requestAPI(
      await connection(),
      "status",
      undefined,
      signal,
    );
    if (history === undefined)
      return note(
        "To save labels here, first update LabelForge Server to 0.7.2 or newer.",
      );
    if (!history) return historyOff(target);
    const label = JSON.stringify(await labelPixels(canvas));
    signal.throwIfAborted();
    const result = await requestAPI(
      await connection(),
      "history",
      new Blob([label], { type: "application/json" }),
      signal,
    );
    if (version !== generation) return;
    if (!result.saved) return historyOff(target);
    saved = true;
    note(
      "Saved. Find it under History in LabelForge Server for " +
        result.days +
        " days.",
    );
    fate("Saved to LabelForge Server. You can close this tab.");
  } catch (err) {
    if (!current.signal.aborted) note(err.message || "Could not save.");
  } finally {
    if (request === current) {
      request = null;
      controls();
      say(held);
    }
  }
};
function historyOff(target) {
  const open = document.createElement("a");
  open.href = target;
  open.target = "_blank";
  open.rel = "noopener noreferrer";
  open.textContent = "Open LabelForge Server";
  $("kept").replaceChildren(
    "To save labels, first turn on history on your server: Settings → General → Keep finished labels. Then try again. ",
    open,
  );
}
$("browse").onclick = $("choose").onclick = () => $("file").click();
document.ondragover = (e) => e.preventDefault();
document.ondrop = (e) => {
  e.preventDefault();
  if (request) return;
  if (e.dataTransfer.files.length !== 1)
    return say("Drop one PDF or image at a time.");
  choose(e.dataTransfer.files[0]);
};
async function choose(file) {
  const version = generation;
  if (!file || file.size > 20 * 1048576)
    return say("Choose a file up to 20 MiB.");
  if (
    file.type === "application/pdf" &&
    (await file.slice(0, 5).text()) === "%PDF-"
  ) {
    if (version !== generation) return;
    return openSheet(file);
  } else if (["image/png", "image/jpeg"].includes(file.type)) {
    const data = await asData(file);
    if (version === generation) await show({ data, kind: "Local image" });
  } else say("Choose a PDF, PNG or JPEG.");
}
$("file").onchange = () => choose($("file").files[0]);
$("original").onclick = async () => {
  const version = generation;
  let temporary;
  try {
    const target = new URL(pdfURL);
    if (
      !lanHTTP &&
      target.protocol !== "https:" &&
      !["127.0.0.1", "localhost"].includes(target.hostname)
    )
      return say("Choose a local copy of this PDF or use an HTTPS link.");
    if (
      !["http:", "https:"].includes(target.protocol) ||
      target.username ||
      target.password
    )
      throw Error();
    // Chrome blocks cross-site reads without a grant. Ask while the click is
    // still active and give back any access that was not already held.
    const site = access(target.origin);
    if (!(await chrome.permissions.contains(site))) {
      if (!(await chrome.permissions.request(site)))
        return say(
          "Access declined. Choose a local copy or drag around the label.",
        );
      temporary = site;
    }
    if (version !== generation) return;
    if (
      !confirm(
        "Request this PDF from " +
          target.origin +
          " without cookies? If the link requires sign-in, choose a local copy instead.",
      )
    )
      return;
    const r = await fetch(pdfURL, {
      redirect: "error",
      cache: "no-store",
      credentials: "omit",
      referrerPolicy: "no-referrer",
      signal: AbortSignal.timeout(10000),
    });
    if (
      !r.ok ||
      !r.headers.get("content-type")?.startsWith("application/pdf") ||
      Number(r.headers.get("content-length")) > 20 * 1048576
    )
      throw Error();
    const reader = r.body.getReader(),
      parts = [];
    let size = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > 20 * 1048576 || version !== generation) {
        await reader.cancel();
        throw Error();
      }
      parts.push(value);
    }
    if (version === generation)
      await choose(new Blob(parts, { type: "application/pdf" }));
  } catch {
    say(
      "Could not load this PDF. Choose a local copy or drag around the label.",
    );
  } finally {
    if (temporary)
      await chrome.permissions.remove(temporary).catch(() => false);
  }
};
function openSettings() {
  return chrome.action
    .openPopup()
    .catch(() => say("Click the LabelForge toolbar icon to open Settings."));
}
$("settings").onclick = openSettings;
async function destination() {
  server = (await connection())?.server;
  offerHelp();
  $("destination").textContent = server
    ? "Send to " +
      server +
      (server.startsWith("http:") ? " · unencrypted HTTP" : " · HTTPS")
    : "";
}
chrome.storage.onChanged.addListener(destination);
$("send").onclick = () => send(false);
$("whole").onclick = () => send(true);
async function send(entire) {
  if (entire ? !sourcePDF : !original || selecting) return;

  if (!server) return openSettings();
  if (
    !confirm(
      "Send " +
        (entire ? "the entire PDF" : "only the displayed label") +
        " to " +
        server +
        (server.startsWith("http:")
          ? " over unencrypted HTTP to find the label?"
          : " over HTTPS to find the label?"),
    )
  )
    return;
  stopScan();
  const current = (request = new AbortController());
  controls();
  say("Your server is looking for the label…");
  try {
    const result = await parseInApp(
      server,
      entire
        ? sourcePDF
        : await new Promise((resolve) => canvas.toBlob(resolve, "image/png")),
      current.signal,
    );
    if (current.signal.aborted) return;
    if (!result) throw Error();
    if (result.count !== 1)
      return say(
        result.count
          ? "Multiple labels found. Select one area or use the web app."
          : "No label detected. Check the crop or try a higher resolution.",
      );
    const data = "data:image/png;base64," + result.png;
    const same = !entire && result.unchanged;
    // Keep the original pixels rather than a resampled copy of the same crop.
    if (same) found = true;
    else await show({ data, kind: "Found by your server", found: true });
    say(
      !result.ready
        ? "Your server is not sure about this label. Review the crop and rotation carefully before printing."
        : same
          ? "Your server agrees with this crop, so nothing was changed."
          : "Your server cropped the label and set it upright. Check it before printing.",
    );
  } catch (err) {
    if (!current.signal.aborted)
      say(err.message || "Could not find the label.");
  } finally {
    if (request === current) {
      const message = $("notice").textContent;
      request = null;
      controls();
      say(message);
      if (original) scan(false, selecting);
    }
  }
}
$("clear").onclick = clear;
window.addEventListener("pagehide", clear);
window.onunhandledrejection = () =>
  say("Unable to open this label. Try a smaller file or another capture.");
async function init() {
  clear();
  await destination();
  const job = location.hash
    ? await chrome.runtime.sendMessage({ key: location.hash.slice(1) })
    : null;
  history.replaceState(null, "", "preview.html");
  if (job?.link) {
    pdfURL = job.link;
    controls();
    say(
      "Load this PDF from " +
        new URL(pdfURL).host +
        " without cookies, or choose a local file.",
    );
  } else if (job?.data) await show(job);
  else say(job?.error || "Capture a label from the toolbar or choose a file.");
}
init();
