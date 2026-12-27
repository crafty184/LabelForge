"use strict";
const $ = (id) => document.getElementById(id);
const on = (id, fn) => ($(id).onclick = fn);
const el = (tag, text = "", cls = "") =>
  Object.assign(document.createElement(tag), {
    textContent: text,
    className: cls,
  });
function button(text, fn) {
  const b = el("button", text);
  b.onclick = fn;
  return b;
}
let docs = [],
  labels = [],
  prefs = {},
  busy = false,
  controller,
  expiry;
const urls = new Set();
function clean() {
  controller?.abort();
  docs = [];
  labels = [];
  $("edit").close();
  $("message").textContent = "";
  $("status").textContent = "";
  for (const url of urls) URL.revokeObjectURL(url);
  urls.clear();
  $("printPages")?.remove();
  render();
}
function idle() {
  clearTimeout(expiry);
  expiry = setTimeout(clean, 900000);
}
for (const evt of ["pointerdown", "keydown", "paste"])
  document.addEventListener(evt, idle);
window.addEventListener("pagehide", clean);
function report(err) {
  $("message").textContent = err.message || String(err);
}
window.addEventListener("unhandledrejection", (e) => report(e.reason));
async function api(op, body = {}, opts = {}) {
  const r = await fetch("/" + op, {
    method: "POST",
    headers: { "X-LabelForge": "1", "X-Options": JSON.stringify(opts) },
    body: op === "parse" ? body : JSON.stringify(body),
    signal: op === "parse" ? controller?.signal : undefined,
  });
  if (r.status === 401) {
    clean();
    location.replace("/");
    throw Error("Session expired.");
  }
  const data = await r.json();
  if (!r.ok || data.error)
    throw Error(data.error || "Request failed. Check local service.");
  return data;
}
async function add(files) {
  const batch = [...files];
  if (busy || !batch.length || $("edit").open) return;
  idle();
  if (
    docs.length + batch.length > 10 ||
    [...docs.map((d) => d.file), ...batch].reduce((s, f) => s + f.size, 0) >
      50 * 1048576
  )
    return report("Choose at most 10 PDFs and 50 MiB total.");
  busy = true;
  controller = new AbortController();
  $("progress").hidden = false;
  $("message").textContent = "";
  for (const [i, file] of batch.entries()) {
    const limit = 50 - docs.reduce((s, d) => s + d.pages.length, 0);
    $("status").textContent =
      "Processing " + (i + 1) + " of " + batch.length + " · " + file.name;
    const doc = { file, pages: [] };
    try {
      if (!limit || file.size > 20 * 1048576)
        throw Error("Limit is 50 pages total and 20 MiB per file.");
      const data = await api("parse", file, { limit });
      doc.pages = data.pages;
      doc.token = data.doc;
      doc.pages.forEach((p, page) => {
        for (const item of p.labels)
          labels.push({ ...item, doc, page, selected: true });
        delete p.labels;
      });
    } catch (e) {
      if (e.name === "AbortError") break;
      doc.error = e.message;
    }
    docs.push(doc);
  }
  controller = null;
  busy = false;
  $("status").textContent = "";
  $("progress").hidden = true;
  render();
}
on("browse", () => $("files").click());
on("add", () => $("files").click());
on("drop", (e) => {
  if (e.target !== $("browse")) $("files").click();
});
$("files").onchange = (e) => {
  add(e.target.files);
  e.target.value = "";
};
document.onpaste = (e) => add(e.clipboardData.files);
document.ondragover = (e) => {
  e.preventDefault();
  document.body.classList.add("drag");
};
document.ondragleave = () => document.body.classList.remove("drag");
document.ondrop = (e) => {
  e.preventDefault();
  document.body.classList.remove("drag");
  add(e.dataTransfer.files);
};
on("clear", clean);
on("cancel", () => controller?.abort());
function move(i, j) {
  labels.splice(j, 0, labels.splice(i, 1)[0]);
  render();
}
function updateActions() {
  const pending = labels.filter((l) => !l.ready).length;
  const selected = labels.filter((l) => l.selected);
  $("readiness").textContent = pending
    ? pending + " to review"
    : labels.length === 1
      ? "Ready to print"
      : labels.length + " ready";
  $("readiness").classList.toggle("warn", !!pending);
  $("selected").textContent = "Print selected (" + selected.length + ")";
  $("selected").disabled = !selected.length || selected.some((l) => !l.ready);
  $("download").disabled = $("print").disabled = !!pending;
}
function comparison(label) {
  const pair = el("div", "", "comparison");
  const source = el("figure"),
    output = el("figure");
  const original = el("img"),
    extracted = el("img");
  original.alt = "Original page " + (label.page + 1) + " with selected region";
  extracted.alt = "Shipping label for " + label.doc.file.name;
  for (const img of [original, extracted]) {
    img.draggable = false;
    img.loading = "lazy";
  }
  original.src = "data:image/png;base64," + label.doc.pages[label.page].source;
  extracted.src = "data:image/png;base64," + label.png;
  const page = el("div", "", "pagePreview");
  const mark = el("span", "", "region");
  const [x, y, r, b] = label.box;
  mark.style.inset = [y, 1 - r, 1 - b, x].map((n) => n * 100 + "%").join(" ");
  page.append(original, mark);
  const left = el("div", "", "stage"),
    right = el("div", "", "stage");
  left.append(page);
  const paper = el("div", "", label.keep ? "paper native" : "paper");
  paper.append(extracted);
  right.append(paper);
  source.append(el("figcaption", "Original · Page " + (label.page + 1)), left);
  output.append(el("figcaption", "Label · 4 × 6″"), right);
  pair.append(source, output);
  return pair;
}

