"""Build a reproducible, allowlisted Chrome Web Store ZIP from source."""

import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "extension"
OUT = ROOT / "private-output" / "companion"
FILES = [
    "16.png",
    "32.png",
    "48.png",
    "128.png",
    "amazon.js",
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


def build():
    manifest = json.loads((SRC / "manifest.json").read_text())
    version = manifest["version"]
    if manifest["manifest_version"] != 3 or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Check the companion manifest and version")
    if manifest.get("host_permissions"):
        raise ValueError("No permanent website permissions at install time")
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"LabelForge-Companion-{version}.zip"
    for name in FILES:
        if name.endswith(".js"):
            subprocess.run(["node", "--check", SRC / name], check=True)
    with zipfile.ZipFile(target, "w") as archive:
        for name in sorted(FILES + ["LICENSE"]):
            source = (ROOT if name == "LICENSE" else SRC) / name
            if source.is_symlink():
                raise ValueError(name)
            archive.writestr(
                zipfile.ZipInfo(name), source.read_bytes(), zipfile.ZIP_DEFLATED
            )
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert json.loads(archive.read("manifest.json")) == manifest
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target)


if __name__ == "__main__":
    build()
