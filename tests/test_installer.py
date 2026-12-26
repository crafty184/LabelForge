"""Guest readiness and release compatibility checks."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
from wsgiref.simple_server import make_server

import server
from install import check, update

ROOT = Path(__file__).resolve().parents[1]


class Installer(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_release_compatibility(self):
        published = (ROOT / "install/release.json").read_bytes()
        self.assertEqual(published, (ROOT / "install/pilot.json").read_bytes())
        self.assertTrue(update.MANIFEST.endswith("/main/install/release.json"))
        bootstrap = (ROOT / "ct/labelforge.sh").read_text()
        embedded = bootstrap.split("<<'MANIFEST'\n", 1)[1].split("\nMANIFEST", 1)[0]
        self.assertEqual(json.loads(embedded), json.loads(published))

    def test_live_http(self):
        with patch.object(server, "STATE", self.root):
            server.initialize()
            with make_server("127.0.0.1", 0, server.app) as http:
                t = threading.Thread(target=http.handle_request, daemon=True)
                t.start()
                check.health("127.0.0.1", http.server_port, server.ORIGIN)
                t.join(timeout=5)
            self.assertFalse(list(self.root.glob("*.label")))

    def test_integrity(self):
        raw = io.BytesIO()
        manifest = dict(version=(ROOT / "VERSION").read_text().strip(), files={})
        with tarfile.open(fileobj=raw, mode="w:gz") as tar:
            # Release archives can put a subdirectory before any root file.
            for name in sorted(update.REQUIRED, key=lambda name: "/" not in name):
                manifest["files"][name] = hashlib.sha256(
                    (ROOT / name).read_bytes()
                ).hexdigest()
                tar.add(ROOT / name, arcname="snapshot/" + name)
        self.assertTrue(
            update.REQUIRED
            <= json.loads((ROOT / "install/release.json").read_bytes())["files"].keys()
        )
        update.unpack(manifest, self.root / "verified", raw.getvalue())
        manifest["files"]["worker.py"] = "0" * 64
        with self.assertRaises(ValueError):
            update.unpack(manifest, self.root, raw.getvalue())
        self.assertGreater(update.version("0.10.1"), update.version("0.9.1"))