function render() {
  const single = labels.length === 1;
  $("intro").hidden = $("drop").hidden = !!docs.length;
  $("workspace").hidden = !docs.length;
  $("count").textContent =
    labels.length + (single ? " shipping label" : " shipping labels");
  $("selected").hidden = single || !labels.length;
  $("print").textContent = single ? "Print" : "Print all";
  $("print").parentElement.hidden = !labels.length;
  updateActions();
  $("sources").replaceChildren();
  $("cards").replaceChildren();
  for (const doc of docs) {
    const row = el("div", "", "row");
    const msg =
      doc.error ||
      (!labels.some((l) => l.doc === doc)
        ? "No shipping label found. Select a region or skip."
        : "");
    const skipped = doc.pages.flatMap((p, i) =>
      p.skipped && !labels.some((l) => l.doc === doc && l.page === i)
        ? ["Page " + (i + 1) + " skipped · " + p.skipped]
        : [],
    );
    row.append(
      el(
        "span",
        doc.file.name + " · " + (msg || doc.pages.length + " pages"),
        msg ? "warn" : "",
      ),
    );
    if (!doc.error) row.append(button("+ Select region", () => edit(doc)));
    row.append(
      button("Remove file", () => {
        docs = docs.filter((d) => d !== doc);
        labels = labels.filter((l) => l.doc !== doc);
        render();
      }),
    );
    $("sources").append(row);
    for (const note of skipped) $("sources").append(el("small", note));
  }
  labels.forEach((l, i) => {
    const card = el("article"),
      row = el("div", "", "row"),
      tools = el("div", "", "row");
    const pick = el("input");
    pick.type = "checkbox";
    pick.checked = l.selected;
    pick.onchange = () => {
      l.selected = pick.checked;
      updateActions();
    };
    const title = el(
      "label",
      (single ? "" : " Label " + (i + 1) + " · ") + l.doc.file.name,
    );
    if (!single) {
      title.prepend(pick);
      row.append(title);
    }
    row.append(
      el("span", l.ready ? "✓ " + l.reason : l.reason, l.ready ? "" : "warn"),
    );
    card.append(row, comparison(l));
    if (labels.some((x) => x !== l && x.key === l.key))
      card.append(el("p", "Possible duplicate", "warn"));
    tools.append(button("Edit", () => edit(l.doc, l)));
    if (!l.ready)
      tools.append(
        button("Confirm", async () => {
          await learn(l);
          l.ready = true;
          l.reason = "Confirmed";
          render();
        }),
      );
    if (!single) {
      tools.append(button("PDF", () => send([l], false)));
      if (i) tools.append(button("Move up", () => move(i, i - 1)));
      if (i < labels.length - 1)
        tools.append(button("Move down", () => move(i, i + 1)));
      card.draggable = true;
      card.ondragstart = (e) => e.dataTransfer.setData("text/plain", String(i));
      card.ondrop = (e) => {
        const j = e.dataTransfer.getData("text/plain");
        if (/^\d+$/.test(j) && labels[j]) {
          e.stopPropagation();
          e.preventDefault();
          move(+j, i);
          document.body.classList.remove("drag");
        }
      };
    }
    tools.append(
      button("Remove", () => {
        labels.splice(i, 1);
        render();
      }),
    );
    if (single) row.append(tools);
    else card.append(tools);
    $("cards").append(card);
  });
}

