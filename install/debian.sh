#!/bin/bash
# Run from an inspected, pinned checkout or extracted release.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $EUID == 0 && -f /etc/debian_version && -d /run/systemd/system ]] || {
  echo "Run as root on a Debian system with systemd." >&2
  exit 1
}
command -v python3 >/dev/null || { apt-get update && apt-get install -y python3; }
base=/opt/labelforge
cfg=/etc/labelforge.conf
unit=/etc/systemd/system/labelforge.service
if [[ ! -e $cfg ]]; then
  host=${LF_HOST:-127.0.0.1}
  subnet=${LF_NETWORK:-127.0.0.0/8}
  port=${LF_PORT:-8174}
  python3 - "$host" "$subnet" "$port" <<'PY'
import ipaddress, socket, sys
host,subnet,port=sys.argv[1:]
ip=ipaddress.IPv4Address(host)
lan=ipaddress.IPv4Network(subnet)
if not lan.is_private or ip not in lan or ip.is_unspecified or not 1024<=int(port)<=65535 or not port.isdecimal():
    sys.exit("Select a private local address, matching trusted subnet and unprivileged port.")
with socket.socket() as s:
    s.bind((host,int(port)))
PY
  printf 'LF_HOST=%s\nLF_NETWORK=%s\nLF_PORT=%s\n' "$host" "$subnet" "$port" > "$cfg"
fi
# This file is root-owned and contains the service environment.
source "$cfg"
origin=${LF_ORIGIN:-http://$LF_HOST:$LF_PORT}
health() {
  curl --noproxy '*' -fsS --max-time 3 --retry 8 --retry-connrefused --retry-delay 1 \
    -H "Host: ${origin#*//}" "http://$LF_HOST:$LF_PORT/" | grep -q LabelForge
}
activate() {
  ln -sfn "$1" "$base/current"
  install -m 644 "$base/current/install/labelforge.service" "$unit"
  systemctl daemon-reload
  systemctl enable labelforge
  systemctl restart labelforge && health
}
if [[ ${1:-} == --rollback ]]; then
  [[ -L $base/previous ]] || exit 1
  activate "$(readlink -f "$base/previous")"
  exit
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv curl libseccomp2
id labelforge &>/dev/null || useradd --system --user-group --home-dir /var/lib/labelforge --shell /usr/sbin/nologin labelforge
install -d -m 755 "$base"
release=$(mktemp -d "$base/release.XXXXXXXX")
chmod 755 "$release"
install -d "$release/web" "$release/install"
install -m 644 server.py worker.py requirements.txt "$release/"
install -m 644 web/{index.html,style.css,app.js} "$release/web/"
install -m 644 install/labelforge.service "$release/install/"
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip --disable-pip-version-check install --only-binary=:all: -r "$release/requirements.txt"
runuser -u labelforge -- "$release/venv/bin/python" -I "$release/worker.py" --check
old=''
if [[ -L $base/current ]]; then
  old=$(readlink -f "$base/current")
  ln -sfn "$old" "$base/previous"
  if [[ -f /var/lib/labelforge/settings.db ]]; then
    install -d -m 700 "$base/backups"
    python3 - "$base/backups/$(date +%s).db" <<'PY'
import sqlite3,sys
sqlite3.connect('/var/lib/labelforge/settings.db').backup(sqlite3.connect(sys.argv[1]))
PY
  fi
fi
if ! activate "$release"; then
  echo "Health check failed. Inspect journalctl -u labelforge." >&2
  if [[ -n $old ]]; then activate "$old"; fi
  exit 1
fi
echo "LabelForge is ready at $origin"
