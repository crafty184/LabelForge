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

function asData(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}
async function makePDF(canvas) {
  return pdf([{ ...(await bitmap(canvas)), keep: true }]);
}
// Both forms a server history entry needs, at no more than 300 dpi.
async function labelPixels(canvas) {
  const scale = Math.min(
    1,
    1800 / Math.max(canvas.width, canvas.height),
    1200 / Math.min(canvas.width, canvas.height),
  );
  const copy = document.createElement("canvas");
  copy.width = Math.round(canvas.width * scale);
  copy.height = Math.round(canvas.height * scale);
  const context = copy.getContext("2d", { alpha: false });
  context.imageSmoothingQuality = "high";
  context.drawImage(canvas, 0, 0, copy.width, copy.height);
  const png = copy.toDataURL("image/png").split(",")[1];
  return { ...(await bitmap(copy)), png };
}
async function bitmap(canvas) {
  const { width: w, height: h } = canvas;
  const pixels = canvas.getContext("2d").getImageData(0, 0, w, h).data;
  const rgb = new Uint8Array(w * h * 3);
  for (let i = 0, j = 0; i < pixels.length; i += 4) {
    rgb[j++] = pixels[i];
    rgb[j++] = pixels[i + 1];
    rgb[j++] = pixels[i + 2];
  }
  const compressed = new Blob([rgb])
    .stream()
    .pipeThrough(new CompressionStream("deflate"));
  const stream = (await asData(await new Response(compressed).blob())).split(
    ",",
  )[1];
  return { w, h, stream };
}
