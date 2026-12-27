#!/bin/bash
# Run from an inspected, pinned checkout or extracted release.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $EUID == 0 && -f /etc/debian_version && -d /run/systemd/system ]] || {
  echo "Run as root on a Debian system with systemd." >&2
  exit 1
}
command -v python3 >/dev/null || { apt-get update && apt-get install -y python3; }
umask 022
exec 9>/run/lock/labelforge-installer.lock
flock -n 9 || { echo 'An installation is already running.' >&2; exit 1; }
base=/opt/labelforge
cfg=/etc/labelforge.conf
unit=/etc/systemd/system/labelforge.service
fresh=no
if [[ ! -e $cfg ]]; then
  fresh=yes
  [[ ! -e /etc/labelforge-access.json ]] || { echo "Existing access policy. Restore the original service configuration." >&2; exit 1; }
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
  pending=$(mktemp "$cfg.XXXXXXXX")
  printf 'LF_HOST=%s\nLF_NETWORK=%s\nLF_PORT=%s\nLF_ACCESS=/etc/labelforge-access.json\n' "$host" "$subnet" "$port" > "$pending"
  mv "$pending" "$cfg"
fi
# This file is root-owned and contains the service environment.
while IFS='=' read -r key value || [[ -n $key ]]; do
  case "$key" in
    LF_HOST|LF_NETWORK|LF_PORT|LF_ORIGIN|LF_ACCESS) printf -v "$key" '%s' "$value" ;;
    ""|'#'*) ;;
    *) echo "Unsupported line in $cfg" >&2; exit 1 ;;
  esac
done < "$cfg"
origin=${LF_ORIGIN:-http://$LF_HOST:$LF_PORT}
health() {
  echo '[LabelForge] Waiting for service and testing label processing'
  local target="$LF_HOST"
  if [[ -n ${LF_ACCESS:-} ]]; then
    target=$(python3 -I -c 'import sys,json; sys.path.insert(0,sys.argv[3]); from access import Policy; print("127.0.0.1" if Policy(json.load(open(sys.argv[1]))).local_only else sys.argv[2])' "$LF_ACCESS" "$LF_HOST" "$base/current") || return 1
  fi
  runuser -u labelforge -- "$base/current/venv/bin/python" -I "$base/health.py" "$target" "$LF_PORT" "$origin" /var/lib/labelforge
}
activate() {
  if [[ -n ${LF_ACCESS:-} && ! -f $1/access.py ]]; then
    echo "Refusing rollback to a version without access controls." >&2
    return 1
  fi
  ln -sfn "$1" "$base/current" || return 1
  install -m 644 "$base/current/install/labelforge.service" "$unit" || return 1
  systemctl daemon-reload || return 1
  systemctl enable labelforge || return 1
  systemctl restart labelforge && health
}
if [[ ${1:-} == --rollback ]]; then
  [[ -L $base/previous ]] || { echo 'No previous version available.' >&2; exit 1; }
  active=$(readlink -f "$base/current")
  if ! activate "$(readlink -f "$base/previous")"; then
    echo 'Rollback health check failed. Restoring active version.' >&2
    activate "$active"
    exit 1
  fi
  exit 0
fi
echo '[LabelForge] Preparing Debian packages'
export DEBIAN_FRONTEND=noninteractive
apt-get update --error-on=any
apt-get install -y python3-venv curl libseccomp2 iproute2
id labelforge &>/dev/null || useradd --system --user-group --home-dir /var/lib/labelforge --shell /usr/sbin/nologin labelforge
install -d -m 755 "$base"
release=$(mktemp -d "$base/release.XXXXXXXX")
chmod 755 "$release"
install -d "$release/web" "$release/install"
install -m 644 VERSION access.py server.py worker.py requirements.txt "$release/"
install -m 644 web/{login.html,login.js,index.html,style.css,app.js} "$release/web/"
install -m 644 install/{debian.sh,labelforge.service,check.py} "$release/install/"
install -m 755 install/update.py install/accessctl.py "$release/install/"
install -m 644 install/check.py "$base/health.py"
echo '[LabelForge] Building isolated Python environment'
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip --disable-pip-version-check install --require-hashes --no-deps --only-binary=:all: -r "$release/requirements.txt"
echo '[LabelForge] Testing restricted worker'
runuser -u labelforge -- "$release/venv/bin/python" -I "$release/worker.py" --check
old=''
if [[ -L $base/current ]]; then
  old=$(readlink -f "$base/current")
  if [[ -f /var/lib/labelforge/settings.db ]]; then
    install -d -m 700 "$base/backups"
    python3 - "$(mktemp "$base/backups/$(date +%s).XXXXXX")" /var/lib/labelforge/settings.db <<'PY'
import sqlite3,sys
sqlite3.connect(sys.argv[2]).backup(sqlite3.connect(sys.argv[1]))
PY
  fi
fi
if [[ $fresh == yes || ( ${LF_ACCESS:-} == /etc/labelforge-access.json && ! -e /etc/labelforge-access.json && ! -L $base/current ) ]]; then
  python3 -I "$release/install/accessctl.py" init "${LF_CLIENTS:-locked}"
fi
if ! activate "$release"; then
  echo "Health check failed. Inspect journalctl -u labelforge." >&2
  if [[ -n $old ]]; then activate "$old"; fi
  exit 1
fi
if [[ -n $old ]]; then ln -sfn "$old" "$base/previous"; fi
[[ -d /usr/local/bin ]] || install -d /usr/local/bin
if [[ ! -e /usr/local/bin/labelforge-access && ! -L /usr/local/bin/labelforge-access ]]; then
  ln -s "$base/current/install/accessctl.py" /usr/local/bin/labelforge-access
fi
for name in labelforge labelforge-update update; do
  if [[ ! -e /usr/local/bin/$name && ! -L /usr/local/bin/$name ]] && ! command -v "$name" >/dev/null; then
    ln -s "$base/current/install/update.py" "/usr/local/bin/$name"
  fi
done
echo "LabelForge service verified. Check access with labelforge-access status."
