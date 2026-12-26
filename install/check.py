"""End-to-end readiness probe. No uploads on disk, no history or profile writes."""

import base64
import hashlib
import http.client
import io
import json
import secrets
import sys
import time
import zlib
from pathlib import Path

import pymupdf as pdf
import zxingcpp as z
from PIL import Image


def sample():
    document = pdf.open()
    label = Image.new("L", (800, 1200), 255)
    for y, code in [(160, "ROUTE123"), (720, "TEST001")]:
        pixels = z.write_barcode_to_image(
            z.create_barcode(code, z.BarcodeFormat.Code128), scale=3
        )
        h, w = memoryview(pixels).shape
        symbol = Image.frombytes("L", (w, h), bytes(pixels))
        label.paste(symbol, (60, y))
    for i, im in enumerate((label.transpose(Image.Transpose.ROTATE_90), symbol)):
        page = document.new_page(width=612, height=792)
        page.insert_text(
            (30, 40), "Return Mailing Label" if not i else "Return Authorization Slip"
        )
        buf = io.BytesIO()
        im.save(buf, "PNG")
        page.insert_image(
            pdf.Rect(39, 130, 579, 490) if not i else pdf.Rect(120, 60, 490, 130),
            stream=buf.getvalue(),
        )
    return document.tobytes()


def verify(data):
    if data.get("error"):
        raise RuntimeError("Worker rejected the synthetic PDF.")
    a, b = data["pages"]
    if len(a["labels"]) != 1 or b["labels"]:
        raise RuntimeError("Worker did not isolate the shipping label.")
    l = a["labels"][0]
    if not l["ready"] or (l["angle"], l["w"], l["h"]) != (90, 800, 1200):
        raise RuntimeError("Worker returned an incorrect orientation or aspect ratio.")
    im = Image.frombytes(
        "RGB", (800, 1200), zlib.decompress(base64.b64decode(l["stream"]))
    )
    if {c.text for c in z.read_barcodes(im)} != {"ROUTE123", "TEST001"}:
        raise RuntimeError("Barcode verification failed.")


def health(host, port, origin, state=None):
    headers = {
        "Host": origin.split("//")[1],
        "Origin": origin,
        "X-LabelForge": "1",
        "X-Options": '{"limit":2}',
        "Content-Type": "application/pdf",
    }
    payload = sample()
    if state:
        nonce = secrets.token_hex(32)
        headers.update({"X-LF-Probe": "1", "X-LF-Nonce": nonce})
        (Path(state) / "probe.sha256").write_text(
            hashlib.sha256(nonce.encode() + payload).hexdigest()
        )
    for attempt in range(15):
        conn = http.client.HTTPConnection(host, int(port), timeout=65)
        try:
            conn.request("POST", "/parse", payload, headers)
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"HTTP check returned {response.status}")
            verify(json.load(response))
            print(
                "[LabelForge] Verified one upright 4 × 6 label and both barcodes. Insert skipped."
            )
            return
        except ConnectionRefusedError:
            if attempt == 14:
                raise
            time.sleep(1)
        finally:
            conn.close()


if __name__ == "__main__":
    try:
        health(*sys.argv[1:])
    finally:
        if len(sys.argv) == 5:
            (Path(sys.argv[4]) / "probe.sha256").unlink(missing_ok=True)
