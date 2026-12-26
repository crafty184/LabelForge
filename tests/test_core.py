"""Offline checks for the pinned Community Scripts adapter."""

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest

from install import prepare

ROOT = Path(__file__).resolve().parents[1]


class Core(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = self.work / "verified"
        for name in prepare.REQUIRED | {"install/core-guest.sh"}:
            dest = self.root / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy(ROOT / name, dest)
        self.guest = self.work / "scripts/install/labelforge-install.sh"

    def test_metadata(self):
        meta = json.loads((ROOT / "json/labelforge.json").read_text())
        self.assertEqual(meta["interface_port"], 8174)
        self.assertFalse(meta["privileged"])
        method = meta["install_methods"][0]
        self.assertEqual(method["script"], "ct/labelforge.sh")
        self.assertEqual(
            method["resources"],
            {"cpu": 1, "ram": 1024, "hdd": 4, "os": "debian", "version": "13"},
        )

    def test_guest_handoff(self):
        # Replace the terminal install call with a recorder and redirect
        # session markers to the temporary test tree. Never run apt or pct.
        bindir = self.work / "bin"
        bindir.mkdir()
        ip = bindir / "ip"
        ip.write_text('#!/bin/sh\necho "2: eth0 inet $TEST_CIDR scope global"\n')
        ip.chmod(0o755)
        env = dict(
            os.environ,
            SESSION_ID="abcdef01",
            PATH=str(bindir) + ":" + os.environ["PATH"],
        )
        for scope, ipaddr, rc in [
            ("network", "192.168.5.23/24", 0),
            ("locked", "10.1.2.3/22", 0),
            ("10.1.2.4", "10.1.2.3/22", 0),
            ("network", "203.0.113.10/24", 1),
        ]:
            prepare.bundle(scope, self.root)
            script = self.guest.read_text()
            self.assertIn("bash install/labelforge-install.sh", script)
            script = script.replace(
                "/root/.install-", str(self.work) + "/test-"
            ).replace(
                "bash install/labelforge-install.sh",
                'echo "$LF_HOST $LF_NETWORK $LF_CLIENTS"; test -f install/accessctl.py && test -f web/login.js && test -f install/labelforge.service',
            )
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
                env=dict(env, TEST_CIDR=ipaddr),
            )
            self.assertEqual(result.returncode, rc, result.stderr)
            if rc == 0:
                subnet = "192.168.5.0/24" if scope == "network" else "10.1.0.0/22"
                self.assertIn(f"{ipaddr.split('/')[0]} {subnet} {scope}", result.stdout)
            self.assertTrue(
                (
                    self.work / ("test-abcdef01.failed" if rc else "test-abcdef01.done")
                ).exists()
            )

    def test_scope_validation(self):
        for scope in [
            "",
            "8.8.8.8",
            "127.0.0.1",
            "10.0.0.1/8",
            "a';exit 1;#",
            "network,locked",
        ]:
            with self.assertRaises(ValueError):
                prepare.bundle(scope, self.root)
        self.assertFalse(self.guest.exists())

    def test_corrupt_or_missing_engine(self):
        blob = io.BytesIO()
        with tarfile.open(fileobj=blob, mode="w:gz") as tar:
            tar.add(ROOT / "VERSION", arcname="snapshot/core/build.func")
        for name in ["core/build.func", "pve/backend.func"]:
            with self.assertRaises(ValueError):
                prepare.unpack_core(
                    self.work / "engine", {"files": {name: "bad"}}, blob.getvalue()
                )

    @unittest.skipUnless(
        os.getenv("LF_CORE_ARCHIVE"),
        "Set LF_CORE_ARCHIVE and LF_BASH for the real Core smoke test",
    )
    def test_pinned_engine(self):
        engine = self.work / "engine"
        lock = json.loads((ROOT / "install/core.json").read_text())
        prepare.unpack_core(
            engine, lock, Path(os.environ["LF_CORE_ARCHIVE"]).read_bytes()
        )
        prepare.adapt(engine)
        wizard = (engine / "ui/advanced.func").read_text()
        self.assertNotIn("Automatic Login", wizard)
        self.assertNotIn("Leave blank for automatic login", wizard)
        self.assertIn("pct enter", wizard)
        for name in ["install/prepare.py", "install/core-host.sh"]:
            shutil.copy(ROOT / name, self.root / name)
        bash = os.getenv("LF_BASH", "bash")
        for path in engine.glob("*/*.func"):
            subprocess.run([bash, "-n", str(path)], check=True)
        subprocess.run(
            [bash, str(ROOT / "tests/core-smoke.sh")],
            cwd=self.work,
            check=True,
            timeout=30,
        )
