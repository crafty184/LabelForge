"""Proxmox host controller. Only the CT successfully created here can receive files."""

import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import wizard as ui

ROOT = Path(__file__).resolve().parent.parent
FILES = "server.py worker.py access.py install/accessctl.py web/login.html web/login.js requirements.txt VERSION web/index.html web/app.js web/style.css install/debian.sh install/labelforge-install.sh install/labelforge.service install/check.py install/update.py".split()
LOG = Path("/var/log/labelforge-install.log")


def output(*cmd):
    return subprocess.check_output(
        cmd, text=True, stderr=subprocess.STDOUT, timeout=30
    ).strip()


def pools(kind):
    result = {}
    for row in output("pvesm", "status", "--content", kind).splitlines():
        fields = row.split()
        if (
            len(fields) >= 6
            and fields[2] == "active"
            and re.fullmatch(r"[a-zA-Z0-9_.-]+", fields[0])
        ):
            result[fields[0]] = (
                f"{fields[0]}   {fields[1]}   {int(fields[5]) / 1048576:.1f} GiB available"
            )
    if not result:
        raise RuntimeError(
            f"No active storage accepts {kind}. Check Datacenter → Storage."
        )
    return result


def bridges():
    entries = json.loads(output("ip", "-j", "-d", "link", "show"))
    result = {
        i["ifname"]: i["ifname"]
        for i in entries
        if i.get("linkinfo", {}).get("info_kind") == "bridge"
        and re.fullmatch(r"[a-zA-Z0-9_.-]+", i["ifname"])
    }
    if not result:
        raise RuntimeError("No Linux bridge detected. Check node networking.")
    return result


def free(ct):
    return (
        subprocess.run(
            ["pvesh", "get", "/cluster/nextid", "--vmid", ct],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    )


def create_args(p, template):
    net = f"name=eth0,bridge={p['bridge']},ip={p['address'] if p['method'] == 'static' else 'dhcp'},type=veth"
    if p["method"] == "static":
        net += ",gw=" + p["gateway"]
    if p["vlan"]:
        net += ",tag=" + p["vlan"]
    return [
        "pct",
        "create",
        p["id"],
        p["cache"] + ":vztmpl/" + template,
        "--hostname",
        p["hostname"],
        "--unprivileged",
        "1",
        "--cores",
        p["cores"],
        "--memory",
        p["memory"],
        "--swap",
        "0",
        "--rootfs",
        p["pool"] + ":" + p["disk"],
        "--onboot",
        "1",
        "--net0",
        net,
    ] + (["--nameserver", p["dns"]] if p["dns"] else [])


class Build:
    def __init__(self, plan, log):
        self.p = plan
        self.ct = plan["id"]
        self.log = log
        self.created = False
        self.stage = "Preflight"

    def run(self, *cmd):
        with subprocess.Popen(
            cmd,
            # Keep the wizard's 077 mask for its own files. Guest provisioning
            # must allow ordinary users to traverse system directories.
            umask=0o022,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        ) as proc:
            for line in proc.stdout:
                self.log.write(line)
                if self.p["verbose"] == "yes" or line.startswith("[LabelForge]"):
                    print(line.rstrip())
            self.log.flush()
            if proc.wait():
                raise RuntimeError(f"{cmd[0]} failed (exit {proc.returncode})")

    def step(self, title, action, retry=True):
        self.stage = title
        while True:
            print(f"  …  {title}", flush=True)
            self.log.write(f"\n{title}\n")
            try:
                action()
                print(f"  ✓  {title}")
                return
            except (
                OSError,
                ValueError,
                RuntimeError,
                subprocess.SubprocessError,
            ) as error:
                self.log.write(str(error) + "\n")
                if getattr(error, "output", None):
                    self.log.write(error.output)
                self.log.flush()
                hint = str(error)
                self.log.seek(0)
                lines = self.log.read().rsplit("\n" + title + "\n", 1)[-1].lower()
                if any(
                    x in lines for x in ("resolving", "name resolution", "resolve host")
                ):
                    hint = "Check DNS and the guest gateway."
                elif "no space" in lines or "storage full" in lines:
                    hint = (
                        "Insufficient space. Check the selected storage and guest disk."
                    )
                elif "worker" in lines or "barcode" in lines:
                    hint = "PDF worker failed. Inspect the local log for import or sandbox errors."
                if not retry:
                    raise RuntimeError(hint) from error
                selection = ui.menu(
                    "Installation interrupted",
                    f"{title}\n{hint}\nLog: {LOG}",
                    [
                        ("stop", "Stop and preserve current state"),
                        ("retry", "Retry this step"),
                        ("verbose", "Retry with detailed output"),
                    ],
                    back="Stop",
                )
                if selection not in ("retry", "verbose"):
                    raise RuntimeError(hint) from error
                if selection == "verbose":
                    self.p["verbose"] = "yes"

    def template(self):
        self.run("pveam", "update")
        available = re.findall(
            r"\bdebian-13-standard_[\d.-]+_amd64\.tar\.(?:zst|xz|gz)\b",
            output("pveam", "available", "--section", "system"),
        )
        if not available:
            raise RuntimeError(
                "No Debian 13 amd64 template. Check pveam and connectivity."
            )
        self.name = max(available, key=lambda n: list(map(int, re.findall(r"\d+", n))))
        cache = self.p["cache"]
        if cache + ":vztmpl/" + self.name not in output("pveam", "list", cache).split():
            self.run("pveam", "download", cache, self.name)

    def create(self):
        if not free(self.ct):
            raise RuntimeError("Container ID already taken. No changes made.")
        self.run(*create_args(self.p, self.name))
        self.created = True

    def network(self):
        for _ in range(45):
            try:
                line = output(
                    "pct",
                    "exec",
                    self.ct,
                    "--",
                    "ip",
                    "-o",
                    "-4",
                    "addr",
                    "show",
                    "dev",
                    "eth0",
                    "scope",
                    "global",
                )
            except subprocess.CalledProcessError:
                line = ""
            match = re.search(r"\binet ([\d.]+/\d+)", line)
            if match:
                cidr = match[1]
                if self.p["method"] == "static" and cidr != self.p["address"]:
                    raise RuntimeError("Guest address differs from requested address.")
                self.host, self.lan = ui.effective(cidr, self.p["network"])
                return
            time.sleep(2)
        raise RuntimeError("No IPv4 address. Check DHCP, bridge and VLAN.")

    def connectivity(self):
        """Allow DHCP time to supply a route and usable DNS before starting apt."""
        prefix = ("pct", "exec", self.ct, "--")
        apt = (*prefix, "runuser", "-u", "_apt", "--")
        try:
            output(*apt, "test", "-r", "/etc/resolv.conf")
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                f"CT {self.ct}: _apt could not verify access to /etc/resolv.conf.\n"
                f"Check: pct exec {self.ct} -- ls -ld /etc /etc/resolv.conf"
            ) from exc
        for attempt in range(3):
            if attempt:
                time.sleep(3)
            hint = f"CT {self.ct} has no IPv4 default route. Check DHCP or gateway."
            try:
                if not output(*prefix, "ip", "-4", "route", "show", "default"):
                    continue
                for host in ("deb.debian.org", "security.debian.org"):
                    hint = (
                        f"CT {self.ct}: _apt DNS lookup failed for {host}.\n"
                        f"Check: pct exec {self.ct} -- cat /etc/resolv.conf\n"
                        "Correct guest DNS, then retry this step."
                    )
                    if not output(*apt, "timeout", "6", "getent", "ahostsv4", host):
                        break
                else:
                    return
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                self.log.write(str(exc) + "\n")
        raise RuntimeError(hint)

    def install(self):
        self.run(
            "pct",
            "exec",
            self.ct,
            "--",
            "sh",
            "-ec",
            '. /etc/os-release; test "$ID" = debian && test "$VERSION_ID" = 13',
        )
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "release.tar")
            with tarfile.open(path, "w") as archive:
                for name in FILES:
                    archive.add(ROOT / name, arcname=name, recursive=False)
            self.run("pct", "push", self.ct, path, "/root/labelforge.tar")
        self.run("pct", "exec", self.ct, "--", "mkdir", "-p", "/root/labelforge")
        self.run(
            "pct",
            "exec",
            self.ct,
            "--",
            "tar",
            "xf",
            "/root/labelforge.tar",
            "-C",
            "/root/labelforge",
        )
        self.run(
            "pct",
            "exec",
            self.ct,
            "--",
            "env",
            "LF_HOST=" + self.host,
            "LF_NETWORK=" + self.lan,
            "LF_CLIENTS="
            + (
                self.p["clients"] if self.p["access"] == "devices" else self.p["access"]
            ),
            "bash",
            "/root/labelforge/install/labelforge-install.sh",
        )

    def provision(self):
        self.step("Prepare Debian 13 template", self.template)
        self.step(f"Create unprivileged CT {self.ct}", self.create, False)
        self.step("Start container", lambda: self.run("pct", "start", self.ct), False)
        self.step("Wait for guest network", self.network)
        self.step("Check guest route and Debian DNS", self.connectivity)
        scope = self.lan if self.p["access"] == "network" else ui.scope(self.p)
        print(f"  •  Allowed clients: {scope} · HTTP · no login")
        self.step("Install LabelForge and verify PDF processing", self.install)
        notes = f"LabelForge · CT {self.ct}\nhttp://{self.host}:8174\nInitial access: {scope}\nGuest console: labelforge-access configure\nUpdate inside CT: labelforge-update"
        if self.p["method"] == "dhcp":
            notes += "\nReserve this address in DHCP."
        self.step(
            "Write Proxmox notes",
            lambda: self.run("pct", "set", self.ct, "--description", notes),
        )
        print("\n" + notes)
        ui.message("Installation complete\n\n" + notes)


