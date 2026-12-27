"""LabelForge local service. No job storage. Each PDF gets a fresh process."""

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import zlib
from contextlib import closing
from pathlib import Path

from waitress import create_server

import access
from install import update

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text().strip()
STATE = Path(os.getenv("LF_STATE", ROOT / ".state"))
HOST = os.getenv("LF_HOST", "127.0.0.1")
PORT = int(os.getenv("LF_PORT", "8174"))
NETWORK = ipaddress.ip_network(os.getenv("LF_NETWORK", "127.0.0.0/8"))
ORIGIN = os.getenv("LF_ORIGIN", f"http://{HOST}:{PORT}")


def check_updates():
    # Fixed public feed only. No redirects, curl config, user data or installer execution.
    result = subprocess.run(
        [
            "curl",
            "-qfs",
            "--proto",
            "=https",
            "--max-time",
            "7",
            "--max-filesize",
            "65536",
            "--write-out",
            "%{http_code}",
            update.MANIFEST,
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=9,
        check=True,
    )
    if result.stdout[-3:] != b"200" or len(result.stdout) > 65539:
        raise ValueError("Invalid update response")
    manifest = json.loads(result.stdout[:-3])
    latest = manifest["version"]
    if (
        len(latest) > 32
        or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", manifest["ref"])
        or manifest["files"]["VERSION"]
        != hashlib.sha256((latest + "\n").encode()).hexdigest()
    ):
        raise ValueError("Invalid manifest")
    current, remote = update.version(VERSION), update.version(latest)
    return {
        "installed": VERSION,
        "latest": latest,
        "status": "available"
        if remote > current
        else "current"
        if remote == current
        else "ahead",
    }


def configured_access():
    path = os.getenv("LF_ACCESS")
    if path is not None:
        return access.Policy(json.loads(Path(path).read_text()))
    # Preserve the exact peer and Host restrictions of installations without a policy.
    return None


POLICY = configured_access()
if POLICY and POLICY.local_only:
    HOST = "127.0.0.1"
SECRET = secrets.token_bytes(32)
gate = threading.BoundedSemaphore(1)
lock = threading.Lock()
seen = {}
update_lock = threading.Lock()
METADATA_ROUTES = {
    "/updates",
    "/settings",
    "/devices",
    "/learn",
    "/forget",
    "/prefs",
    "/read",
    "/remove",
}
MAX_HISTORY_BYTES = 200 << 20
MAX_HISTORY_ENTRIES = 500
MAX_PROFILES = 512
MAX_CLIENT_CONNECTIONS = 10
assets = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/login.js": ("login.js", "text/javascript"),
}


def db():
    return sqlite3.connect(STATE / "settings.db")


def initialize():
    os.umask(0o077)
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(db()) as c:
        c.executescript("""
          CREATE TABLE IF NOT EXISTS prefs(days INTEGER, learning INTEGER);
          INSERT INTO prefs SELECT 0,1 WHERE NOT EXISTS(SELECT 1 FROM prefs);
          CREATE TABLE IF NOT EXISTS companion(enabled INTEGER NOT NULL);
          INSERT INTO companion SELECT 0 WHERE NOT EXISTS(SELECT 1 FROM companion);
          CREATE TABLE IF NOT EXISTS devices(
              id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
              digest BLOB UNIQUE NOT NULL, created INTEGER NOT NULL, last_used INTEGER);
          CREATE TABLE IF NOT EXISTS profiles(sig TEXT PRIMARY KEY, data TEXT);
        """)
    purge()


def purge():
    with closing(db()) as c:
        days = c.execute("select days from prefs").fetchone()[0]
    for f in STATE.glob("*.label"):
        if not days or f.stat().st_mtime < time.time() - days * 86400:
            f.unlink(missing_ok=True)


def maintenance():
    while True:
        time.sleep(3600)
        with lock:
            purge()


def profiles(c):
    return {k: json.loads(v) for k, v in c.execute("select * from profiles")}


def archive(data):
    """Store only finalized label pixels, never accept active PDFs for re-serving."""
    label = {k: data[k] for k in ("w", "h", "stream", "png")}
    label["keep"] = bool(data.get("keep"))
    if not (
        all(type(label[k]) == int and 0 < label[k] <= 6000000 for k in ("w", "h"))
        and label["w"] * label["h"] <= 6000000
        and all(re.fullmatch("[A-Za-z0-9+/=]+", label[k]) for k in ("png", "stream"))
    ):
        raise ValueError()
    payload = json.dumps(label).encode()
    entries = list(STATE.glob("*.label"))
    if (
        len(entries) >= MAX_HISTORY_ENTRIES
        or len(payload) + sum(f.stat().st_size for f in entries) > MAX_HISTORY_BYTES
    ):
        return {"error": "History full. Clear older entries."}
    target = STATE / (secrets.token_hex(12) + ".label")
    try:
        with target.open("xb") as f:
            f.write(payload)
    except OSError:
        target.unlink(missing_ok=True)
        raise
    return {}


