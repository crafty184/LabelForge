"""Optional browser smoke test with temporary state and a synthetic PDF."""

import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from waitress import create_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf as pdf
import zxingcpp
from PIL import Image
from test_app import barcode

import server


def demo():
    """Fictional shipping sheet for browser checks and public screenshots."""
    with pdf.open() as source, pdf.open() as label:
        face = label.new_page(width=288, height=432)

        def text(y, value, size=12):
            face.insert_text((14, y), value, fontsize=size, fontname="hebo")

        face.draw_rect((2, 2, 286, 430), width=2)
        text(29, "SAMPLE    /    DO NOT SHIP", 17)
        text(54, "RETURN SERVICE                                         1 LB", 9)
        for y in (40, 65, 170, 275, 323):
            face.draw_line((2, y), (286, y), width=2)
        text(88, "SHIP TO", 9)
        text(111, "EXAMPLE RETURNS", 17)
        text(132, "100 SAMPLE WAY")
        text(150, "DEMO CITY, ZZ 00000")
        for y, code in [(181, "ROUTE123"), (333, "SYNTHETIC001")]:
            img = barcode(code)
            face.insert_image(
                (14, y, 274, y + 62),
                pixmap=pdf.Pixmap(
                    pdf.csGRAY, img.width, img.height, img.tobytes(), False
                ),
                keep_proportion=False,
            )
            text(y + 79, code, 10)
        text(307, "GROUND     /     04", 23)
        page = source.new_page(width=612, height=792)
        page.insert_text((36, 50), "Return Mailing Label", fontsize=24, fontname="hebo")
        page.insert_text(
            (36, 78),
            "Print this label and attach it to the outside of your package.",
            fontsize=14,
        )
        page.insert_image(
            (36, 115, 576, 475),
            stream=face.get_pixmap(matrix=pdf.Matrix(3, 3).prerotate(90)).tobytes(),
        )
        page.draw_rect((32, 111, 580, 479), dashes="[5 4] 0")
        page.insert_text((36, 544), "Return instructions", fontsize=19, fontname="hebo")
        page.insert_text(
            (36, 582),
            "1. Pack the item securely.\n2. Place the return slip inside the box.\n3. Cover any old shipping labels.",
            fontsize=14,
            lineheight=1.8,
        )
        page.insert_text(
            (36, 750), "DEMONSTRATION ONLY    /    NOT VALID FOR SHIPPING", fontsize=11
        )
        source.new_page().insert_text((42, 64), "Return Authorization Slip")
        return source.tobytes()


with tempfile.TemporaryDirectory() as folder:
    server.STATE = Path(folder)
    server.initialize()
    sample = server.STATE / "Example return.pdf"
    sample.write_bytes(demo())
    http = create_server(server.app, host="127.0.0.1", port=0)
    server.ORIGIN = f"http://127.0.0.1:{http.effective_port}"
    threading.Thread(target=http.run, daemon=True).start()
    companion = "--companion" in sys.argv
    if companion:
        with pdf.open(sample) as doc:
            data = doc.extract_image(doc[0].get_images()[0][0])
            (server.STATE / "label.png").write_bytes(data["image"])
        for carrier, code in [
            ("UPS", "1Z" + "0" * 16),
            ("USPS", "94" + "0" * 20),
            ("DHL", "JJD" + "0" * 18),
            ("FedEx", "96" + "0" * 32),
        ]:
            barcode_image = barcode(code)
            fixture = Image.new("L", (1200, 1800), 255)
            fixture.paste(barcode_image, ((1200 - barcode_image.width) // 2, 650))
            fixture.save(server.STATE / (carrier + ".png"))
        # Retail USPS labels prefix the tracking number with 420 + ZIP.
        routed = zxingcpp.create_barcode(
            "(420)00000(92)" + "0" * 20, zxingcpp.BarcodeFormat.Code128, gs1=True
        )
        pixels = zxingcpp.write_barcode_to_image(routed, scale=3)
        height, width = memoryview(pixels).shape
        fixture = Image.new("L", (1200, 1800), 255)
        fixture.paste(
            Image.frombytes("L", (width, height), bytes(pixels)),
            ((1200 - width) // 2, 650),
        )
        fixture.save(server.STATE / "USPS-routed.png")
        with server.db() as db:
            db.execute("UPDATE prefs SET days=30, learning=1")
            before = [row for row in db.iterdump() if "sqlite_sequence" not in row]
    try:
        subprocess.run(
            [
                "node",
                str(
                    Path(__file__).with_name(
                        "companion.cjs" if companion else "browser.cjs"
                    )
                ),
            ],
            env=dict(os.environ, TEST_URL=server.ORIGIN, TEST_SHEET=str(sample)),
            check=True,
        )
        if companion:
            with server.db() as db:
                assert [
                    row for row in db.iterdump() if "sqlite_sequence" not in row
                ] == before
                assert not list(server.STATE.glob("*.label"))
            for output in ["output.pdf", "print.pdf", "offline.pdf"]:
                with pdf.open(server.STATE / output) as doc:
                    assert len(doc) == 1 and doc[0].rect == pdf.Rect(0, 0, 288, 432)
                    rendered = doc[0].get_pixmap(dpi=203, colorspace=pdf.csGRAY)
                    img = Image.frombytes(
                        "L", (rendered.width, rendered.height), rendered.samples
                    )
                    decoded = zxingcpp.read_barcodes(img)
                    assert {code.rotation for code in decoded} == {0}, output
                    assert {code.text for code in decoded} == {
                        "ROUTE123",
                        "SYNTHETIC001",
                    }
            print(
                "Print and download each produced one 4 × 6 page with both barcodes readable at 203 dpi."
            )
    finally:
        http.task_dispatcher.shutdown()
