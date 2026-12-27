"""Synthetic access tests. No real credentials, documents or network services."""

import hashlib
import io
import json
import secrets
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from wsgiref.simple_server import make_server

import access
import server
from install import accessctl, check


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = secrets.token_hex(20)
        cls.cfg = {
            "transport": "caddy",
            "mode": "password",
            "hosts": ["labels.example.org"],
            "clients": ["192.168.5.0/24"],
            "proxies": ["127.0.0.1"],
            "credential": access.credential("owner", cls.password),
        }
        cls.env = {
            "LF_HOST": "192.168.5.3",
            "LF_NETWORK": "192.168.5.0/24",
            "LF_PORT": "8174",
        }

    def setUp(self):
        self.policy = access.Policy(self.cfg)
        self.enterContext(patch.object(server, "POLICY", self.policy))
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "STATE", Path(root)))
        server.initialize()
        self.headers = {
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_HOST": "labels.example.org",
            "HTTP_X_LF_HTTPS": "yes",
            "HTTP_X_LF_CLIENT": "192.168.5.2",
            "HTTP_ORIGIN": "https://labels.example.org",
            "HTTP_X_LABELFORGE": "1",
        }

    def request(self, path, expected, body=None, **headers):
        data = json.dumps(body or {}).encode()
        env = dict(
            self.headers,
            PATH_INFO=path,
            REQUEST_METHOD="GET" if path in ("/", "/app.js") else "POST",
            CONTENT_LENGTH=str(len(data)),
        )
        env.update(headers)
        env["wsgi.input"] = io.BytesIO(data)
        response = []
        result = b"".join(
            server.app(env, lambda status, h: response.append((status, dict(h))))
        )
        status, self.response = response[0]
        self.assertEqual(int(status[:3]), expected, path)
        return result

    def login(self, remember=False):
        self.request(
            "/login",
            200,
            {"user": "owner", "password": self.password, "remember": remember},
        )
        cookie = self.response["Set-Cookie"]
        for flag in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/", "__Host-"):
            self.assertIn(flag, cookie)
        self.assertEqual("Max-Age=" in cookie, remember)
        self.headers["HTTP_COOKIE"] = cookie.split(";")[0]

    def test_companion_tls_and_web_session(self):
        self.request("/devices", 401, {"action": "enable"})
        self.login()
        self.request(
            "/devices",
            403,
            {"action": "enable"},
            HTTP_ORIGIN="https://other.example.org",
        )
        self.request("/devices", 200, {"action": "enable"})
        data = json.loads(
            self.request("/devices", 200, {"action": "create", "name": "test"})
        )
        self.headers.pop("HTTP_COOKIE")
        headers = {
            "HTTP_X_API_KEY": data["token"],
            "HTTP_ORIGIN": "chrome-extension://example",
            "REQUEST_METHOD": "GET",
        }
        self.request("/api/v1/status", 200, **headers)
        self.request("/api/v1/status", 403, HTTP_X_LF_HTTPS="no", **headers)
        self.request("/api/v1/status", 403, HTTP_X_LF_CLIENT="203.0.113.1", **headers)

    @patch("server.subprocess.run")
    def test_update_check(self, run):
        self.login()
        self.assertEqual(
            json.loads(self.request("/settings", 200))["version"], server.VERSION
        )
        self.request("/updates", 403, HTTP_ORIGIN="https://other.example.org")
        self.request("/updates", 400, {"url": "http://example.org"})
        with server.update_lock:
            self.request("/updates", 429)
        run.assert_not_called()
        with patch.object(server, "VERSION", "0.9.0"):
            for latest, status in [
                ("0.10.0", "available"),
                ("0.9.0", "current"),
                ("0.8.0", "ahead"),
            ]:
                manifest = {
                    "version": latest,
                    "ref": "a" * 40,
                    "files": {
                        "VERSION": hashlib.sha256((latest + "\n").encode()).hexdigest()
                    },
                }
                run.return_value.stdout = json.dumps(manifest).encode() + b"200"
                self.assertEqual(
                    json.loads(self.request("/updates", 200)),
                    {"installed": "0.9.0", "latest": latest, "status": status},
                )
                self.assertEqual(run.call_args.args[0][-1], server.update.MANIFEST)
                self.assertLess(run.call_args.kwargs["timeout"], 10)

    @patch("server.subprocess.run")
    def test_update_unavailable(self, run):
        self.login()
        for response in (b"{}200", b"bad200", b"{}301", b"x" * 65540 + b"200"):
            run.return_value.stdout = response
            self.request("/updates", 503)
        run.side_effect = OSError("private data")
        self.assertNotIn(b"private data", self.request("/updates", 503))
        self.request("/settings", 200)

    def test_login_logout(self):
        self.assertIn(b"Sign in", self.request("/", 200))
        for path in server.METADATA_ROUTES | {"/archive", "/parse", "/app.js"}:
            self.request(path, 401)
        self.login(True)
        summary = json.loads(self.request("/settings", 200))["access"]
        self.assertEqual(summary["client"], "192.168.5.2")
        self.assertEqual(summary["networks"], ["192.168.5.0/24"])
        self.assertEqual(summary["hosts"], ["labels.example.org"])
        self.assertNotIn("credential", summary)
        self.assertNotIn("proxies", summary)
        self.assertIn(b"Shipping labels", self.request("/", 200))
        self.assertEqual(
            json.loads(self.request("/settings", 200))["access"]["mode"], "password"
        )
        self.request("/logout", 200)
        self.assertIn("Max-Age=0", self.response["Set-Cookie"])
        self.request("/settings", 401)

    def test_expiry(self):
        with patch.object(access.time, "monotonic", return_value=100):
            self.login()
        with patch.object(access.time, "monotonic", return_value=1901):
            self.request("/settings", 401)
        self.policy.days = 0
        self.assertIn(b'id="rememberRow" hidden', self.request("/", 200))

    def test_throttle(self):
        with patch.object(access, "derive", return_value=b"bad"):
            for i in range(6):
                self.request(
                    "/login", 401 if i < 5 else 429, {"user": "owner", "password": "x"}
                )
        self.assertEqual(self.response["Retry-After"], "300")

    def test_boundaries(self):
        for key, value in {
            "REMOTE_ADDR": "192.168.5.2",
            "HTTP_X_LF_HTTPS": "",
            "HTTP_X_LF_CLIENT": "192.168.5.3,127.0.0.1",
            "HTTP_ORIGIN": "http://labels.example.org",
            "HTTP_HOST": "elsewhere.example",
            "HTTP_X_LABELFORGE": "",
        }.items():
            self.request("/login", 403, **{key: value})
        self.request(
            "/parse",
            403,
            HTTP_X_LF_CLIENT="",
            HTTP_X_LF_PROBE="1",
            HTTP_ORIGIN=server.ORIGIN,
        )
        self.request("/settings", 403, HTTP_X_LF_CLIENT="", HTTP_X_LF_PROBE="1")
        self.request("/settings", 401, HTTP_X_FORWARDED_FOR="127.0.0.1")

    def test_network_modes(self):
        with patch.object(
            server,
            "POLICY",
            access.Policy(dict(self.cfg, mode="mixed", bypass=["192.168.5.2"])),
        ):
            self.request("/settings", 200)
            self.request("/settings", 401, HTTP_X_LF_CLIENT="192.168.5.9")
        with patch.object(
            server,
            "POLICY",
            access.Policy(dict(self.cfg, transport="proxy", mode="external")),
        ):
            self.request("/settings", 403)
            self.request("/settings", 200, HTTP_X_LF_USER="owner")
            self.request(
                "/settings", 403, HTTP_X_LF_USER="owner", REMOTE_ADDR="192.168.5.2"
            )
        policy = access.Policy(accessctl.initial(self.env, "192.168.5.2"))
        peer = {"REMOTE_ADDR": "192.168.5.2", "HTTP_HOST": "192.168.5.3:8174"}
        self.assertEqual(policy.identify(peer)[2], "devices")
        with self.assertRaises(PermissionError):
            policy.identify(
                dict(
                    peer, REMOTE_ADDR="192.168.5.9", HTTP_X_FORWARDED_FOR="192.168.5.2"
                )
            )
        with self.assertRaises(PermissionError):
            access.Policy(accessctl.initial(self.env, "locked")).identify(peer)
        self.assertEqual(
            access.Policy(accessctl.initial(self.env, "network")).identify(peer)[2],
            "network",
        )

    def test_invalid(self):
        for changes in [
            {"transport": "http", "proxies": []},
            {"mode": "devices"},
            {"hosts": ["*"]},
            {"clients": ["0.0.0.0/0"]},
            {"proxies": ["127.0.0.0/8"]},
            {"mode": "mixed", "bypass": ["192.168.8.3"]},
        ]:
            with self.assertRaises(ValueError):
                access.Policy(dict(self.cfg, **changes))
        with patch.dict("os.environ", LF_ACCESS=str(server.STATE / "missing")):
            with self.assertRaises(FileNotFoundError):
                server.configured_access()

    def test_first_install_and_retry(self):
        env = server.STATE / "service"
        policy = server.STATE / "policy"
        env.write_text(
            "".join(f"{k}={v}\n" for k, v in self.env.items()) + f"LF_ACCESS={policy}\n"
        )
        with (
            patch.object(accessctl, "ENV", env),
            patch.object(accessctl, "FILE", policy),
            patch.object(accessctl.os, "geteuid", return_value=0),
            patch.object(accessctl.os, "fchown"),
            patch.object(accessctl.grp, "getgrnam"),
        ):
            accessctl.main(["init", "locked"])
            self.assertTrue(access.Policy(json.loads(policy.read_text())).local_only)
            self.assertEqual(policy.stat().st_mode & 0o777, 0o640)
            with self.assertRaises(ValueError):
                accessctl.main(["init", "network"])

    def test_render(self):
        for issuer, part in [
            ("internal", "tls internal"),
            ("porkbun", "{env.PORKBUN_API_SECRET_KEY}"),
        ]:
            config = accessctl.caddyfile(self.cfg, self.env, issuer)
            for item in (
                part,
                "127.0.0.1:8174",
                "bind 192.168.5.3",
                "X-LF-Client {remote_host}",
            ):
                self.assertIn(item, config)
            self.assertNotIn(self.cfg["credential"]["hash"], config)

    def test_backend_probe(self):
        with make_server("127.0.0.1", 0, server.app) as http:
            t = threading.Thread(target=http.handle_request, daemon=True)
            t.start()
            check.health("127.0.0.1", http.server_port, server.ORIGIN, server.STATE)
            t.join(timeout=5)
        self.assertFalse((server.STATE / "probe.sha256").exists())
