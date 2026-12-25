"""LabelForge local service. No job storage. Each PDF gets a fresh process."""

import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing

from waitress import serve

ROOT = Path(__file__).resolve().parent
STATE = Path(os.getenv("LF_STATE", ROOT / ".state"))
HOST = os.getenv("LF_HOST", "127.0.0.1")
PORT = int(os.getenv("LF_PORT", "8174"))
NETWORK = ipaddress.ip_network(os.getenv("LF_NETWORK", "127.0.0.0/8"))
ORIGIN = os.getenv("LF_ORIGIN", f"http://{HOST}:{PORT}")
SECRET = secrets.token_bytes(32)
gate = threading.BoundedSemaphore(1)
lock = threading.Lock()
seen = {}
METADATA_ROUTES = {"/settings", "/learn", "/forget", "/prefs", "/read", "/remove"}
MAX_HISTORY_BYTES = 200 << 20
MAX_HISTORY_ENTRIES = 500
MAX_PROFILES = 512
assets = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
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


def settings(op, data):
    with closing(db()) as c, c:
        days, learning = c.execute("select * from prefs").fetchone()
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
            # Store only finalized label pixels, never accept active PDFs for re-serving.
            label = {k: data[k] for k in ("w", "h", "stream", "png")}
            label["keep"] = bool(data.get("keep"))
            if not (
                all(
                    type(label[k]) == int and 0 < label[k] <= 6000000
                    for k in ("w", "h")
                )
                and label["w"] * label["h"] <= 6000000
                and all(
                    re.fullmatch("[A-Za-z0-9+/=]+", label[k]) for k in ("png", "stream")
                )
            ):
                raise ValueError()
            payload = json.dumps(label).encode()
            entries = list(STATE.glob("*.label"))
            if (
                len(entries) >= MAX_HISTORY_ENTRIES
                or len(payload) + sum(f.stat().st_size for f in entries)
                > MAX_HISTORY_BYTES
            ):
                return {"error": "History full. Clear older entries."}
            target = STATE / (secrets.token_hex(12) + ".label")
            try:
                with target.open("xb") as f:
                    f.write(payload)
            except OSError:
                target.unlink(missing_ok=True)
                raise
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


def process(body, opts):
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
                if c.execute("select learning from prefs").fetchone()[0]
                else {}
            )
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
    def reply(body, status="200 OK", mime="application/json"):
        start(
            status,
            [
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
        if (
            ipaddress.ip_address(e["REMOTE_ADDR"]) not in NETWORK
            or e.get("HTTP_HOST") != ORIGIN.split("//")[1]
        ):
            return reply(b"{}", "403 Forbidden")
        if e["REQUEST_METHOD"] == "GET" and path in assets:
            file, mime = assets[path]
            return reply((ROOT / "web" / file).read_bytes(), mime=mime)
        if (
            e["REQUEST_METHOD"] != "POST"
            or e.get("HTTP_ORIGIN") != ORIGIN
            or e.get("HTTP_X_LABELFORGE") != "1"
        ):
            return reply(b"{}", "403 Forbidden")
        if path not in METADATA_ROUTES and path not in ("/parse", "/archive"):
            return reply(b'{"error":"Unknown endpoint."}', "404 Not Found")
        size = int(e["CONTENT_LENGTH"])
        if size < 0 or (path in METADATA_ROUTES and size > 4096):
            return reply(b'{"error":"Invalid request size."}', "413 Payload Too Large")
        if size > 20 << 20:
            return reply(b'{"error":"File exceeds 20 MiB."}', "413 Payload Too Large")
        body = e["wsgi.input"].read(size)
        if path == "/parse":
            value = process(body, json.loads(e["HTTP_X_OPTIONS"]))
        else:
            with lock:
                data = json.loads(body)
                if not isinstance(data, dict):
                    raise ValueError()
                value = settings(path[1:], data)
        return reply(json.dumps(value).encode())
    except Exception:
        return reply(b'{"error":"Unable to process request."}', "400 Bad Request")


if __name__ == "__main__":
    initialize()
    threading.Thread(target=maintenance, daemon=True).start()
    serve(
        app,
        host=HOST,
        port=PORT,
        threads=3,
        connection_limit=16,
        max_request_body_size=(20 << 20) + 1,
        inbuf_overflow=22 << 20,
        outbuf_overflow=64 << 20,
        channel_timeout=75,
    )