def genuine_pixels(data):
    """Check that both images from a device really are one bitmap of the stated size."""
    w, h = data["w"], data["h"]
    if type(w) is not int or type(h) is not int or not (0 < w * h <= 6000000 and w > 0):
        return False
    png = base64.b64decode(data["png"], validate=True)
    if png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR":
        return False
    if struct.unpack(">II", png[16:24]) != (w, h):
        return False
    size = w * h * 3
    inflate = zlib.decompressobj()
    pixels = inflate.decompress(base64.b64decode(data["stream"], validate=True), size)
    return (
        len(pixels) == size
        and not inflate.decompress(inflate.unconsumed_tail, 1)
        and inflate.eof
        and not inflate.unused_data
    )


def history_days():
    with closing(db()) as c:
        return c.execute("select days from prefs").fetchone()[0]


def flat(body):
    """Refuse bodies that would expand into millions of objects when parsed."""
    return sum(body.count(mark) for mark in (b"{", b"[", b",")) <= 4096


def save_label(body):
    """Add one label for a device key, which can never read or delete history."""
    if not flat(body):
        raise ValueError()
    data = json.loads(body)
    if (
        not isinstance(data, dict)
        or set(data) != {"w", "h", "png", "stream"}
        or not all(isinstance(data[k], str) for k in ("png", "stream"))
        or not genuine_pixels(data)
    ):
        raise ValueError()
    # The extension already prints this bitmap edge to edge. Keep it that way.
    data["keep"] = True
    with lock:
        purge()
        days = history_days()
        if not days:
            return {"error": "Label history is off."}, "409 Conflict"
        result = archive(data)
    if result:
        return result, "507 Insufficient Storage"
    return {"saved": True, "days": days}, "200 OK"


def device_settings(c, data):
    """Called only after the usual web UI origin and session checks."""
    action = data.get("action", "list")
    token = None
    if action == "enable":
        c.execute("update companion set enabled=1")
    elif action == "disable":
        c.execute("update companion set enabled=0")
        c.execute("delete from devices")
    elif action == "revoke":
        if type(data.get("id")) is not int:
            raise ValueError()
        c.execute("delete from devices where id=?", (data["id"],))
    elif action == "create":
        name = data["name"].strip()
        if not c.execute("select enabled from companion").fetchone()[0]:
            raise ValueError()
        if (
            not name.isprintable()
            or not 1 <= len(name) <= 64
            or c.execute("select count(*) from devices").fetchone()[0] >= 32
        ):
            return {
                "error": "Use a device name of 1–64 characters and at most 32 keys."
            }
        token = "lf_" + secrets.token_urlsafe(32)
        c.execute(
            "insert into devices(name,digest,created) values(?,?,?)",
            (name, hashlib.sha256(token.encode()).digest(), int(time.time())),
        )
    elif action != "list":
        raise ValueError()
    devices = [
        {"id": i, "name": n, "created": t, "last": last}
        for i, n, t, last in c.execute(
            "select id,name,created,last_used from devices order by id desc"
        )
    ]
    return {
        "enabled": bool(c.execute("select enabled from companion").fetchone()[0]),
        "devices": devices,
        "token": token,
    }


