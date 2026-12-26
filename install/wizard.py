"""LabelForge adaptation of Community Scripts ui/menu.func and ui/advanced.func.
Copyright (c) 2021-2026 community-scripts ORG. MIT, see upstream/LICENSE.
Reviewed Core 079776e8192b01544181d2673f008746c26c68bb.
"""

import ipaddress as ip
import json
from pathlib import Path
import re
import subprocess

STATE = Path("/etc/labelforge-installer")
PRIVATE = [ip.IPv4Network(c) for c in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
DEFAULTS = dict(
    hostname="labelforge",
    disk="4",
    cores="1",
    memory="1024",
    bridge="vmbr0",
    method="dhcp",
    address="",
    gateway="",
    dns="",
    vlan="",
    network="",
    access="devices",
    clients="",
    verbose="no",
)
SAVE = set(DEFAULTS) - {"access", "clients", "address", "gateway", "method"} | {
    "pool",
    "cache",
}


def dialog(*args):
    # whiptail writes its selection on stderr and draws on stdout.
    r = subprocess.run(
        [
            "whiptail",
            "--backtitle",
            "LabelForge  |  Proxmox VE  |  Debian 13",
            *map(str, args),
        ],
        stderr=subprocess.PIPE,
        text=True,
    )
    if r.returncode not in (0, 1, 255):
        raise RuntimeError("Cannot open terminal dialog. Use an interactive console.")
    return r.stderr if r.returncode == 0 else None


def menu(title, prompt, choices, current="", back="Back"):
    items = [s for pair in choices for s in pair]
    return dialog(
        "--title",
        title,
        "--ok-button",
        "Select",
        "--cancel-button",
        back,
        "--default-item",
        current or items[0],
        "--notags",
        "--menu",
        prompt,
        17,
        74,
        7,
        *items,
    )


def message(text):
    dialog("--title", "LabelForge", "--msgbox", text, 13, 74)


def confirm(title, text, yes="Continue", no="Back"):
    return (
        dialog(
            "--title",
            title,
            "--yes-button",
            yes,
            "--no-button",
            no,
            "--yesno",
            text,
            19,
            76,
        )
        is not None
    )


def private_network(value):
    n = ip.IPv4Network(value)
    if not any(n.subnet_of(p) for p in PRIVATE):
        raise ValueError("Use a private IPv4 subnet.")
    return n


def effective(cidr, network):
    a = ip.IPv4Interface(cidr)
    lan = private_network(network or str(a.network))
    if a.ip not in lan or not lan.subnet_of(a.network):
        raise ValueError(
            "Allowed subnet must include the guest and fit inside its network."
        )
    return str(a.ip), str(lan)


def validate(k, p, choices, free):
    v = p[k]
    if k in choices and v not in choices[k]:
        raise ValueError("Select an available option.")
    if k in ("id", "cores", "memory", "disk", "vlan"):
        if k == "vlan" and not v:
            return
        lo, hi = {
            "id": (100, 999999999),
            "cores": (1, 256),
            "memory": (1024, 1048576),
            "disk": (4, 65536),
            "vlan": (1, 4094),
        }[k]
        if not re.fullmatch("[1-9][0-9]{0,8}", v) or not lo <= int(v) <= hi:
            raise ValueError(f"Enter a number from {lo} to {hi}.")
        if k == "id" and not free(v):
            raise ValueError("ID already in use. Choose a free ID.")
    if k == "hostname" and not re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", v):
        raise ValueError("Enter a lowercase hostname with no spaces.")
    if k == "dns" and v:
        ip.IPv4Address(v)
    if k == "clients" and p["access"] == "devices":
        items = v.split(",")
        if len(items) > 32:
            raise ValueError("Enter at most 32 device IPs.")
        for item in items:
            if not any(ip.IPv4Address(item) in n for n in PRIVATE):
                raise ValueError("Use private IPv4 addresses.")
    if k == "network" and v:
        private_network(v)
    if p["method"] == "static":
        if k == "address":
            a = ip.IPv4Interface(v)
            private_network(str(a.network))
            if a.network.prefixlen > 30 or a.ip in (
                a.network.network_address,
                a.network.broadcast_address,
            ):
                raise ValueError("Use a host address with its network prefix.")
        if k == "gateway":
            a = ip.IPv4Interface(p["address"])
            g = ip.IPv4Address(v)
            if g not in a.network or g in (
                a.ip,
                a.network.network_address,
                a.network.broadcast_address,
            ):
                raise ValueError(
                    "Gateway must be a different usable IP in the same subnet."
                )
        if k == "network":
            effective(p["address"], v)


def save(path, p):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({k: p[k] for k in SAVE}, sort_keys=True))
    tmp.chmod(0o600)
    tmp.replace(path)


def load(path, p):
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or any(
        k not in SAVE
        or not isinstance(v, str)
        or len(v) > 64
        or not re.fullmatch(r"[A-Za-z0-9_./-]*", v)
        for k, v in data.items()
    ):
        raise ValueError("Invalid saved settings.")
    p.update(data)


def scope(p):
    if p["access"] == "locked":
        return "Remote access disabled"
    if p["access"] == "network":
        return p["network"] or "Entire guest subnet"
    return p["clients"] or "Select clients at install"


