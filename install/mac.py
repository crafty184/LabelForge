"""Per-user macOS installer and command line. Never needs an admin account."""

import fcntl
import ipaddress
import json
import os
import plistlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE / "install"))
import update

HOME = Path.home()
BASE = HOME / "Library/Application Support/LabelForge"
STATE = BASE / "state"
CURRENT = BASE / "current"
PREVIOUS = BASE / "previous"
CONFIG = BASE / "network.json"
LABEL = "com.github.crafty184.labelforge"
DOMAIN = f"gui/{os.getuid()}"
JOB = DOMAIN + "/" + LABEL
PLIST = HOME / "Library/LaunchAgents" / (LABEL + ".plist")
LOG = BASE / "service.log"
BIN = HOME / ".local/bin/labelforge"
LAUNCH = "/bin/launchctl"
FILES = update.REQUIRED | {"install/mac.py"}
LOCAL = {"LF_HOST": "127.0.0.1", "LF_NETWORK": "127.0.0.0/8", "LF_PORT": "8174"}
WRAPPER = """#!/bin/bash
set -eu
base="$HOME/Library/Application Support/LabelForge/current"
exec "$base/venv/bin/python" -I "$base/install/mac.py" "$@"
"""


def config():
    return json.loads(CONFIG.read_text()) if CONFIG.exists() else LOCAL.copy()


def url(settings):
    return f"http://{settings['LF_HOST']}:{settings['LF_PORT']}"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def activate(link, dest):
    tmp = link.with_suffix(".next")
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(dest)
    os.replace(tmp, link)


def loaded():
    return (
        subprocess.run(
            [LAUNCH, "print", JOB], capture_output=True, check=False
        ).returncode
        == 0
    )


def stop():
    if loaded():
        subprocess.run([LAUNCH, "bootout", JOB], check=True)
        for _ in range(50):
            if not loaded():
                return
            time.sleep(0.1)
        raise RuntimeError("Service did not stop")


def start():
    settings = config()
    if not loaded():
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((settings["LF_HOST"], int(settings["LF_PORT"])))
        agent = {
            "Label": LABEL,
            "ProgramArguments": [
                str(CURRENT / "venv/bin/python"),
                "-B",
                str(CURRENT / "server.py"),
            ],
            "WorkingDirectory": str(CURRENT),
            "EnvironmentVariables": dict(
                settings, LF_STATE=str(STATE), PATH="/usr/bin:/bin:/usr/sbin:/sbin"
            ),
            "RunAtLoad": True,
            "KeepAlive": {"SuccessfulExit": False},
            "StandardOutPath": str(LOG),
            "StandardErrorPath": str(LOG),
            "Umask": 0o077,
        }
        save(PLIST, plistlib.dumps(agent))
        subprocess.run([LAUNCH, "bootstrap", DOMAIN, str(PLIST)], check=True)
    subprocess.run(
        [
            str(CURRENT / "venv/bin/python"),
            "-I",
            str(CURRENT / "install/check.py"),
            settings["LF_HOST"],
            settings["LF_PORT"],
            url(settings),
        ],
        check=True,
        timeout=100,
    )
    print("LabelForge", (CURRENT / "VERSION").read_text().strip(), url(settings))


def switch(release):
    old = CURRENT.resolve() if CURRENT.is_symlink() else None
    stop()
    try:
        activate(CURRENT, release)
        start()
    except (Exception, KeyboardInterrupt):
        stop()
        if old:
            activate(CURRENT, old)
            start()
        else:
            PLIST.unlink(missing_ok=True)
            CURRENT.unlink(missing_ok=True)
        raise
    if old and old != release:
        activate(PREVIOUS, old)


def install():
    if BIN.is_symlink() or (BIN.exists() and BIN.read_text() != WRAPPER):
        sys.exit(f"Another command exists at {BIN}. Left unchanged.")
    if not CURRENT.is_symlink() and (PLIST.exists() or loaded()):
        sys.exit("An existing LaunchAgent needs attention. No changes made.")
    STATE.mkdir(exist_ok=True)
    release = Path(tempfile.mkdtemp(prefix="release.", dir=BASE))
    try:
        for name in sorted(FILES):
            dest = release / name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(SOURCE / name, dest)
        print("Building the private Python environment…", flush=True)
        subprocess.run(
            [sys.executable, "-I", "-m", "venv", str(release / "venv")], check=True
        )
        python = str(release / "venv/bin/python")
        subprocess.run(
            [
                python,
                "-I",
                "-m",
                "pip",
                "--isolated",
                "install",
                "--disable-pip-version-check",
                "--require-hashes",
                "--no-deps",
                "--only-binary=:all:",
                "-r",
                str(release / "requirements.txt"),
            ],
            check=True,
        )
        subprocess.run(
            [python, "-I", str(release / "worker.py"), "--check"], check=True
        )
        switch(release)
    except (Exception, KeyboardInterrupt):
        if CURRENT.resolve() != release:
            shutil.rmtree(release)
        raise
    save(BIN, WRAPPER.encode())
    BIN.chmod(0o700)
    print("Manage with ~/.local/bin/labelforge status")
    if str(BIN.parent) not in os.environ.get("PATH", "").split(":"):
        print(
            'For the short command add this line to your shell profile: export PATH="$HOME/.local/bin:$PATH"'
        )
    subprocess.run(["/usr/bin/open", url(config())], check=False)