// Assemble a fresh image-only PDF. No source objects, links or metadata survive.
function pdf(items) {
  const parts = [],
    offsets = [0],
    encoder = new TextEncoder();
  let length = 0;
  function write(data) {
    const bytes = typeof data === "string" ? encoder.encode(data) : data;
    length += bytes.length;
    parts.push(bytes);
  }
  function obj(id, body) {
    offsets[id] = length;
    write(id + " 0 obj\n" + body + "\n");
  }
  write("%PDF-1.4\n");
  obj(1, "<< /Type /Catalog /Pages 2 0 R >>\nendobj");
  obj(
    2,
    "<< /Type /Pages /Count " +
      items.length +
      " /Kids [" +
      items.map((_, i) => 3 + i * 3 + " 0 R").join(" ") +
      "] >>\nendobj",
  );
  items.forEach(({ w, h, stream, keep }, i) => {
    const id = 3 + i * 3,
      scale = keep ? Math.min(288 / w, 432 / h) : Math.min(270 / w, 414 / h);
    const dims = [
      w * scale,
      0,
      0,
      h * scale,
      (288 - w * scale) / 2,
      (432 - h * scale) / 2,
    ].map((n) => n.toFixed(5));
    const content = "q " + dims.join(" ") + " cm /Label Do Q\n";
    obj(
      id,
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 288 432] /CropBox [0 0 288 432] /Resources << /XObject << /Label " +
        (id + 2) +
        " 0 R >> >> /Contents " +
        (id + 1) +
        " 0 R >>\nendobj",
    );
    obj(
      id + 1,
      "<< /Length " +
        content.length +
        " >>\nstream\n" +
        content +
        "endstream\nendobj",
    );
    const raw = atob(stream),
      bytes = new Uint8Array(raw.length);
    for (let n = 0; n < raw.length; n++) bytes[n] = raw.charCodeAt(n);
    obj(
      id + 2,
      "<< /Type /XObject /Subtype /Image /Width " +
        w +
        " /Height " +
        h +
        " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length " +
        bytes.length +
        " >>\nstream",
    );
    write(bytes);
    write("\nendstream\nendobj\n");
  });
  const xref = length;
  write("xref\n0 " + offsets.length + "\n0000000000 65535 f \n");
  offsets
    .slice(1)
    .forEach((n) => write(String(n).padStart(10, "0") + " 00000 n \n"));
  write(
    "trailer\n<< /Size " +
      offsets.length +
      " /Root 1 0 R >>\nstartxref\n" +
      xref +
      "\n%%EOF\n",
  );
  return new Blob(parts, { type: "application/pdf" });
}
function urlFor(blob) {
  const url = URL.createObjectURL(blob);
  urls.add(url);
  idle();
  return url;
}
function download(blob, name) {
  const link = el("a");
  link.href = urlFor(blob);
  link.download = name;
  link.click();
}
function send(items, print, archive = true) {
  if (!items.length) return report("Select at least one label.");
  if (items.some((l) => !l.ready))
    return report("Edit or confirm labels marked for review first.");
  if (
    archive &&
    docs.some((d) => !labels.some((l) => l.doc === d)) &&
    !confirm("Skip files without labels and continue?")
  )
    return;
  if (
    new Set(items.map((x) => x.key)).size !== items.length &&
    !confirm("Include possible duplicate labels?")
  )
    return;
  const blob = pdf(items);
  if (print) {
    $("printPages")?.remove();
    document.querySelectorAll("dialog[open]").forEach((d) => d.close());
    const pages = el("div");
    pages.id = "printPages";
    const images = items.map((item) => {
      const page = el("div", "", "sheet");
      const image = el("img");
      if (item.keep) page.classList.add("native");
      image.src = "data:image/png;base64," + item.png;
      page.append(image);
      pages.append(page);
      return image;
    });
    document.body.append(pages);
    Promise.all(images.map((i) => i.decode()))
      .then(() => {
        if (pages.isConnected) window.print();
      })
      .catch(() => report("Use Download PDF to print this batch."));
    const link = el("a", "Open PDF");
    link.href = urlFor(blob);
    link.target = "_blank";
    link.rel = "noopener";
    $("message").replaceChildren("If printing did not open, use ", link);
  } else download(blob, "LabelForge-4x6.pdf");
  if (archive && prefs.days)
    items
      .reduce(
        (p, { w, h, png, stream, keep }) =>
          p.then(() => api("archive", { w, h, png, stream, keep })),
        Promise.resolve(),
      )
      .then(refresh);
}
on("print", () => send(labels, true));
on("selected", () =>
  send(
    labels.filter((l) => l.selected),
    true,
  ),
);
on("download", () => send(labels, false));