def companion(e, reply):
    # Host, client network and trusted-proxy checks have already run.
    key = e.get("HTTP_X_API_KEY", "")
    if e.get("QUERY_STRING") or not re.fullmatch(r"lf_[A-Za-z0-9_-]{43}", key):
        return reply(b"{}", "401 Unauthorized")
    digest = hashlib.sha256(key.encode()).digest()
    with closing(db()) as c, c:
        if not c.execute(
            "update devices set last_used=? where digest=? and (select enabled from companion)=1",
            (int(time.time()), digest),
        ).rowcount:
            return reply(b"{}", "401 Unauthorized")
    path = e["PATH_INFO"]
    if path == "/api/v1/status":
        if e["REQUEST_METHOD"] != "GET":
            return reply(b"{}", "405 Method Not Allowed")
        return reply(
            json.dumps(
                {
                    "app": "LabelForge",
                    "api": 1,
                    "version": VERSION,
                    "history": history_days(),
                }
            ).encode()
        )
    if path not in ("/api/v1/parse", "/api/v1/render", "/api/v1/history"):
        return reply(b"{}", "404 Not Found")
    if e["REQUEST_METHOD"] != "POST":
        return reply(b"{}", "405 Method Not Allowed")
    size = int(e.get("CONTENT_LENGTH") or 0)
    if not 0 < size <= 20 << 20:
        return reply(b"{}", "413 Payload Too Large")
    media = e.get("CONTENT_TYPE", "").partition(";")[0].lower()
    if path == "/api/v1/history":
        if media != "application/json":
            return reply(b"{}", "415 Unsupported Media Type")
        try:
            value, status = save_label(e["wsgi.input"].read(size))
        except (
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
            struct.error,
            zlib.error,
        ):
            return reply(b"{}", "400 Bad Request")
        return reply(json.dumps(value).encode(), status)
    if media not in ("application/pdf", "image/jpeg", "image/png"):
        return reply(b"{}", "415 Unsupported Media Type")
    opts = {"limit": 50}
    if path.endswith("/render"):
        raw = e.get("HTTP_X_OPTIONS", "{}")
        if len(raw) > 512:
            return reply(b"{}", "400 Bad Request")
        choice = json.loads(raw)
        if not isinstance(choice, dict) or set(choice) - {"page", "box", "angle"}:
            raise ValueError()
        opts.update(
            page=choice.get("page", 0),
            box=choice.get("box", [0, 0, 1, 1]),
            angle=choice.get("angle", 0),
        )
        box = opts["box"]
        if (
            type(opts["page"]) is not int
            or not 0 <= opts["page"] < opts["limit"]
            or type(opts["angle"]) is not int
            or opts["angle"] not in (0, 90, 180, 270)
            or not isinstance(box, list)
            or len(box) != 4
            or any(type(n) not in (int, float) for n in box)
            or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1)
        ):
            raise ValueError()
    result = process(e["wsgi.input"].read(size), opts, media=media)
    if "error" in result:
        status = (
            "503 Service Unavailable"
            if result["error"].startswith("Processor busy")
            else "422 Unprocessable Entity"
        )
        return reply(json.dumps({"error": result["error"]}).encode(), status)
    if "pdf" in result:
        return reply(
            base64.b64decode(result["pdf"], validate=True), mime="application/pdf"
        )
    labels = [
        dict(page=i, **{k: item[k] for k in ("png", "w", "h", "ready", "box", "angle")})
        for i, page in enumerate(result["pages"])
        for item in page["labels"]
    ]
    return reply(json.dumps({"labels": labels}).encode())


def settings(op, data):
    with closing(db()) as c, c:
        days, learning = c.execute("select * from prefs").fetchone()
        if op == "devices":
            return device_settings(c, data)
        if op == "prefs":
            if type(data["days"]) is not int or type(data["learning"]) is not bool:
                raise ValueError()
            days = data["days"]
            if days not in (0, 7, 30, 90):
                raise ValueError()
            learning = int(bool(data["learning"]))
            c.execute("update prefs set days=?,learning=?", (days, learning))
            c.commit()
        if op == "forget":
            sig = data["sig"]
            c.execute("delete from profiles where sig=? or ?='all'", (sig, sig))
            seen.clear()
        if op == "learn" and learning:
            sig = data["sig"]
            box = data["box"]
            angle = data["angle"]
            if not (
                re.fullmatch("[a-f0-9]{24}", sig)
                and angle in (0, 90, 180, 270)
                and len(box) == 4
                and all(0 <= v <= 1 for v in box)
                and box[2] > box[0]
                and box[3] > box[1]
            ):
                raise ValueError()
            existing = profiles(c)
            if sig not in existing and len(existing) >= MAX_PROFILES:
                return {
                    "error": "Layout limit reached. Forget unused profiles in Settings."
                }
            old = existing.get(sig, {})
            same = (
                old.get("angle") == angle
                and max(abs(a - b) for a, b in zip(old["box"], box)) < 0.01
            )
            token = (sig, str(data["doc"])[:64])
            if len(seen) > 4096:
                seen.clear()
            count = old.get("count", 0) if same else 0
            if data.get("reset"):
                if token in seen and same:
                    count -= 1
                    seen.pop(token)
                else:
                    return {}
            else:
                count += int(not same or token not in seen)
                seen[token] = True
            if count:
                record = dict(
                    box=[round(x, 5) for x in box],
                    angle=angle,
                    count=count,
                    corrections=old.get("corrections", 0) + 1,
                )
                c.execute(
                    "insert or replace into profiles values (?,?)",
                    (sig, json.dumps(record)),
                )
            else:
                c.execute("delete from profiles where sig=?", (sig,))
            return {}
        purge()
        if op == "archive" and days:
            result = archive(data)
            if result:
                return result
        if op in ("read", "remove"):
            for f in STATE.glob("*.label"):
                if f.stem == data["id"]:
                    if op == "read":
                        return json.loads(f.read_text())
                    f.unlink()
                elif op == "remove" and data["id"] == "all":
                    f.unlink()
        history = sorted(
            [[f.stat().st_mtime, f.stem] for f in STATE.glob("*.label")], reverse=True
        )
        return dict(days=days, learning=learning, profiles=profiles(c), history=history)


