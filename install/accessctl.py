#!/usr/bin/python3 -I
"""Root console for the single-user LabelForge service."""

import getpass
import grp
import ipaddress
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from access import Policy, credential

ENV = Path("/etc/labelforge.conf")
FILE = Path("/etc/labelforge-access.json")


def save(path, text, group=0, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as f:
        try:
            f.write(text)
            f.flush()
            os.fchown(f.fileno(), 0, group)
            os.fchmod(f.fileno(), mode)
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def network_plan():
    local = ("127.0.0.1", "127.0.0.0/8", "locked")
    if not sys.stdin.isatty():
        return local
    options = []
    if shutil.which("ip"):
        interfaces = json.loads(
            subprocess.check_output(
                ["ip", "-j", "-4", "addr", "show", "up", "scope", "global"]
            )
        )
        for interface in interfaces:
            for addr in interface["addr_info"]:
                net = ipaddress.IPv4Interface(f"{addr['local']}/{addr['prefixlen']}")
                if any(
                    net.network.subnet_of(ipaddress.ip_network(prefix))
                    for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
                ):
                    options.append((str(net.ip), str(net.network), "network"))
    print("0. This computer only (default)", file=sys.stderr)
    for i, (host, network, _) in enumerate(options, 1):
        print(f"{i}. Allow {network} at {host}", file=sys.stderr)
    print(
        "LAN access allows everyone on that subnet to read history and use unencrypted HTTP without a password.\nChoose [0]: ",
        end="",
        file=sys.stderr,
        flush=True,
    )
    value = input().strip() or "0"
    if not value.isdecimal() or int(value) > len(options):
        raise ValueError("Invalid selection")
    return [local, *options][int(value)]


def initial(env, value):
    clients = {"locked": ["127.0.0.1"], "network": [env["LF_NETWORK"]]}.get(
        value, value.split(",")
    )
    return {
        "transport": "http",
        "mode": "network" if value == "network" else "devices",
        "hosts": [env["LF_HOST"] + ":" + env["LF_PORT"]],
        "clients": clients,
    }


def new_password():
    if not sys.stdin.isatty():
        raise ValueError("Use an interactive console.")
    user = input("Username: ").strip()
    pw = getpass.getpass("Password (15–256 characters): ")
    if pw != getpass.getpass("Repeat password: "):
        raise ValueError("Passwords differ")
    return credential(user, pw)


def configure(env):
    transport = input("Transport (http/caddy/proxy): ").strip()
    if transport == "http":
        return initial(
            env,
            input(
                "Device IPv4 addresses separated by commas, locked, or network for the full subnet: "
            ).strip(),
        )
    if transport not in ("caddy", "proxy"):
        raise ValueError("Unknown transport")
    hosts = input("HTTPS hostname (lowercase, no scheme): ").strip()
    proxies = (
        ["127.0.0.1"]
        if transport == "caddy"
        else input("Trusted proxy IPv4 addresses, comma separated: ").split(",")
    )
    mode = input(
        "Access (password/mixed/devices/network"
        + ("/external" if transport == "proxy" else "")
        + "): "
    ).strip()
    cfg = {
        "transport": transport,
        "hosts": [hosts],
        "proxies": proxies,
        "mode": mode,
        "clients": input(
            "Allowed client IPv4 addresses or CIDRs, comma separated: "
        ).split(","),
    }
    if mode == "mixed":
        cfg["bypass"] = input(
            "Password-exempt device IPv4 addresses, comma separated: "
        ).split(",")
    if mode in ("password", "mixed"):
        cfg["remember_days"] = int(
            input("Remember login days, 0 disables [14]: ") or "14"
        )
        cfg["credential"] = new_password()
    return cfg


def caddyfile(cfg, env, issuer):
    p = Policy(cfg)
    if p.transport != "caddy" or len(p.hosts) != 1 or ":" in cfg["hosts"][0]:
        raise ValueError("Select local Caddy with one hostname on port 443")
    tls = {
        "internal": "tls internal",
        "porkbun": """tls {
        dns porkbun {
            api_key {env.PORKBUN_API_KEY}
            api_secret_key {env.PORKBUN_API_SECRET_KEY}
        }
    }""",
    }[issuer]
    return """{
    admin off
    auto_https disable_redirects
}
https://%s {
    bind %s
    %s
    reverse_proxy 127.0.0.1:%d {
        header_up X-LF-HTTPS yes
        header_up X-LF-Client {remote_host}
        header_up -X-LF-User
        header_up -X-LF-Probe
        header_up -X-LF-Nonce
    }
}""" % (cfg["hosts"][0], env["LF_HOST"], tls, int(env["LF_PORT"]))


def main(args):
    if os.geteuid():
        sys.exit("Run as root inside the guest.")
    if args == ["plan"]:
        print(*network_plan())
        return
    env = dict(
        line.split("=", 1)
        for line in ENV.read_text().splitlines()
        if line and not line.startswith("#")
    )
    if env.get("LF_ACCESS", str(FILE)) != str(FILE):
        sys.exit("Custom policy path. Manage manually.")
    if args == ["revoke"]:
        subprocess.run(["systemctl", "restart", "labelforge"], check=True)
        return
    if len(args) == 2 and args[0] == "init":
        if FILE.exists():
            raise ValueError("Policy already exists")
        cfg = initial(env, args[1])
    elif args == ["local-access"]:
        if env.get("LF_ORIGIN") or (
            FILE.exists() and json.loads(FILE.read_text())["transport"] != "http"
        ):
            sys.exit("Use labelforge-access configure for proxy or custom origins.")
        host, network, mode = network_plan()
        env.update(LF_HOST=host, LF_NETWORK=network, LF_ACCESS=str(FILE))
        cfg = initial(env, mode)
    elif args == ["configure"]:
        cfg = configure(env)
    elif args == ["status"] and "LF_ACCESS" not in env:
        print("Legacy access. Run labelforge-access configure to enroll.")
        return
    elif args in (
        ["status"],
        ["password"],
        ["caddyfile", "internal"],
        ["caddyfile", "porkbun"],
    ):
        cfg = json.loads(FILE.read_text())
        if args[0] == "caddyfile":
            print(caddyfile(cfg, env, args[1]))
            return
        if args == ["status"]:
            print(
                json.dumps(
                    {k: v for k, v in cfg.items() if k != "credential"}, indent=2
                )
            )
            return
        if not Policy(cfg).password:
            raise ValueError("Enable password access first")
        cfg["credential"] = new_password()
    else:
        sys.exit(
            "Choose configure, status, password, revoke or caddyfile internal|porkbun"
        )
    p = Policy(cfg)
    if p.transport == "caddy":
        caddyfile(cfg, env, "internal")
    if args in (["configure"], ["local-access"]):
        print(json.dumps({k: v for k, v in cfg.items() if k != "credential"}, indent=2))
        if input("Apply and restart? [y/N] ").lower() != "y":
            return
    save(
        FILE, json.dumps(cfg, indent=2) + "\n", grp.getgrnam("labelforge").gr_gid, 0o640
    )
    if args == ["local-access"]:
        save(ENV, "".join(f"{k}={v}\n" for k, v in env.items()))
        print(f"http://{env['LF_HOST']}:{env['LF_PORT']}")
    if "LF_ACCESS" not in env:
        save(ENV, ENV.read_text().rstrip() + "\nLF_ACCESS=" + str(FILE) + "\n")
    if args[0] != "init":
        subprocess.run(["systemctl", "restart", "labelforge"], check=True)
        if p.transport == "caddy":
            print(
                "Backend on loopback. Install the Caddy configuration before browsing. See docs/access.md."
            )


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