def main():
    if (
        os.geteuid()
        or not Path("/etc/pve/storage.cfg").is_file()
        or platform.machine() != "x86_64"
    ):
        raise RuntimeError("Run as root on an amd64 Proxmox VE node.")
    if not sys.stdin.isatty():
        raise RuntimeError("An interactive terminal is required.")
    if not shutil.which("whiptail"):
        if (
            input(
                "Install the missing whiptail dialog package on this host? [y/N] "
            ).lower()
            != "y"
        ):
            return
        subprocess.run(["apt-get", "install", "-y", "whiptail"], check=True)
    for name in ("pct", "pvesh", "pvesm", "pveam", "ip", "whiptail"):
        if not shutil.which(name):
            raise RuntimeError(f"Missing {name}. Install it on the host first.")
    os.umask(0o077)
    print("\n  LabelForge  /  Debian 13  /  Proxmox VE\n")
    options = dict(
        pool=pools("rootdir"),
        cache=pools("vztmpl"),
        bridge=bridges(),
        method={"dhcp": "DHCP", "static": "Static IPv4"},
        verbose={"no": "No", "yes": "Yes"},
    )
    plan = ui.configure(output("pvesh", "get", "/cluster/nextid"), options, free)
    if plan is None:
        return
    with LOG.open("a+", encoding="utf8") as log:
        build = Build(plan, log)
        try:
            build.provision()
        except (Exception, KeyboardInterrupt):
            if build.created:
                print(f"CT {build.ct} retained. Inspect it before retrying.")
            print(f"Stopped during {build.stage}. See {LOG}.")
            raise


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
        sys.exit(f"LabelForge: {e}")
