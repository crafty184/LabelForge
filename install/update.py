#!/usr/bin/python3 -I
"""Installed guest updater. Never invokes the Proxmox host code."""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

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
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            found.add(name)
    if (
        found != required
        or (folder / "VERSION").read_text().strip() != manifest["version"]
    ):
        raise ValueError("Incomplete or inconsistent release")


def manage(command):
    if command in ("start", "stop", "restart"):
        subprocess.run(["systemctl", command, "labelforge"], check=True)
    elif command == "logs":
        subprocess.run(
            ["journalctl", "-u", "labelforge", "-n", "60", "--no-pager"], check=True
        )
    elif command == "configure":
        subprocess.run(
            [str(BASE / "current/install/accessctl.py"), "local-access"], check=True
        )
    elif command == "status":
        env = dict(
            line.split("=", 1)
            for line in Path("/etc/labelforge.conf").read_text().splitlines()
            if "=" in line and not line.startswith("#")
        )
        url = env.get("LF_ORIGIN", f"http://{env['LF_HOST']}:{env['LF_PORT']}")
        if env.get("LF_ACCESS"):
            policy = json.loads(Path(env["LF_ACCESS"]).read_text())
            if policy["transport"] != "http":
                url = "https://" + policy["hosts"][0]
            elif policy["clients"] == ["127.0.0.1"]:
                url = "http://127.0.0.1:" + env["LF_PORT"]
        print(
            "LabelForge",
            (BASE / "current/VERSION").read_text().strip(),
            url,
            flush=True,
        )
        sys.exit(
            subprocess.run(
                ["systemctl", "is-active", "labelforge"], check=False
            ).returncode
        )
    elif command == "uninstall":
        if (
            input(
                "Remove service and software, keeping data and configuration? Type REMOVE: "
            )
            != "REMOVE"
        ):
            return
        subprocess.run(["systemctl", "disable", "--now", "labelforge"], check=True)
        Path("/etc/systemd/system/labelforge.service").unlink(missing_ok=True)
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        for name in ("labelforge", "labelforge-update", "update", "labelforge-access"):
            link = Path("/usr/local/bin") / name
            if link.is_symlink() and link.readlink() in (
                BASE / "current/install/update.py",
                BASE / "current/install/accessctl.py",
            ):
                link.unlink()
        for link in (BASE / "current", BASE / "previous"):
            if link.is_symlink():
                link.unlink()
        for release in BASE.glob("release.*"):
            if not release.is_symlink() and (release / "install/update.py").is_file():
                shutil.rmtree(release)
        (BASE / "health.py").unlink(missing_ok=True)
        print(
            "Removed LabelForge. Retained service user, configuration, backups and /var/lib/labelforge."
        )
    else:
        sys.exit(
            "Usage: labelforge status|start|stop|restart|logs|configure|update|uninstall"
        )


def main():
    if os.geteuid() or not (BASE / "current").is_symlink():
        sys.exit("Run as root inside LabelForge.")
    if sys.argv[1:2] == ["update"]:
        del sys.argv[1]
    elif len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        return manage(sys.argv[1])
    elif len(sys.argv) == 1 and Path(sys.argv[0]).name == "labelforge":
        return manage("help")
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