let draft, start, img;
const canvas = $("crop"),
  clamp = (n) => Math.max(0, Math.min(1, n));
function edit(doc, item) {
  draft = {
    doc,
    item,
    page: item?.page ?? 0,
    box: item?.box.slice() || [0, 0, 1, 1],
    angle: item?.angle || 0,
  };
  $("page").replaceChildren(
    ...doc.pages.map((_, i) => new Option("Page " + (i + 1), i)),
  );
  $("zoom").value = 1;
  canvas.style.width = "100%";
  loadPage();
  $("edit").showModal();
}
function loadPage() {
  $("page").value = draft.page;
  img = new Image();
  img.onload = () => {
    canvas.width = img.width;
    canvas.height = img.height;
    draw();
  };
  img.src = "data:image/png;base64," + draft.doc.pages[draft.page].source;
}
$("page").onchange = () => {
  draft.page = +$("page").value;
  draft.box = [0, 0, 1, 1];
  draft.angle = 0;
  loadPage();
};
$("zoom").oninput = (e) => (canvas.style.width = e.target.value * 100 + "%");
function draw() {
  const { width: w, height: h } = canvas,
    ctx = canvas.getContext("2d");
  const [x, y, r, b] = draft.box.map((n, i) => n * (i % 2 ? h : w)),
    a = r - x,
    c = b - y;
  ctx.drawImage(img, 0, 0);
  ctx.fillStyle = "#151a2299";
  ctx.fillRect(0, 0, w, h);
  if (a < 1 || c < 1) return;
  ctx.drawImage(img, x, y, a, c, x, y, a, c);
  ctx.strokeStyle = ctx.fillStyle = "#ff6029";
  ctx.lineWidth = 4;
  ctx.strokeRect(x, y, a, c);
  for (const i of [x, r])
    for (const j of [y, b]) ctx.fillRect(i - 8, j - 8, 16, 16);
  const live = $("live").getContext("2d"),
    flip = draft.angle % 180;
  const s = Math.min(375 / (flip ? c : a), 575 / (flip ? a : c));
  live.fillStyle = "white";
  live.fillRect(0, 0, 400, 600);
  live.save();
  live.translate(200, 300);
  live.rotate((draft.angle * Math.PI) / 180);
  live.drawImage(img, x, y, a, c, (-a * s) / 2, (-c * s) / 2, a * s, c * s);
  live.restore();
}
function point(e) {
  const r = canvas.getBoundingClientRect();
  return [
    clamp((e.clientX - r.left) / r.width),
    clamp((e.clientY - r.top) / r.height),
  ];
}
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId);
  const [x, y] = point(e),
    [a, b, c, d] = draft.box;
  start = [x, y];
  for (const i of [a, c])
    for (const j of [b, d])
      if (Math.abs(x - i) < 0.04 && Math.abs(y - j) < 0.04)
        start = [i === a ? c : a, j === b ? d : b];
};
canvas.onpointermove = (e) => {
  if (!start) return;
  const [x, y] = point(e),
    [a, b] = start;
  draft.box = [Math.min(x, a), Math.min(y, b), Math.max(x, a), Math.max(y, b)];
  draw();
};
canvas.onpointerup = canvas.onpointercancel = () => (start = null);
canvas.onkeydown = (e) => {
  if (!e.key.startsWith("Arrow")) return;
  e.preventDefault();
  const i = /Left|Right/.test(e.key) ? 0 : 1,
    d = /Down|Right/.test(e.key) ? 0.005 : -0.005;
  const box = draft.box.slice();
  if (!e.shiftKey) box[i] += d;
  box[i + 2] += d;
  if (box.every((n) => n >= 0 && n <= 1) && box[i + 2] > box[i] + 0.01) {
    draft.box = box;
    draw();
  }
};
for (const [key, n] of [
  ["left", 270],
  ["right", 90],
])
  on(key, () => {
    draft.angle = (draft.angle + n) % 360;
    draw();
  });
