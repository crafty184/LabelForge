// Disposable worker. Never return decoded text, addresses or tracking numbers.
importScripts("vendor/reader.js");
ZXingWASM.prepareZXingModule({
  overrides: {
    locateFile: () =>
      new URL("vendor/zxing_reader.wasm", self.location.href).href,
  },
});
function hint(value) {
  const code = value.toUpperCase().replace(/\s/g, "");
  if (/^1Z[A-Z0-9]{16}$/.test(code)) return "UPS";
  // GS1 text can carry a 420 + ZIP routing prefix, with (92) or <GS> separators.
  const digits = code.replace(/<GS>|[()\x1d]/g, "");
  if (
    /^(?:420(?:\d{5}|\d{9}))?9[1-5]\d{18,24}$/.test(digits) ||
    /^[A-Z]{2}\d{9}US$/.test(code)
  )
    return "USPS";
  if (/^(?:96\d{32}|\[\)>.*FEDEX)/.test(code)) return "FedEx";
  if (/^(?:JJD\d{15,20}|JD\d{18})$/.test(code)) return "DHL";
  return "";
}
onmessage = async ({ data }) => {
  try {
    const hits = await ZXingWASM.readBarcodes(data, {
      tryRotate: true,
      tryHarder: true,
      maxNumberOfSymbols: 16,
    });
    postMessage(
      hits
        .filter((h) => h.isValid)
        .map((h) => ({
          angle: (((360 - Math.round(h.rotation / 90) * 90) % 360) + 360) % 360,
          linear: /128|39|ITF|Codabar/i.test(h.format),
          carrier: hint(h.text),
          points: Object.values(h.position).map(({ x, y }) => [
            x / data.width,
            y / data.height,
          ]),
        })),
    );
  } catch {
    postMessage(null);
  }
};
