"""Companion contract and privacy checks with synthetic documents only."""

import base64
import io
import json
import tempfile
import unittest
import zlib
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

import pymupdf
from PIL import Image
from test_app import sheet

import server


class Companion(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.object(
                server, "STATE", Path(self.enterContext(tempfile.TemporaryDirectory()))
            )
        )
        self.enterContext(patch.object(server, "POLICY", None))
        server.initialize()
        self.key = ""

    def call(
        self, path, code=200, body=b"", method="POST", media="application/pdf", **extra
    ):
        headers = {
            "HTTP_HOST": server.ORIGIN.split("//")[1],
            "REMOTE_ADDR": "127.0.0.1",
            "PATH_INFO": path,
            "REQUEST_METHOD": method,
            "HTTP_X_API_KEY": self.key,
            "CONTENT_TYPE": media,
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
            **extra,
        }
        result = []
        response = b"".join(
            server.app(headers, lambda status, h: result.append((status, dict(h))))
        )
        self.assertEqual(int(result[0][0][:3]), code, path)
        self.assertEqual(result[0][1]["Cache-Control"], "no-store")
        return response

    def register(self):
        server.settings("devices", {"action": "enable"})
        self.key = server.settings(
            "devices", {"action": "create", "name": "test device"}
        )["token"]

    def status(self, code=200, **extra):
        return self.call("/api/v1/status", code, method="GET", **extra)

    def test_resource_limits(self):
        self.register()
        with patch.object(server.json, "loads") as parse:
            for body in (b"[" + b"{}," * 9999 + b"{}]", b"[" * 9999):
                self.call("/api/v1/history", 400, body, media="application/json")
            parse.assert_not_called()

        def connection(address):
            return Mock(), (address, 5000)

        listener = Mock(accept=Mock(side_effect=lambda: connection("10.0.0.1")))
        listener.active_channels = {
            n: Mock(addr=("10.0.0.1", n)) for n in range(server.MAX_CLIENT_CONNECTIONS)
        }
        raw = listener.accept
        server.limit_clients(listener)
        self.assertIsNone(listener.accept())
        raw.side_effect = lambda: connection("10.0.0.2")
        self.assertEqual(listener.accept()[1][0], "10.0.0.2")
        raw.side_effect = lambda: None
        self.assertIsNone(listener.accept())

    def test_lifecycle(self):
        self.status(401)
        self.assertFalse(server.settings("devices", {})["enabled"])
        with self.assertRaises(ValueError):
            server.settings("devices", {"action": "create", "name": "test"})
        self.register()
        first = self.key
        server.initialize()
        self.assertEqual(json.loads(self.status())["version"], server.VERSION)
        devices = server.settings("devices", {})
        self.assertNotIn(first, json.dumps(devices))
        self.assertIsNotNone(devices["devices"][0]["last"])
        with closing(server.db()) as db:
            self.assertNotIn(first, "".join(db.iterdump()))
        self.register()
        server.settings(
            "devices", {"action": "revoke", "id": devices["devices"][0]["id"]}
        )
        second = self.key
        self.key = first
        self.status(401)
        self.key = second
        self.status()
        server.settings("devices", {"action": "disable"})
        server.settings("devices", {"action": "enable"})
        self.status(401)

    def test_scope(self):
        self.register()
        self.status(403, REMOTE_ADDR="203.0.113.1")
        self.status(403, HTTP_HOST="other.invalid")
        self.status(401, QUERY_STRING="key=invalid")
        for path in ("/settings", "/archive", "/learn", "/devices", "/prefs"):
            self.call(path, 403, HTTP_ORIGIN=server.ORIGIN, HTTP_X_LABELFORGE="1")
        self.call("/api/v1/settings", 404)
        self.call("/api/v1/parse", 405, method="GET")
        self.call("/api/v1/parse", 413, CONTENT_LENGTH=str(21 << 20))
        self.call("/api/v1/parse", 415, b"no", media="text/plain")
        self.call("/api/v1/parse", 422, b"no")
        self.call("/api/v1/render", 400, b"no", HTTP_X_OPTIONS='{"url":"x"}')

    def test_render_rejects_invalid_geometry(self):
        self.register()
        for options in (
            {"angle": 45},
            {"page": -1},
            {"box": [0, 1, 1, 0]},
            {"box": [0, 0, False, 1]},
        ):
            self.call(
                "/api/v1/render", 400, b"test", HTTP_X_OPTIONS=json.dumps(options)
            )

    def test_pdf_and_images(self):
        self.register()
        body = sheet()
        result = json.loads(self.call("/api/v1/parse", body=body))
        self.assertEqual(len(result["labels"]), 1)
        label = result["labels"][0]
        self.assertEqual((label["page"], label["angle"]), (0, 90))
        self.assertNotIn("identity", label)
        choice = json.dumps({k: label[k] for k in ("page", "box", "angle")})
        data = self.call("/api/v1/render", body=body, HTTP_X_OPTIONS=choice)
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            self.assertEqual(len(doc), 1)
            self.assertEqual(doc[0].rect, pymupdf.Rect(0, 0, 288, 432))
        for fmt in ("png", "jpeg"):
            buf = io.BytesIO()
            Image.new("RGB", (800, 1200), "white").save(buf, fmt)
            self.call("/api/v1/render", body=buf.getvalue(), media="image/" + fmt)
        self.assertFalse(list(server.STATE.glob("*.label")))

    def test_history(self):
        self.register()

        def label(w=40, h=60, **change):
            image = Image.new("RGB", (w, h), "white")
            buf = io.BytesIO()
            image.save(buf, "png")
            value = {
                "w": w,
                "h": h,
                "png": base64.b64encode(buf.getvalue()).decode(),
                "stream": base64.b64encode(zlib.compress(image.tobytes())).decode(),
            }
            return json.dumps(value | change).encode()

        def save(body, code=200):
            return json.loads(
                self.call("/api/v1/history", code, body, media="application/json")
            )

        def entries():
            return list(server.STATE.glob("*.label"))

        self.assertEqual(json.loads(self.status())["history"], 0)
        self.assertNotIn("saved", save(label(), 409))
        self.assertFalse(entries())
        server.settings("prefs", {"days": 7, "learning": True})
        self.assertEqual(json.loads(self.status())["history"], 7)
        self.assertEqual(save(label()), {"saved": True, "days": 7})
        history = server.settings("settings", {})["history"]
        self.assertEqual(len(history), 1)
        saved = server.settings("read", {"id": history[0][1]})
        self.assertEqual((saved["w"], saved["h"], saved["keep"]), (40, 60, True))
        bomb = base64.b64encode(zlib.compress(bytes(40 * 60 * 3 + 1))).decode()
        for body in (
            label(w=40) + b"x",
            label(keep=False),
            label(png=json.loads(label(h=61))["png"]),
            label(png="AAAA"),
            label(png=base64.b64encode(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR").decode()),
            label(stream=bomb),
            label(stream="AAAA"),
            json.dumps(json.loads(label()) | {"w": 0}).encode(),
            json.dumps(json.loads(label(w=1)) | {"w": True}).encode(),
            b"[]",
        ):
            save(body, 400)
        self.call("/api/v1/history", 415, label(), media="image/png")
        self.call("/api/v1/history", 405, method="GET")
        with patch.object(server, "MAX_HISTORY_ENTRIES", 1):
            save(label(), 507)
        self.assertEqual(len(entries()), 1)
        self.key = "lf_" + "A" * 43
        save(label(), 401)

    def test_camera_rotation(self):
        self.register()
        upright = Image.new("RGB", (800, 1200), "white")
        upright.paste("black", (0, 0, 800, 300))
        exif = Image.Exif()
        exif[274] = 6
        buf = io.BytesIO()
        upright.rotate(90, expand=True).save(buf, "JPEG", exif=exif)
        data = self.call("/api/v1/render", body=buf.getvalue(), media="image/jpeg")
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            pix = doc[0].get_pixmap()
            self.assertEqual((pix.width, pix.height), (288, 432))
            self.assertLess(pix.pixel(144, 30)[0], 40)
            self.assertGreater(pix.pixel(144, 400)[0], 215)
