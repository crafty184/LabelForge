import io
import json
import sys
import hashlib
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from wsgiref.simple_server import make_server

import server

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "install"))
import check
import pve
import update
import wizard as ui


def choices():
    return dict(
        method={"static": "Static", "dhcp": "DHCP"},
        bridge={"vmbr0": "vmbr0"},
        cache={"local": "local"},
        pool={"ssd": "ssd"},
        verbose={"yes": "Yes", "no": "No"},
    )


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        state = patch.object(ui, "STATE", self.root)
        state.start()
        self.addCleanup(state.stop)
        self.p = dict(ui.DEFAULTS, id="432", cache="local", pool="ssd")

    def test_default_cancel_and_storage(self):
        with patch.object(ui, "dialog", side_effect=["default", "locked", ""]) as d:
            self.assertEqual(
                ui.configure("432", choices(), lambda v: True),
                dict(self.p, access="locked"),
            )
            self.assertEqual(d.call_count, 3)
        with patch.object(ui, "dialog", side_effect=["default", None, None]):
            self.assertIsNone(ui.configure("432", choices(), lambda v: True))
        c = choices()
        c["pool"]["hdd"] = "Hard disk"
        with patch.object(ui, "dialog", side_effect=["default", "hdd", "network", ""]):
            self.assertEqual(ui.configure("432", c, lambda v: True)["pool"], "hdd")

    def test_advanced_back_invalid_and_save(self):
        answers = [
            "advanced",
            "432",
            None,
            "433",
            "home",
            "1",
            "",
            "8",
            "2",
            "2048",
            "vmbr0",
            "static",
            "192.168.7.50/24",
            "192.168.7.1",
            "192.168.7.1",
            "23",
            "",
            "yes",
            "devices",
            "192.168.7.2",
            "",
            "",
        ]
        with patch.object(ui, "dialog", side_effect=answers):
            plan = ui.configure("432", choices(), lambda v: True)
        args = pve.create_args(plan, "template")
        self.assertIn("433", args)
        self.assertIn("ssd:8", args)
        self.assertIn(
            "name=eth0,bridge=vmbr0,ip=192.168.7.50/24,type=veth,gw=192.168.7.1,tag=23",
            args,
        )
        with patch.object(ui, "dialog", side_effect=["app", "locked", ""]):
            saved = ui.configure("444", choices(), lambda v: True)
        self.assertEqual(
            (saved["id"], saved["method"], saved["cores"]), ("444", "dhcp", "2")
        )
        self.assertNotIn(
            "gateway", json.loads((self.root / "labelforge.json").read_text())
        )

    def test_validation(self):
        for k, v in [
            ("id", "12"),
            ("pool", "absent"),
            ("bridge", "other"),
            ("vlan", "4095"),
            ("hostname", "host;echo"),
        ]:
            with self.assertRaises(ValueError):
                ui.validate(k, dict(self.p, **{k: v}), choices(), lambda v: True)
        for host, subnet in [
            ("192.168.2.3/24", "192.168.0.0/16"),
            ("8.8.8.8/24", ""),
            ("127.0.0.1/8", ""),
        ]:
            with self.assertRaises(ValueError):
                ui.effective(host, subnet)
        f = self.root / "bad"
        f.write_text('{"post_install":"hook"}')
        with self.assertRaises(ValueError):
            ui.load(f, self.p)

    def test_host_stages(self):
        def read(*cmd):
            if "available" in cmd:
                return "system debian-13-standard_13.10-1_amd64.tar.zst"
            if "exec" in cmd:
                return "2: eth0 inet 192.168.7.50/24"
            return ""

        build = pve.Build(dict(self.p, clients="192.168.7.2"), io.StringIO())
        with (
            patch.object(pve, "free", return_value=True),
            patch.object(pve, "output", side_effect=read),
            patch.object(build, "run") as commands,
            patch.object(ui, "message"),
        ):
            build.provision()
            calls = [c.args for c in commands.call_args_list]
            self.assertIn(("pct", "start", "432"), calls)
            self.assertIn("LF_CLIENTS=192.168.7.2", calls[-2])
            self.assertIn("LF_NETWORK=192.168.7.0/24", calls[-2])
            self.assertIn("http://192.168.7.50:8174", calls[-1][-1])
            self.assertFalse(any("destroy" in cmd for cmd in calls))
        with (
            patch.object(pve, "free", return_value=False),
            patch.object(build, "run") as c,
        ):
            with self.assertRaises(RuntimeError):
                build.create()
            c.assert_not_called()

    def test_guest_directory_mask(self):
        build = pve.Build(self.p, io.StringIO())
        # Exercise a real child under the wizard's private mask.
        previous = pve.os.umask(0o077)
        try:
            build.run("mkdir", str(self.root / "etc"))
            (self.root / "private").touch()
        finally:
            pve.os.umask(previous)
        self.assertEqual((self.root / "etc").stat().st_mode & 0o777, 0o755)
        self.assertEqual((self.root / "private").stat().st_mode & 0o777, 0o600)

    def test_guest_resolver_unreadable(self):
        build = pve.Build(self.p, io.StringIO())
        with patch.object(
            pve, "output", side_effect=pve.subprocess.CalledProcessError(1, "test")
        ) as read:
            with self.assertRaisesRegex(RuntimeError, "_apt.*resolv.conf"):
                build.connectivity()
            read.assert_called_once_with(
                "pct",
                "exec",
                "432",
                "--",
                "runuser",
                "-u",
                "_apt",
                "--",
                "test",
                "-r",
                "/etc/resolv.conf",
            )

    def test_guest_network_readiness(self):
        build = pve.Build(self.p, io.StringIO())
        route = "default via 192.168.7.1 dev eth0"
        with patch.object(pve.time, "sleep"), patch.object(pve, "output") as read:
            read.return_value = ""
            with self.assertRaisesRegex(RuntimeError, "no IPv4 default route"):
                build.connectivity()
            read.side_effect = [""] + [route, "address", ""] * 3
            with self.assertRaisesRegex(RuntimeError, "security.debian.org"):
                build.connectivity()
            read.side_effect = [
                "",
                route,
                pve.subprocess.CalledProcessError(124, "timeout"),
                route,
                "address",
                "address",
            ]
            build.connectivity()
            self.assertIn("security.debian.org", read.call_args.args)
            self.assertIn("_apt", read.call_args.args)

    def test_failure_and_retry(self):
        b = pve.Build(self.p, io.StringIO())
        with (
            patch.object(ui, "menu", return_value="verbose"),
            patch.object(b, "run", side_effect=[RuntimeError("DNS"), None]) as action,
        ):
            b.step("Install", action)
            self.assertEqual(action.call_count, 2)
        with (
            patch.object(ui, "menu", return_value="stop"),
            patch.object(b, "run", side_effect=RuntimeError("Disk")),
        ):
            with self.assertRaises(RuntimeError):
                b.step("Install", b.run)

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
        manifest = dict(version=(pve.ROOT / "VERSION").read_text().strip(), files={})
        with tarfile.open(fileobj=raw, mode="w:gz") as tar:
            for name in pve.FILES:
                manifest["files"][name] = hashlib.sha256(
                    (pve.ROOT / name).read_bytes()
                ).hexdigest()
                tar.add(pve.ROOT / name, arcname="snapshot/" + name)
        self.assertEqual(update.REQUIRED, set(pve.FILES))
        update.unpack(manifest, self.root, raw.getvalue())
        manifest["files"]["worker.py"] = "0" * 64
        with self.assertRaises(ValueError):
            update.unpack(manifest, self.root, raw.getvalue())
        self.assertGreater(update.version("0.10.1"), update.version("0.9.1"))
