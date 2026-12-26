#!/usr/bin/python3 -I
"""Installed guest updater. Never invokes the Proxmox host code."""

import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

BASE = Path("/opt/labelforge")
REPO = "crafty184/LabelForge"
MANIFEST = f"https://raw.githubusercontent.com/{REPO}/main/install/release.json"
REQUIRED = set(
    "VERSION server.py worker.py access.py install/accessctl.py web/login.html web/login.js web/app.js web/index.html web/style.css requirements.txt install/labelforge.service install/debian.sh install/update.py install/check.py install/labelforge-install.sh".split()
)


def download(url):
    return subprocess.check_output(
        [
            "curl",
            "-qfsSL",
            "--proto",
            "=https",
            "--retry",
            "2",
            "--max-time",
            "120",
            "--max-filesize",
            "16777216",
            url,
        ]
    )


def version(s):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", s):
        raise ValueError("Invalid version")
    return tuple(map(int, s.split(".")))


def unpack(manifest, folder, archive, required=REQUIRED):
    files = manifest["files"]
    found = set()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for entry in tar:
            name = entry.name.partition("/")[2]
            if name not in required:
                continue
            if name in found or not entry.isfile() or entry.size > 4 << 20:
                raise ValueError("Invalid archive member")
            data = tar.extractfile(entry).read()
            if hashlib.sha256(data).hexdigest() != files[name]:
                raise ValueError(f"Checksum mismatch: {name}")
            dest = folder / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
            found.add(name)
    if (
        found != required
        or (folder / "VERSION").read_text().strip() != manifest["version"]
    ):
        raise ValueError("Incomplete or inconsistent release")


def main():
    if os.geteuid() or not (BASE / "current").is_symlink():
        sys.exit("Run as root inside LabelForge.")
    if sys.argv[1:] == ["--rollback"]:
        subprocess.run(
            ["bash", str(BASE / "current/install/debian.sh"), "--rollback"], check=True
        )
        return
    if sys.argv[1:] not in ([], ["--check"]):
        sys.exit("Options: --check or --rollback")
    manifest = json.loads(download(MANIFEST))
    ref = manifest["ref"]
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", ref):
        sys.exit("Invalid revision")
    current = (BASE / "current/VERSION").read_text().strip()
    latest = manifest["version"]
    print(f"Installed {current} · latest {latest} · {ref[:12]}")
    if version(latest) <= version(current) or "--check" in sys.argv:
        return
    if input("Update this LabelForge installation? [y/N] ").lower() != "y":
        return
    with tempfile.TemporaryDirectory(dir=BASE) as folder:
        unpack(
            manifest,
            Path(folder),
            download(f"https://api.github.com/repos/{REPO}/tarball/{ref}"),
        )
        subprocess.run(
            ["bash", "install/labelforge-install.sh"], cwd=folder, check=True
        )


if __name__ == "__main__":
    main()
