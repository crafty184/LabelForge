"""Synthetic fixtures only. No customer or carrier documents required."""

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import pymupdf as pdf
from PIL import Image
import zxingcpp as z
import server


def barcode(value, fmt=z.BarcodeFormat.Code128):
    b = z.write_barcode_to_image(z.create_barcode(value, fmt), scale=3)
    height, width = memoryview(b).shape
    return Image.frombytes("L", (width, height), bytes(b))


def sheet(angle=90, negative=False):
    label = Image.new("L", (800, 1200), 255)
    label.paste(barcode("ROUTE123"), (50, 200))
    label.paste(barcode("SYNTHETIC001"), (50, 640))
    label.paste(barcode("INSERT123"), (50, 980))
    doc = pdf.open()
    p = doc.new_page(width=612, height=792)
    if not negative:
        p.insert_text((30, 45), "Return Mailing Label")
        data = io.BytesIO()
        label.rotate(angle, expand=True).save(data, "PNG")
        rect = (
            pdf.Rect(36, 115, 576, 475) if angle % 180 else pdf.Rect(36, 116, 396, 656)
        )
        p.insert_image(rect, stream=data.getvalue())
        p.insert_text((30, 690), "Return Authorization Slip")
        p = doc.new_page(width=612, height=792)
    data = io.BytesIO()
    barcode("INSERT123").save(data, "PNG")
    p.insert_image(pdf.Rect(120, 40, 490, 120), stream=data.getvalue())
    p.insert_text((30, 155), "Package contents")
    return doc.tobytes()


