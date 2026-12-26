"""Single-user LAN policy. No implicit trust of forwarding headers."""

import collections
import hashlib
import hmac
import ipaddress
import json
import logging
import re
import secrets
import threading
import time
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

COOKIE = "__Host-labelforge"
FLAGS = "; Path=/; Secure; HttpOnly; SameSite=Strict"
PRIVATE = [
    ipaddress.ip_network(c)
    for c in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
]
LOG = logging.getLogger("labelforge.access")


def networks(values, exact=False):
    if not isinstance(values, list) or len(values) > 64:
        raise ValueError("Invalid address list")
    result = []
    for value in values:
        n = ipaddress.IPv4Network(value)
        if not any(n.subnet_of(p) for p in PRIVATE) or (exact and n.prefixlen != 32):
            raise ValueError("Use private IPv4 addresses or a permitted subnet.")
        result.append(n)
    return result


def authority(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-z0-9.-]+(?::[0-9]{1,5})?", value
    ):
        raise ValueError("Use a lowercase hostname or IP and optional port.")
    parsed = urlsplit("//" + value)
    if (
        parsed.port == 0
        or len(value) > 259
        or any(
            not re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in parsed.hostname.split(".")
        )
    ):
        raise ValueError("Invalid server name")
    return value


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=192 << 20
    )


def credential(user, password):
    if (
        not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", user)
        or not 15 <= len(password) <= 256
    ):
        raise ValueError("Use a simple username and a password of 15–256 characters.")
    salt = secrets.token_bytes(16)
    return {"user": user, "salt": salt.hex(), "hash": derive(password, salt).hex()}


class Policy:
    def __init__(self, cfg):
        self.transport = cfg["transport"]
        self.mode = cfg["mode"]
        if self.transport not in ("http", "caddy", "proxy") or self.mode not in (
            "devices",
            "network",
            "password",
            "mixed",
            "external",
        ):
            raise ValueError("Unknown access mode")
        self.tls = self.transport != "http"
        self.password = self.mode in ("password", "mixed")
        if (self.password and not self.tls) or (
            self.mode == "external" and self.transport != "proxy"
        ):
            raise ValueError(
                "Login requires HTTPS and external identity requires a proxy."
            )
        if not isinstance(cfg["hosts"], list) or not 1 <= len(cfg["hosts"]) <= 16:
            raise ValueError("Missing hosts")
        self.hosts = {authority(h) for h in cfg["hosts"]}
        self.clients = networks(cfg["clients"], self.mode == "devices")
        self.local_only = self.transport == "caddy" or (
            not self.tls and self.clients == networks(["127.0.0.1"])
        )
        self.proxies = networks(cfg.get("proxies", []), True)
        self.bypass = networks(cfg.get("bypass", []), True)
        if (
            not self.clients
            or self.tls != bool(self.proxies)
            or (self.mode == "mixed") != bool(self.bypass)
        ):
            raise ValueError("Missing or conflicting access lists")
        if self.transport == "caddy" and self.proxies != networks(["127.0.0.1"]):
            raise ValueError("Local Caddy must use loopback")
        if any(not any(b.subnet_of(c) for c in self.clients) for b in self.bypass):
            raise ValueError("Trusted devices must be in the permitted network")
        self.idle = cfg.get("idle_minutes", 30)
        self.days = cfg.get("remember_days", 14)
        if (
            type(self.idle) != int
            or not 1 <= self.idle <= 720
            or type(self.days) != int
            or not 0 <= self.days <= 30
        ):
            raise ValueError("Invalid session limits")
        if self.password:
            self.user = cfg["credential"]["user"]
            self.salt = bytes.fromhex(cfg["credential"]["salt"])
            self.digest = bytes.fromhex(cfg["credential"]["hash"])
            if len(self.salt) != 16 or len(self.digest) != 64 or not self.user:
                raise ValueError("Missing credentials")
        self.sessions = {}
        self.attempts = collections.deque()
        self.lock = threading.Lock()
        self.hash_gate = threading.BoundedSemaphore(1)

    def identify(self, e):
        """Return effective peer, origin and grant type, or deny before reading the body."""
        peer = ipaddress.IPv4Address(e["REMOTE_ADDR"])
        host = e.get("HTTP_HOST", "").lower()
        if host not in self.hosts:
            raise PermissionError()
        if not self.tls and any(key.startswith("HTTP_X_LF_") for key in e):
            raise PermissionError()
        if self.tls:
            if (
                not any(peer in n for n in self.proxies)
                or e.get("HTTP_X_LF_HTTPS") != "yes"
            ):
                raise PermissionError()
            peer = ipaddress.IPv4Address(e.get("HTTP_X_LF_CLIENT", ""))
        if not any(peer in n for n in self.clients):
            raise PermissionError()
        origin = ("https://" if self.tls else "http://") + host
        if self.mode == "external" and not e.get("HTTP_X_LF_USER", "").strip():
            raise PermissionError()
        if self.password and any(peer in n for n in self.bypass):
            return str(peer), origin, "trusted device"
        if not self.password:
            return str(peer), origin, self.mode
        return str(peer), origin, "password"

    def session(self, e, origin, logout=False):
        cookie = SimpleCookie()
        cookie.load(e.get("HTTP_COOKIE", ""))
        if COOKIE not in cookie:
            return False
        token = cookie[COOKIE].value
        with self.lock:
            now = time.monotonic()
            record = self.sessions.get(token)
            if not record or record[0] != origin:
                return False
            if logout or min(record[1], record[2]) <= now:
                del self.sessions[token]
                return False
            if not record[3]:
                record[1] = now + self.idle * 60
            return True

    def login(self, body, peer, origin):
        data = json.loads(body)
        user, password = data.get("user"), data.get("password")
        remember = data.get("remember") is True and self.days > 0
        if (
            not isinstance(user, str)
            or not isinstance(password, str)
            or len(password) > 256
        ):
            raise ValueError()
        with self.lock:
            now = time.monotonic()
            while self.attempts and self.attempts[0][0] <= now - 300:
                self.attempts.popleft()
            if (
                len(self.attempts) >= 30
                or sum(p == peer for _, p in self.attempts) >= 5
                or not self.hash_gate.acquire(False)
            ):
                LOG.warning("Login throttled from %s", peer)
                return "429 Too Many Requests", None
            self.attempts.append((now, peer))
        try:
            ok = (
                hmac.compare_digest(derive(password, self.salt), self.digest)
                and user == self.user
            )
        finally:
            self.hash_gate.release()
        if not ok:
            LOG.warning("Login failed from %s", peer)
            return "401 Unauthorized", None
        with self.lock:
            LOG.warning("Login succeeded from %s", peer)
            self.attempts = collections.deque(
                (t, p) for t, p in self.attempts if p != peer
            )
            self.sessions = {
                k: v for k, v in self.sessions.items() if min(v[1:3]) > now
            }
            if len(self.sessions) >= 64:
                self.sessions.pop(next(iter(self.sessions)))
            token = secrets.token_urlsafe(32)
            lifetime = self.days * 86400 if remember else 43200
            self.sessions[token] = [
                origin,
                now + (lifetime if remember else self.idle * 60),
                now + lifetime,
                remember,
            ]
        return "200 OK", COOKIE + "=" + token + FLAGS + (
            f"; Max-Age={lifetime}" if remember else ""
        )