def process(body, opts, probe=False, media=None):
    if not gate.acquire(timeout=3):
        return {"error": "Processor busy. Try again shortly."}
    try:
        if not isinstance(opts, dict) or set(opts) not in (
            {"limit"},
            {"limit", "page", "box", "angle"},
        ):
            raise ValueError()
        if type(opts["limit"]) is not int or not 1 <= opts["limit"] <= 50:
            raise ValueError()
        if "box" in opts and (
            type(opts["page"]) is not int or not 0 <= opts["page"] < opts["limit"]
        ):
            raise ValueError()
        with closing(db()) as c:
            opts["profiles"] = (
                profiles(c)
                if not probe and c.execute("select learning from prefs").fetchone()[0]
                else {}
            )
        if media:
            opts["media"] = media
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "worker.py")],
            input=json.dumps(opts).encode() + b"\n" + body,
            timeout=60,
            env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode:
            return {"error": "Worker unavailable or processing limit exceeded."}
        value = json.loads(result.stdout)
        for page in value.get("pages", []):
            for label in page["labels"]:
                identity = label.pop("identity", None)
                if identity:
                    label["key"] = hmac.new(
                        SECRET, identity.encode(), hashlib.sha256
                    ).hexdigest()
        value["doc"] = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
        return value
    except subprocess.TimeoutExpired:
        return {"error": "Processing exceeded 60 seconds."}
    finally:
        gate.release()