on("discard", () => $("edit").close());
on("reset", () => {
  const item = draft.item;
  draft.page = item?.originalPage ?? item?.page ?? 0;
  draft.box = item?.original.box.slice() || [0, 0, 1, 1];
  draft.angle = item?.original.angle || 0;
  loadPage();
});
async function learn(l, reset = false) {
  if (prefs.learning && l.sig)
    await api("learn", {
      doc: l.doc.token,
      sig: l.sig,
      box: l.box,
      angle: l.angle,
      reset,
    });
}
on("apply", async () => {
  const { doc, item, page, angle, box } = draft;
  $("apply").disabled = true;
  try {
    const result = await api("parse", doc.file, {
      box,
      page,
      angle,
      limit: 50,
    });
    const original = item?.original || { box: [0, 0, 1, 1], angle: 0 };
    const l = {
      ...item,
      ...result,
      keep: false,
      doc,
      page,
      angle,
      box,
      original,
      originalPage: item?.originalPage ?? item?.page ?? page,
      sig: item?.page === page ? item.sig : doc.pages[page].sig,
      ready: true,
      reason: "Reviewed",
      selected: true,
    };
    const reset =
      item &&
      angle === original.angle &&
      box.join() == original.box.join() &&
      page === l.originalPage;
    if (reset && item.initial) Object.assign(l, item.initial);
    else if (reset && item.box.join() === box.join() && item.angle === angle)
      Object.assign(l, {
        png: item.png,
        stream: item.stream,
        key: item.key,
        w: item.w,
        h: item.h,
        keep: item.keep,
      });
    else if (item && !item.initial)
      l.initial = {
        w: item.w,
        h: item.h,
        stream: item.stream,
        png: item.png,
        key: item.key,
        keep: item.keep,
      };
    await learn(l, reset);
    if (item) Object.assign(item, l);
    else labels.push(l);
    $("edit").close();
    render();
  } catch (e) {
    alert(e.message);
  } finally {
    $("apply").disabled = false;
  }
});
$("edit").onclose = () => {
  draft = img = start = null;
  canvas.width = 1;
  $("live").width = 400;
};
function theme() {
  const value = localStorage.theme || "auto";
  $("theme").value = value;
  document.documentElement.dataset.mode =
    value === "auto"
      ? matchMedia("(prefers-color-scheme:dark)").matches
        ? "dark"
        : "light"
      : value;
}
$("theme").onchange = (e) => {
  localStorage.theme = e.target.value;
  theme();
};
theme();
on("logout", async () => {
  await api("logout");
  clean();
  location.replace("/");
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
on("checkUpdates", async () => {
  const button = $("checkUpdates"),
    status = $("updateStatus");
  button.disabled = true;
  $("updateInstructions").hidden = true;
  status.textContent = "Checking GitHub…";
  try {
    const { installed, latest, status: state } = await api("updates");
    status.textContent = {
      available: `LabelForge v${latest} is available.`,
      current: `You’re up to date with v${installed}.`,
      ahead: `Your installation is newer than the published version (v${latest}).`,
    }[state];
    $("updateInstructions").hidden = state !== "available";
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

async function refresh() {
  prefs = await api("settings");
  $("sourceCode").href =
    "https://github.com/crafty184/LabelForge/tree/v" +
    encodeURIComponent(prefs.version);
  $("footerVersion").textContent = $("installedVersion").textContent =
    "v" + prefs.version;
  $("logout").hidden = prefs.access.mode !== "password";
  const a = prefs.access;
  $("accessInfo").textContent = a.https ? "HTTPS" : "Unencrypted HTTP";
  $("accessInfo").classList.toggle("warn", !a.https);
  $("yourAddress").textContent = a.client;
  $("allowedHosts").textContent = a.hosts.join(", ");
  const scopes = [...a.networks];
  if (a.devices)
    scopes.push(
      a.devices + " individual " + (a.devices === 1 ? "address" : "addresses"),
    );
  $("clientScope").textContent = scopes.join(", ");
  $("accessNote").textContent =
    {
      password: "You signed in with a password.",
      external: "Your proxy controls sign-in.",
      "trusted device": "This device can skip password sign-in.",
    }[a.mode] ||
    "Anyone with an allowed address can use the app without signing in.";
  $("accessPanel").querySelector("details").hidden = a.transport === "legacy";
  $("privacy").textContent =
    "Stays on your server · " +
    (prefs.days
      ? "Labels saved for " + prefs.days + " days"
      : "Labels not saved");
  $("days").value = prefs.days;
  $("learning").checked = prefs.learning;
  $("historyBtn").hidden = !prefs.days;
  $("profiles").replaceChildren();
  for (const [sig, p] of Object.entries(prefs.profiles)) {
    const row = el("div", "", "row");
    const sketch = el("canvas");
    sketch.width = 60;
    sketch.height = 78;
    sketch.style.width = "60px";
    const ctx = sketch.getContext("2d");
    ctx.fillStyle = "#dadcd9";
    ctx.fillRect(0, 0, 60, 78);
    const [x, y, r, b] = p.box;
    ctx.fillStyle = "#fa6737";
    ctx.fillRect(x * 60, y * 78, (r - x) * 60, (b - y) * 78);
    row.append(
      sketch,
      el(
        "span",
        "Layout " +
          sig.slice(0, 5) +
          " · " +
          p.angle +
          "° · " +
          p.count +
          " confirmations · " +
          p.corrections +
          " updates",
      ),
      button("Forget", async () => {
        await api("forget", { sig });
        refresh();
      }),
    );
    $("profiles").append(row);
  }
  $("entries").replaceChildren();
  for (const [time, id] of prefs.history) {
    const row = el("div", "", "row");
    row.append(
      el("span", new Date(time * 1000).toLocaleString()),
      button("PDF", async () =>
        send([{ ...(await api("read", { id })), ready: true }], false, false),
      ),
      button("Print", async () =>
        send([{ ...(await api("read", { id })), ready: true }], true, false),
      ),
      button("Delete", async () => {
        await api("remove", { id });
        refresh();
      }),
    );
    $("entries").append(row);
  }
}
$("days").onchange = $("learning").onchange = async () => {
  const days = +$("days").value;
  if (
    days !== prefs.days &&
    !confirm(
      days
        ? "Anyone with access can see saved labels. Older entries outside this period will be deleted. Continue?"
        : "Delete all saved labels and disable history?",
    )
  )
    return refresh();
  await api("prefs", { days, learning: $("learning").checked });
  refresh();
};
const tabs = Array.from(document.querySelectorAll('#options [role="tab"]'));
// A new key is shown once, so only Done, revoking it or leaving the page clears it.
let shownKey = null;
function hideKey() {
  shownKey = null;
  $("secretKey").value = "";
  $("keyPanel").hidden = true;
  $("newKey").disabled = false;
}
async function copy(input, control) {
  const label = control.textContent;
  input.select();
  try {
    // The clipboard API is missing on plain HTTP LAN addresses.
    if (navigator.clipboard) await navigator.clipboard.writeText(input.value);
    else if (!document.execCommand("copy")) throw Error();
    control.textContent = "Copied";
    setTimeout(() => (control.textContent = label), 1500);
  } catch {
    $("deviceMessage").textContent = "Press Ctrl+C or ⌘C to copy.";
  }
}
async function devices(action = "list", fields = {}) {
  $("deviceMessage").textContent = "";
  try {
    const result = await api("devices", { action, ...fields });
    const { enabled, devices: rows, token } = result;
    if (token) {
      $("deviceName").value = "";
      $("serverAddress").value = location.origin;
      $("secretKey").value = token;
      $("keyPanel").hidden = false;
      $("newKey").disabled = true;
      shownKey = rows[0].id;
    } else if (shownKey !== null && !rows.some((row) => row.id === shownKey))
      hideKey();
    if (!$("options").open || $("panelSecurity").hidden) return;
    $("apiToggle").disabled = false;
    $("apiToggle").textContent = enabled ? "Disable API" : "Enable API";
    $("apiToggle").onclick = () => {
      if (
        !enabled ||
        confirm("Disable the API and permanently revoke all device keys?")
      )
        return devices(enabled ? "disable" : "enable");
    };
    $("deviceTools").hidden = !enabled;
    $("apiInfo").textContent =
      (enabled
        ? "Device keys can find labels and save them to your history. They cannot view or delete anything. Each device needs its own key. "
        : "Off. Standalone printing still works. ") +
      (location.protocol === "http:"
        ? "HTTP exposes keys and labels on the network. Use a trusted network only. "
        : "") +
      "Anyone with web app access can manage keys.";
    $("deviceList").replaceChildren();
    if (token) $("secretKey").select();
    const date = (t) => new Date(t * 1000).toLocaleString();
    for (const device of rows) {
      const row = el("div", "", "row");
      const info = el("div");
      info.append(
        el("strong", device.name),
        el(
          "small",
          "Created " +
            date(device.created) +
            " · Last used " +
            (device.last ? date(device.last) : "never"),
        ),
      );
      row.append(
        info,
        button("Revoke", () => {
          if (confirm("Revoke access for " + device.name + "?"))
            return devices("revoke", { id: device.id });
        }),
      );
      $("deviceList").append(row);
    }
  } catch (err) {
    $("deviceMessage").textContent = err.message;
  }
}
on("newKey", () => devices("create", { name: $("deviceName").value }));
on("hideKey", hideKey);
on("copyKey", () => copy($("secretKey"), $("copyKey")));
on("copyAddress", () => copy($("serverAddress"), $("copyAddress")));
window.addEventListener("pagehide", hideKey);
function selectTab(active) {
  for (const tab of tabs) {
    const selected = tab === active;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !selected;
  }
  active.focus();
  if (active.id === "tabSecurity") devices();
}
tabs.forEach((tab, i) => {
  tab.onclick = () => selectTab(tab);
  tab.onkeydown = (event) => {
    const index = {
      ArrowRight: (i + 1) % tabs.length,
      ArrowLeft: (i + tabs.length - 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    }[event.key];
    if (index === undefined) return;
    event.preventDefault();
    selectTab(tabs[index]);
  };
});
$("showHint").checked = localStorage.printHint !== "off";
$("printHint").hidden = !$("showHint").checked;
$("showHint").onchange = (event) => {
  $("printHint").hidden = !event.target.checked;
  localStorage.printHint = event.target.checked ? "on" : "off";
};
on("settingsBtn", () => {
  refresh();
  $("options").showModal();
  if (!$("panelSecurity").hidden) devices();
});
on("historyBtn", () => {
  refresh();
  $("past").showModal();
});
on("forget", async () => {
  if (confirm("Forget all learned layouts?")) {
    await api("forget", { sig: "all" });
    refresh();
  }
});
on("purge", async () => {
  if (confirm("Clear all saved labels?")) {
    await api("remove", { id: "all" });
    refresh();
  }
});
on("export", () =>
  download(new Blob([JSON.stringify(prefs.profiles, null, 2)]), "layouts.json"),
);
document
  .querySelectorAll(".close")
  .forEach((b) => (b.onclick = () => b.closest("dialog").close()));
refresh();