def summary(p):
    net = "DHCP" if p["method"] == "dhcp" else p["address"] + " via " + p["gateway"]
    return (
        f"Debian 13 · unprivileged · CT {p['id']} · {p['hostname']}\n"
        f"{p['cores']} CPU · {p['memory']} MiB RAM · {p['disk']} GiB disk\n"
        f"Root {p['pool']} · Templates {p['cache']}\n"
        f"{p['bridge']} · {net}\nVLAN {p['vlan'] or 'none'} · DNS {p['dns'] or 'inherited'}\n"
        f"Verbose {p['verbose']} · Start on boot\n\n"
        f"HTTP port 8174 · No login · {scope(p)}\n"
        "Allowed clients can read saved labels and change settings."
    )


FIELDS = dict(
    id="Container ID",
    hostname="Hostname",
    disk="Disk size (GiB)",
    cores="CPU cores",
    memory="RAM (MiB)",
    bridge="Network bridge",
    method="IPv4 configuration",
    address="Static IPv4 with prefix",
    gateway="Gateway IPv4",
    dns="DNS IPv4 (blank inherits host)",
    vlan="VLAN tag (blank for none)",
    network="Trusted subnet (blank for guest subnet)",
    verbose="Verbose output",
    cache="Template storage",
    pool="Container storage",
    access="Initial access · configure HTTPS in the guest console",
    clients="Trusted device IPv4 addresses (comma separated)",
)


def configure(next_id, choices, free):
    choices = dict(
        choices,
        access={
            "devices": "HTTP · selected IPs only",
            "locked": "Disable remote access until configured",
            "network": "HTTP · entire trusted subnet",
        },
    )
    user = STATE / "user.json"
    app = STATE / "labelforge.json"
    while True:
        items = [
            ("default", "Default Install"),
            ("advanced", "Advanced Install"),
            ("user", "User Defaults"),
        ]
        if app.is_file():
            items.append(("app", "App Defaults for LabelForge"))
        items.append(("settings", "Settings"))
        mode = menu(
            "LabelForge Options",
            "Choose an option. Use arrows, Tab and Enter.",
            items,
            back="Exit Script",
        )
        if not mode:
            return None
        if mode == "settings":
            action = menu(
                "Settings",
                "LabelForge settings only. Diagnostics are disabled.",
                [
                    ("edit", "Edit User Defaults"),
                    ("clear", "Forget App Defaults"),
                    ("reset", "Forget User Defaults"),
                ],
            )
            if action == "edit":
                mode = "edit"
            else:
                if action and confirm(
                    "Forget settings",
                    "Delete these saved installer preferences?",
                    "Delete",
                    "Keep",
                ):
                    (app if action == "clear" else user).unlink(missing_ok=True)
                continue
        p = dict(DEFAULTS, id=next_id)
        if p["bridge"] not in choices["bridge"]:
            p["bridge"] = next(iter(choices["bridge"]))
        if mode in ("user", "edit", "app"):
            path = app if mode == "app" else user
            if path.exists():
                try:
                    load(path, p)
                except ValueError as err:
                    message(str(err))
                    continue
            elif mode == "user":
                mode = "new"
        advanced = mode in ("advanced", "edit", "new")
        for key in ("pool", "cache"):
            if p.get(key) not in choices[key]:
                p[key] = next(iter(choices[key])) if len(choices[key]) == 1 else ""
        ask_storage = {key for key in ("cache", "pool") if not p[key]}
        step = 0
        while True:
            keys = [
                k
                for k in FIELDS
                if (advanced or k in ask_storage or k in ("access", "clients"))
                and (k != "clients" or p["access"] == "devices")
                and (k not in ("cache", "pool") or len(choices[k]) > 1)
                and (k not in ("address", "gateway") or p["method"] == "static")
                and (mode != "edit" or k in SAVE)
            ]
            if step >= len(keys):
                try:
                    for key in FIELDS:
                        if key in ("clients", "access") and mode == "edit":
                            continue
                        validate(key, p, choices, free)
                except ValueError as err:
                    message(str(err))
                    if key not in keys:
                        break
                    step = keys.index(key)
                    continue
                if mode == "edit":
                    if confirm("User Defaults", summary(p), "Save", "Back"):
                        save(user, p)
                        break
                elif confirm("Confirm Settings", summary(p), "Create LXC", "Back"):
                    if advanced and confirm(
                        "Save defaults",
                        "Save choices for future installs? IDs, static IPs and gateways are excluded.",
                        "Save",
                        "Skip",
                    ):
                        save(user if mode == "new" else app, p)
                    return p
                if not keys:
                    break
                step = len(keys) - 1
                continue
            k = keys[step]
            title = f"Step {step + 1}/{len(keys)} · {FIELDS[k]}"
            if k in choices:
                value = menu(title, FIELDS[k], list(choices[k].items()), p[k])
            else:
                value = dialog(
                    "--title",
                    title,
                    "--ok-button",
                    "Next",
                    "--cancel-button",
                    "Back",
                    "--inputbox",
                    FIELDS[k],
                    10,
                    72,
                    p[k],
                )
            if value is None:
                if not step:
                    break
                step -= 1
                continue
            p[k] = value.strip()
            try:
                validate(k, p, choices, free)
            except ValueError as err:
                message(str(err))
                continue
            step += 1
