#!/usr/bin/env bash
# Core passes this script to bash -c inside the newly provisioned guest.
set -euo pipefail
umask 022
trap '' HUP
test -n "${SESSION_ID:-}" && [[ $SESSION_ID =~ ^[a-f0-9]{8}$ ]] || exit 1
marker="/root/.install-$SESSION_ID"
trap 'rc=$?; if ((rc)); then echo "$rc" >"$marker.failed"; else touch "$marker.done"; fi; if [[ -n ${stage:-} ]]; then rm -rf -- "$stage"; fi' EXIT
rm -f "$marker.failed" "$marker.done"
touch "$marker.log"
chmod 600 "$marker.log"
exec > >(tee -a "$marker.log") 2>&1
stage=$(mktemp -d)
cd "$stage"
base64 -d <<'ARCHIVE' | tar -xzf - --no-same-owner
@PAYLOAD@
ARCHIVE
# Only the allowlisted files verified on the host were bundled.
cidr=$(ip -o -4 addr show dev eth0 scope global | awk 'NR==1{print $4}')
network=$(python3 -I - "$cidr" <<'PY'
import ipaddress,sys
addr=ipaddress.IPv4Interface(sys.argv[1])
if not any(addr.network.subnet_of(ipaddress.ip_network(prefix))
           for prefix in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
    sys.exit("LabelForge requires a directly connected private IPv4 network.")
print(addr.network)
PY
)
export LF_HOST="${cidr%/*}" LF_NETWORK="$network" LF_CLIENTS='@CLIENTS@'
echo "[LabelForge] Local IPv4 $LF_HOST on $network. HTTP access: $LF_CLIENTS"
bash install/labelforge-install.sh