def app(e, start):
    extra = []

    def reply(body, status="200 OK", mime="application/json"):
        start(
            status,
            [
                *extra,
                ("Content-Type", mime),
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
                ("Referrer-Policy", "no-referrer"),
                ("Cross-Origin-Resource-Policy", "same-origin"),
                ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
                (
                    "Content-Security-Policy",
                    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-src blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                ),
            ],
        )
        return [body]

    try:
        path = e["PATH_INFO"]
        method = e["REQUEST_METHOD"]
        # The install check is authorized only for its exact locally generated body.
        # Never accept the probe over a reverse proxy or for settings and history.
        probe = (
            path == "/parse"
            and method == "POST"
            and e["REMOTE_ADDR"] == HOST
            and e.get("HTTP_X_LF_PROBE") == "1"
            and not e.get("HTTP_X_LF_CLIENT")
        )
        origin = ORIGIN
        peer = e["REMOTE_ADDR"]
        grant = "network"
        if probe:
            pass
        elif POLICY:
            try:
                peer, origin, grant = POLICY.identify(e)
            except (PermissionError, ValueError):
                return reply(b"{}", "403 Forbidden")
        elif (
            ipaddress.ip_address(e["REMOTE_ADDR"]) not in NETWORK
            or e.get("HTTP_HOST") != ORIGIN.split("//")[1]
        ):
            return reply(b"{}", "403 Forbidden")
        if path.startswith("/api/v1/"):
            return companion(e, reply)
        if "HTTP_X_API_KEY" in e:
            return reply(b"{}", "403 Forbidden")
        if method == "POST" and (
            e.get("HTTP_ORIGIN") != origin or e.get("HTTP_X_LABELFORGE") != "1"
        ):
            return reply(b"{}", "403 Forbidden")
        if grant == "password":
            if method == "POST" and path == "/login":
                size = int(e["CONTENT_LENGTH"])
                if not 0 < size <= 4096:
                    return reply(b"{}", "400 Bad Request")
                status, cookie = POLICY.login(e["wsgi.input"].read(size), peer, origin)
                if cookie:
                    extra.append(("Set-Cookie", cookie))
                if status.startswith("429"):
                    extra.append(("Retry-After", "300"))
                return reply(b"{}", status)
            if method == "POST" and path == "/logout":
                POLICY.session(e, origin, logout=True)
                extra.append(
                    ("Set-Cookie", access.COOKIE + "=" + access.FLAGS + "; Max-Age=0")
                )
                return reply(b"{}")
            if not POLICY.session(e, origin):
                if method == "GET" and path == "/":
                    days = POLICY.days
                    html = (
                        (ROOT / "web/login.html")
                        .read_text()
                        .replace("REMEMBER_DAYS", str(days))
                    )
                    if not days:
                        html = html.replace(
                            'id="rememberRow"', 'id="rememberRow" hidden'
                        )
                    return reply(html.encode(), mime="text/html; charset=utf-8")
                if method != "GET" or path not in ("/style.css", "/login.js"):
                    return reply(b'{"error":"Please sign in."}', "401 Unauthorized")
        if method == "GET" and path in assets:
            file, mime = assets[path]
            return reply((ROOT / "web" / file).read_bytes(), mime=mime)
        if method != "POST":
            return reply(b"{}", "405 Method Not Allowed")
        if path not in METADATA_ROUTES and path not in ("/parse", "/archive"):
            return reply(b'{"error":"Unknown endpoint."}', "404 Not Found")
        size = int(e["CONTENT_LENGTH"])
        if size < 0 or (path in METADATA_ROUTES and size > 4096):
            return reply(b'{"error":"Invalid request size."}', "413 Payload Too Large")
        if size > 20 << 20:
            return reply(b'{"error":"File exceeds 20 MiB."}', "413 Payload Too Large")
        body = e["wsgi.input"].read(size)
        if path == "/parse":
            if probe:
                stamp = STATE / "probe.sha256"
                nonce = e.get("HTTP_X_LF_NONCE", "")
                if (
                    not re.fullmatch("[a-f0-9]{64}", nonce)
                    or not stamp.is_file()
                    or time.time() - stamp.stat().st_mtime > 90
                    or not hmac.compare_digest(
                        stamp.read_text(),
                        hashlib.sha256(nonce.encode() + body).hexdigest(),
                    )
                ):
                    return reply(b"{}", "403 Forbidden")
                stamp.unlink()
                value = process(body, {"limit": 2}, probe=True)
            else:
                value = process(body, json.loads(e["HTTP_X_OPTIONS"]))
        elif path == "/updates":
            if json.loads(body) != {}:
                raise ValueError()
            if not update_lock.acquire(blocking=False):
                return reply(
                    b'{"error":"Another update check is in progress."}',
                    "429 Too Many Requests",
                )
            try:
                value = check_updates()
            except (
                OSError,
                subprocess.SubprocessError,
                ValueError,
                KeyError,
                TypeError,
                RecursionError,
            ):
                return reply(
                    b'{"error":"Could not verify the latest version on GitHub. Local printing still works."}',
                    "503 Service Unavailable",
                )
            finally:
                update_lock.release()
        else:
            if not flat(body):
                raise ValueError()
            with lock:
                data = json.loads(body)
                if not isinstance(data, dict):
                    raise ValueError()
                value = settings(path[1:], data)
                if path == "/settings":
                    value["version"] = VERSION
                    value["access"] = {
                        "mode": grant,
                        "https": origin.startswith("https://"),
                        "transport": POLICY.transport if POLICY else "legacy",
                        "idle": POLICY.idle if POLICY else 0,
                        "client": peer,
                        "hosts": sorted(POLICY.hosts)
                        if POLICY
                        else [origin.split("//")[1]],
                        "networks": [str(n) for n in POLICY.clients if n.prefixlen < 32]
                        if POLICY
                        else [str(NETWORK)],
                        "devices": sum(n.prefixlen == 32 for n in POLICY.clients)
                        if POLICY
                        else 0,
                    }
        return reply(json.dumps(value).encode())
    except Exception:
        return reply(b'{"error":"Unable to process request."}', "400 Bad Request")


def limit_clients(server, most=MAX_CLIENT_CONNECTIONS):
    """Stop one device from holding every connection. A proxy has one address."""
    accept = server.accept

    def guarded():
        pair = accept()
        if pair and most <= sum(
            channel.addr[0] == pair[1][0]
            for channel in list(server.active_channels.values())
        ):
            pair[0].close()
            return None
        return pair

    server.accept = guarded


if __name__ == "__main__":
    initialize()
    threading.Thread(target=maintenance, daemon=True).start()
    server = create_server(
        app,
        host=HOST,
        port=PORT,
        threads=3,
        connection_limit=16,
        max_request_body_size=(20 << 20) + 1,
        inbuf_overflow=22 << 20,
        outbuf_overflow=64 << 20,
        channel_timeout=30,
        cleanup_interval=10,
    )
    if not (POLICY and POLICY.tls):
        limit_clients(server)
    server.run()
