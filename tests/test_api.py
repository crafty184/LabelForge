"""Companion contract and privacy checks with synthetic documents only."""

import io
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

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
