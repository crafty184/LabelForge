"""Offline installer routing and local-access checks."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from install import accessctl, mac, update

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_dispatch(self):
        script = (ROOT / "install.sh").read_text().split("main() {")[0]
        with tempfile.TemporaryDirectory() as folder:
            for system, arch, pve, expected in [
                ("Linux", "x86_64", True, "pve"),
                ("Linux", "x86_64", False, "debian"),
                ("Darwin", "x86_64", False, "mac"),
                ("Darwin", "arm64", False, "mac"),
                ("Linux", "aarch64", False, "unsupported"),
                ("FreeBSD", "x86_64", False, "unsupported"),
            ]:
                Path(folder, "os-release").write_text("ID=debian\nVERSION_ID=13\n")
                code = (
                    script.replace("/etc/os-release", folder + "/os-release")
                    .replace("/run/systemd/system", folder)
                    .replace("/etc/pve", folder + "/none")
                    .replace("/usr/sbin/pveversion", folder + "/none")
                )
                code += f"\nuname() {{ if [[ $1 == -s ]]; then echo {system}; else echo {arch}; fi; }}\n"
                if pve:
                    code += "pveversion() { :; }\n"
                result = subprocess.check_output(
                    ["bash", "-c", code + "platform || echo unsupported"], text=True
                )
                self.assertEqual(result.strip(), expected)

    def test_native_network(self):
        addresses = [
            {
                "addr_info": [
                    {"local": host, "prefixlen": 24}
                    for host in ["203.0.113.3", "192.168.5.9"]
                ]
            }
        ]
        with (
            patch("sys.stdin.isatty", return_value=True),
            patch("shutil.which", return_value="/usr/sbin/ip"),
            patch("subprocess.check_output", return_value=json.dumps(addresses)),
            patch("builtins.input", side_effect=["", "1", "2"]),
        ):
            self.assertEqual(
                accessctl.network_plan(), ("127.0.0.1", "127.0.0.0/8", "locked")
            )
            self.assertEqual(
                accessctl.network_plan(), ("192.168.5.9", "192.168.5.0/24", "network")
            )
            with self.assertRaises(ValueError):
                accessctl.network_plan()

    def test_mac_failed_switch_restores_previous_service(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            for name in ("old", "bad"):
                (base / name).mkdir()
            with (
                patch.object(mac, "CURRENT", base / "current"),
                patch.object(mac, "PREVIOUS", base / "previous"),
                patch.object(mac, "stop"),
                patch.object(
                    mac, "start", side_effect=[RuntimeError("failed"), None]
                ) as start,
            ):
                mac.activate(mac.CURRENT, base / "old")
                with self.assertRaises(RuntimeError):
                    mac.switch(base / "bad")
                self.assertEqual(mac.CURRENT.resolve(), (base / "old").resolve())
                self.assertEqual(start.call_count, 2)

    def test_guest_compatibility(self):
        self.assertEqual(mac.FILES - update.REQUIRED, {"install/mac.py"})
        self.assertEqual(len(update.REQUIRED), 16)
        self.assertEqual(mac.url(mac.LOCAL), "http://127.0.0.1:8174")
