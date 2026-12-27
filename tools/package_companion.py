"""Build a reproducible, allowlisted Chrome Web Store ZIP from source."""

import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

from companion.vendor import bundle

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "extension"
OUT = ROOT / "private-output" / "companion"
FILES = [
    "16.png",
    "32.png",
    "48.png",
    "128.png",
    "amazon.js",
    "scan.js",
    "local.js",
    "welcome.html",
    "privacy.html",
    "welcome.js",
    "THIRD_PARTY.txt",
    "manifest.json",
    "parse.js",
    "pdf.js",
    "preview.html",
    "preview.js",
    "settings.html",
    "settings.js",
    "style.css",
    "worker.js",
]


def build(store=False):
    if (SRC / "privacy.html").read_bytes() != (
        ROOT / "companion-site/privacy.html"
    ).read_bytes():
        raise ValueError("Regenerate privacy pages using tools/companion/site.py")
    manifest = json.loads((SRC / "manifest.json").read_text())
    version = manifest["version"]
    if manifest["manifest_version"] != 3 or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Check the companion manifest and version")
    if manifest.get("host_permissions"):
        raise ValueError("No permanent website permissions at install time")
    OUT.mkdir(parents=True, exist_ok=True)
    suffix = "-store" if store else ""
    target = OUT / f"LabelForge-Companion-{version}{suffix}.zip"
    if store:
        manifest["optional_host_permissions"] = [
            "https://*/*",
            "http://127.0.0.1/*",
            "http://localhost/*",
        ]
        manifest["content_security_policy"]["extension_pages"] += (
            "; connect-src 'self' https: http://127.0.0.1:* http://localhost:*"
        )

    files = FILES + bundle()
    for name in files:
        if name.endswith(".js"):
            subprocess.run(["node", "--check", SRC / name], check=True)
    with zipfile.ZipFile(target, "w") as archive:
        for name in sorted(files + ["LICENSE"]):
            source = (ROOT if name == "LICENSE" else SRC) / name
            if source.is_symlink():
                raise ValueError(name)
            data = source.read_bytes()
            if name == "manifest.json":
                data = json.dumps(manifest, indent=2, ensure_ascii=False).encode()
            archive.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert json.loads(archive.read("manifest.json")) == manifest
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target)


if __name__ == "__main__":
    build()
    build(store=True)
