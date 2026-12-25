"""Compare a local sample and browser download without printing any payloads."""

import io
import sys
import pymupdf as pdf
from PIL import Image
import zxingcpp as z


def codes(image):
    w, h = image.size
    linear = [c.bytes for c in z.read_barcodes(image) if str(c.format) == "Code 128"]
    region = image.crop((0, int(h * 0.28), int(w * 0.32), int(h * 0.47)))
    matrix = [
        c.bytes for c in z.read_barcodes(region, formats=z.BarcodeFormat.MaxiCode)
    ]
    assert len(linear) == 3 and len(matrix) == 1
    return sorted(linear) + matrix


def main(original, downloaded):
    source = pdf.open(original)
    output = pdf.open(downloaded)
    assert len(output) == 1
    page = output[0]
    assert page.rect == page.mediabox == page.cropbox == pdf.Rect(0, 0, 288, 432)
    assert not page.get_text() and not page.get_links() and len(page.get_images()) == 1
    original_image = Image.open(
        io.BytesIO(source.extract_image(source[0].get_images()[0][0])["image"])
    )
    rotated = original_image.transpose(Image.Transpose.ROTATE_270).convert("RGB")
    assert rotated.tobytes() == pdf.Pixmap(output, page.get_images()[0][0]).samples
    pix = page.get_pixmap(dpi=203)
    assert codes(rotated) == codes(
        Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    )
    print(
        "Passed: one 4x6 page, identical rotated pixels, four payloads matched at 203 dpi."
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