def upgrade(args):
    if args == ["--rollback"]:
        if not PREVIOUS.is_symlink() or not PREVIOUS.is_dir():
            sys.exit("No previous release available")
        switch(PREVIOUS.resolve())
        return
    if args not in ([], ["--check"]):
        sys.exit("Use update, update --check or update --rollback")
    manifest = json.loads(update.download(update.MANIFEST))
    ref = manifest["ref"]
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", ref):
        sys.exit("Invalid release reference")
    current = (CURRENT / "VERSION").read_text().strip()
    latest = manifest["version"]
    print(f"Installed {current} · latest {latest}")
    if update.version(latest) <= update.version(current) or args:
        return
    if input("Install this update? [y/N] ").lower() != "y":
        return
    with tempfile.TemporaryDirectory(dir=BASE) as temp:
        folder = Path(temp)
        update.unpack(
            manifest,
            folder,
            update.download(
                f"https://api.github.com/repos/{update.REPO}/tarball/{ref}"
            ),
            FILES,
        )
        subprocess.run(
            [sys.executable, "-I", str(folder / "install/mac.py"), "install"],
            check=True,
        )


def configure():
    settings = LOCAL.copy()
    if (
        input(
            "Allow your private LAN over unencrypted HTTP without a password? [y/N] "
        ).lower()
        == "y"
    ):
        route = subprocess.check_output(
            ["/sbin/route", "-n", "get", "default"], text=True
        )
        interface = re.search(r"interface: (\w+)", route)
        if not interface:
            sys.exit("No active network")
        info = subprocess.check_output(["/sbin/ifconfig", interface[1]], text=True)
        match = re.search(r"inet ([0-9.]+) netmask (0x[0-9a-fA-F]+)", info)
        if not match:
            sys.exit("No active IPv4 address")
        mask = ipaddress.IPv4Address(int(match[2], 16))
        net = ipaddress.IPv4Interface(f"{match[1]}/{mask}")
        if not any(
            net.network.subnet_of(ipaddress.ip_network(prefix))
            for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        ):
            sys.exit("Only private networks are supported")
        settings.update(LF_HOST=str(net.ip), LF_NETWORK=str(net.network))
    port = int(input("Port [8174]: ") or "8174")
    if not 1024 <= port <= 65535:
        sys.exit("Use port 1024 through 65535")
    settings["LF_PORT"] = str(port)
    print(url(settings), "Allowed clients", settings["LF_NETWORK"])
    if input("Apply and restart? [y/N] ").lower() != "y":
        return
    old = config()
    stop()
    try:
        save(CONFIG, json.dumps(settings).encode())
        start()
    except (Exception, KeyboardInterrupt):
        stop()
        save(CONFIG, json.dumps(old).encode())
        start()
        raise


def uninstall():
    if (
        input("Remove the agent and software, keeping data and settings? Type REMOVE: ")
        != "REMOVE"
    ):
        return
    stop()
    PLIST.unlink(missing_ok=True)
    if not BIN.is_symlink() and BIN.read_text() == WRAPPER:
        BIN.unlink()
    for link in (CURRENT, PREVIOUS):
        if link.is_symlink():
            link.unlink()
    for release in BASE.glob("release.*"):
        if not release.is_symlink() and (release / "install/mac.py").is_file():
            shutil.rmtree(release)
    print("Retained settings, data, logs and any private Python runtime in", BASE)


def main(args):
    if sys.platform != "darwin" or os.geteuid() == 0:
        sys.exit("Run as your signed-in Mac user.")
    os.umask(0o077)
    BASE.mkdir(parents=True, exist_ok=True)
    if args[:1] == ["update"] and args != ["update", "--rollback"]:
        return upgrade(args[1:])
    with (BASE / "installer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args == ["update", "--rollback"]:
            upgrade(args[1:])
        elif args == ["install"]:
            install()
        elif args == ["status"]:
            print(
                "LabelForge", (CURRENT / "VERSION").read_text().strip(), url(config())
            )
            if not loaded():
                sys.exit("Stopped. Run labelforge start.")
            settings = config()
            with socket.create_connection(
                (settings["LF_HOST"], int(settings["LF_PORT"])), timeout=3
            ):
                print("LaunchAgent loaded and port reachable")
        elif args == ["logs"]:
            subprocess.run(["/usr/bin/tail", "-n", "60", str(LOG)], check=True)
        elif args == ["configure"]:
            configure()
        elif args == ["uninstall"]:
            uninstall()
        elif args == ["stop"]:
            stop()
        elif args in (["start"], ["restart"]):
            if args == ["restart"]:
                stop()
            start()
        else:
            sys.exit(
                "Usage: labelforge status|start|stop|restart|configure|logs|update|uninstall"
            )


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError) as exc:
        sys.exit(f"LabelForge: {exc}")
