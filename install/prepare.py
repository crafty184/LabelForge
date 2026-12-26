"""Stage checked Core modules and assemble the private, local guest installer."""

import base64
import hashlib
import io
import ipaddress
import json
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "install"))
from update import REQUIRED, download


def check_clients(value):
    entries = value.split(",")
    if len(entries) > 64:
        raise ValueError("At most 64 clients")
    for item in entries:
        addr = ipaddress.IPv4Address(item)
        if not any(
            addr in ipaddress.ip_network(net)
            for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        ):
            raise ValueError("Use private IPv4 addresses only.")


def bundle(scope, root=ROOT):
    if scope not in ("network", "locked"):
        check_clients(scope)
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz", format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(REQUIRED):
            tar.add(root / name, arcname=name, recursive=False)
    script = (
        (root / "install/core-guest.sh")
        .read_text()
        .replace("@CLIENTS@", scope)
        .replace("@PAYLOAD@", base64.encodebytes(data.getvalue()).decode().strip())
    )
    if len(script.encode()) > 115000:
        raise ValueError("Guest command exceeds safe lxc-attach size")
    dest = root.parent / "scripts/install/labelforge-install.sh"
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Keep the native entrypoint in the archive, even if the host rebuilds.
    dest.write_text(script)


def unpack_core(engine, lock, archive):
    files = lock["files"]
    found = set()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            name = member.name.partition("/")[2]
            if name not in files:
                continue
            if not member.isfile() or name in found or member.size > 4 << 20:
                raise ValueError(name)
            data = tar.extractfile(member).read()
            if hashlib.sha256(data).hexdigest() != files[name]:
                raise ValueError("Core checksum mismatch: " + name)
            path = engine / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            found.add(name)
    if found != set(files):
        raise ValueError("Incomplete Core download")


def adapt(engine):
    # These compatibility edits affect only the verified temporary copy. Fail
    # on unexpected upstream changes instead of applying a fuzzy substitution.
    def edit(name, before, after, end=None):
        path = engine / name
        source = path.read_text()
        if source.count(before) != 1:
            raise ValueError("Unexpected Core layout: " + name + " " + before)
        i = source.index(before)
        j = i + len(before) if end is None else source.index(end, i)
        path.write_text(source[:i] + after + source[j:])

    backend = "pve/backend.func"
    # LabelForge uses its own Debian guest setup, without Core's getty overrides.
    advanced = "ui/advanced.func"
    edit(
        advanced,
        "Set Root Password (needed for root ssh access)",
        "Set a Debian console password for root",
    )
    edit(
        advanced,
        "Leave blank for automatic login (no password)",
        "Leave blank to use pct enter from the host",
    )
    edit(
        advanced,
        'local _pw_display="Automatic Login"',
        'local _pw_display="No password set"',
    )
    edit(
        advanced,
        '          _pw_display="Automatic Login"',
        '          _pw_display="No password set"',
    )
    edit(
        advanced,
        "Without var_pw we autologin",
        r"TTY and console require a Debian login. Shell grants guest root\naccess to anyone with Proxmox console permission.",
        r"\n\n(App default: ${var_cmode:-tty})",
    )
    edit(
        "ui/defaults.func",
        "empty => autologin",
        "leave blank to use pct enter on the host",
    )
    edit(
        "ui/advanced.func",
        '        _enable_keyctl="1"\n        if ((_going_back))',
        '        _enable_keyctl="0"\n        if ((_going_back))',
    )
    edit(
        "core/build.func",
        "_cs_download() {",
        "_cs_download() { echo 'Missing verified Core file' >&2; exit 1;",
        "\n}",
    )
    edit(
        "ui/defaults.func",
        '    for f in \\\n      "${base}/default.vars"',
        '    for f in "${base}/default.vars"; do\n',
        '      [ -f "$f" ]',
    )
    edit(
        "ui/menu.func",
        "  if command -v systemctl >/dev/null 2>&1 && systemctl is-active -q ping-instances.service; then",
        "",
        "  if declare -f get_next_container_identifier",
    )
    edit(backend, "  # Keyctl for unprivileged containers", "", '  if [ "$ENABLE_FUSE"')
    edit(
        backend,
        "_pct_create() {",
        "_pct_create() {\n  [[ $var_os == debian && $var_version == 13 && $CT_TYPE == 1 && $2 == *:vztmpl/debian-13-standard_*_amd64.tar.* ]] || return 1",
    )
    edit(
        backend,
        "    # Detect broken DNS resolver",
        """    # Respect local DNS. Check resolver access as the APT download user.
    if ! pct exec "$CTID" -- runuser -u _apt -- test -r /etc/resolv.conf; then
      msg_error "CT $CTID: _apt cannot read /etc/resolv.conf. Check /etc permissions."
      exit 6
    fi
    for mirror in deb.debian.org security.debian.org; do
      if ! pct exec "$CTID" -- runuser -u _apt -- timeout 15 getent ahostsv4 "$mirror" >/dev/null; then
        msg_error "CT $CTID: _apt cannot resolve $mirror. Local DNS retained."
        exit 6
      fi
    done

""",
        "    # apt does not wait",
    )
    edit(
        backend,
        '    if [[ "${DNS_RETRY_OVERRIDE:-false}" == "true" ]]; then',
        "",
        "    install_ssh_keys_into_ct",
    )
    edit(backend, "    # 7: no connection out at all", "", "    local max_option=")
    edit(backend, "(default: 1, auto-remove in 60s)", "(default: 2, keep after 60s)")
    edit(backend, 'case "${response:-1}" in', 'case "${response:-2}" in')
    edit(
        backend,
        '      msg_info "No response - removing container',
        '      msg_warn "No response. Keeping CT ${CTID}."\n',
        "    else\n      while read",
    )
    edit("ui/build-ui.func", '  DIAGNOSTICS="yes"', '  DIAGNOSTICS="no"')


if __name__ == "__main__":
    if sys.argv[1] == "engine":
        lock = json.loads((ROOT / "install/core.json").read_text())
        engine = ROOT.parent / "engine"
        unpack_core(
            engine,
            lock,
            download(
                "https://api.github.com/repos/community-scripts/core/tarball/"
                + lock["ref"]
            ),
        )
        adapt(engine)
    elif sys.argv[1] == "bundle":
        bundle(sys.argv[2])
    elif sys.argv[1] == "clients":
        check_clients(sys.argv[2])
    else:
        sys.exit("Unknown preparation step")