class TestApp(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server.STATE = Path(folder.name)
        server.seen.clear()
        server.initialize()

    def test_worker_after_lockdown(self):
        subprocess.run(
            [sys.executable, "-I", str(server.ROOT / "worker.py"), "--check"],
            check=True,
            timeout=60,
        )

    def test_orientation(self):
        for angle in (0, 90, 180, 270):
            with self.subTest(angle=angle):
                r = server.process(sheet(angle), dict(limit=50))
                a, b = r["pages"]
                self.assertEqual(b["labels"], [])
                self.assertEqual(len(a["labels"]), 1)
                label = a["labels"][0]
                self.assertTrue(label["ready"])
                self.assertEqual(
                    (label["w"], label["h"], label["angle"]), (800, 1200, angle)
                )
                self.assertFalse(list(server.STATE.glob("*.label")))

    def test_dashed_rectangle_keeps_original_pixels(self):
        # A stroke around the image is harmless. One across it must be rendered.
        for rect, lossless in [
            ((32, 111, 580, 479), True),
            ((40, 119, 572, 471), False),
        ]:
            with self.subTest(rect=rect), pdf.open(stream=sheet()) as doc:
                doc[0].draw_rect(pdf.Rect(rect), dashes="[5 4] 0")
                page = server.process(doc.tobytes(), dict(limit=5))["pages"][0]
                label = page["labels"][0]
                self.assertTrue(label["ready"])
                self.assertEqual((label["w"], label["h"]) == (800, 1200), lossless)

    def test_single_dashed_rectangle_and_insert(self):
        doc = pdf.open()
        for heading in ("Return Authorization Slip", "Return Mailing Label"):
            p = doc.new_page(width=612, height=792)
            p.insert_text((40, 50), heading)
            if "Mailing" in heading:
                p.draw_rect(pdf.Rect(90, 90, 382, 526), dashes="[4 3] 0")
            for y, name in [(150, "ROUTE123"), (350, "TRACK123")]:
                data = io.BytesIO()
                barcode(name).save(data, "PNG")
                p.insert_image(pdf.Rect(110, y, 360, y + 55), stream=data.getvalue())
        insert, label = server.process(doc.tobytes(), dict(limit=2))["pages"]
        self.assertEqual(insert["labels"], [])
        self.assertIn("source", insert)
        self.assertEqual(insert["skipped"], "Return authorization slip")
        self.assertEqual(len(label["labels"]), 1)
        result = label["labels"][0]
        self.assertTrue(result["ready"])
        self.assertEqual(result["reason"], "Cut lines + barcodes")
        self.assertAlmostEqual(result["box"][0], 92 / 612, places=5)

    def test_uncropped_mailing_instructions_need_review(self):
        doc = pdf.open()
        p = doc.new_page(width=612, height=792)
        p.insert_text((30, 30), "Return Mailing Label")
        for y, name in [(120, "FIRST123"), (440, "SECOND123")]:
            data = io.BytesIO()
            barcode(name).save(data, "PNG")
            p.insert_image(pdf.Rect(100, y, 455, y + 65), stream=data.getvalue())
        page = server.process(doc.tobytes(), dict(limit=1))["pages"][0]
        self.assertFalse(page["labels"][0]["ready"])

    def test_embedded_attachment_rejected(self):
        with pdf.open() as doc:
            doc.new_page()
            doc.embfile_add("example.txt", b"synthetic test")
            result = server.process(doc.tobytes(), {"limit": 1})
        self.assertIn("Active content", result["error"])
        self.assertNotIn("pages", result)

    def test_bad_inputs(self):
        self.assertIn("error", server.process(b"bad", dict(limit=50)))
        self.assertIn("error", server.process(sheet(), dict(limit=1)))
        self.assertEqual(
            server.process(sheet(negative=True), dict(limit=50))["pages"][0]["labels"],
            [],
        )
        r = server.process(
            sheet(), dict(limit=50, box=[0, 0, 0.6, 0.7], page=0, angle=90)
        )
        self.assertIn("stream", r)

    def test_network(self):
        for addr, host, origin in [
            ("8.8.8.8", "127.0.0.1:8174", server.ORIGIN),
            ("127.0.0.1", "example.org", server.ORIGIN),
            ("127.0.0.1", "127.0.0.1:8174", "https://example.org"),
        ]:
            status = []
            server.app(
                dict(
                    REMOTE_ADDR=addr,
                    HTTP_HOST=host,
                    HTTP_ORIGIN=origin,
                    HTTP_X_LABELFORGE="1",
                    REQUEST_METHOD="POST",
                    PATH_INFO="/settings",
                ),
                lambda code, headers: status.append(code),
            )
            self.assertEqual(status, ["403 Forbidden"])

    def test_two_labels_and_slip(self):
        doc = pdf.open()
        doc.insert_pdf(pdf.open(stream=sheet(), filetype="pdf"))
        doc.insert_pdf(pdf.open(stream=sheet(180), filetype="pdf"))
        r = server.process(doc.tobytes(), dict(limit=50))
        self.assertEqual([len(p["labels"]) for p in r["pages"]], [1, 0, 1, 0])
        self.assertEqual(
            r["pages"][0]["labels"][0]["key"], r["pages"][2]["labels"][0]["key"]
        )

    def test_encrypted_and_qr(self):
        doc = pdf.open()
        p = doc.new_page(width=612, height=792)
        data = io.BytesIO()
        barcode("DROP OFF", z.BarcodeFormat.QRCode).save(data, "PNG")
        p.insert_image(pdf.Rect(60, 60, 240, 240), stream=data.getvalue())
        self.assertEqual(
            server.process(doc.tobytes(), dict(limit=50))["pages"][0]["labels"], []
        )
        locked = doc.tobytes(
            encryption=pdf.PDF_ENCRYPT_AES_256, owner_pw="test", user_pw="test"
        )
        self.assertIn("error", server.process(locked, dict(limit=50)))

    def test_local_api_boundaries(self):
        for path, body, expected in [
            ("/typo", b"{}", "404"),
            ("/settings", b" " * 4097, "413"),
            ("/prefs", b'{"days":7,"learning":"false"}', "400"),
        ]:
            status = []
            server.app(
                {
                    "PATH_INFO": path,
                    "HTTP_HOST": server.ORIGIN.split("//")[1],
                    "REMOTE_ADDR": "127.0.0.1",
                    "REQUEST_METHOD": "POST",
                    "HTTP_ORIGIN": server.ORIGIN,
                    "HTTP_X_LABELFORGE": "1",
                    "CONTENT_LENGTH": str(len(body)),
                    "wsgi.input": io.BytesIO(body),
                },
                lambda code, headers: status.append(code[:3]),
            )
            self.assertEqual(status, [expected])
        self.assertEqual(server.settings("settings", {})["days"], 0)

    def test_profiles(self):
        data = dict(sig="a" * 24, angle=90, box=[0.05, 0.2, 0.95, 0.8], doc="test")
        server.settings("learn", data)
        server.settings("learn", data)
        self.assertEqual(
            server.settings("settings", {})["profiles"][data["sig"]]["count"], 1
        )
        server.settings("learn", dict(data, doc="other"))
        profiles = server.settings("settings", {})["profiles"]
        self.assertEqual(profiles[data["sig"]]["count"], 2)
        self.assertNotIn("other", json.dumps(profiles))
        server.settings("forget", dict(sig="all"))
        self.assertFalse(server.settings("settings", {})["profiles"])

    def test_history(self):
        args = dict(keep=False, w=1, h=1, png="abcd", stream="abcd")
        self.assertFalse(server.settings("archive", args)["history"])
        server.settings("prefs", dict(days=7, learning=True))
        history = server.settings("archive", args)["history"]
        self.assertEqual(server.settings("read", dict(id=history[0][1])), args)
        server.settings("prefs", dict(days=0, learning=True))
        self.assertFalse(list(server.STATE.glob("*.label")))
