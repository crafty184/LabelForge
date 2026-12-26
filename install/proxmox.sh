#!/bin/bash
# Run from an extracted LabelForge archive in an interactive Proxmox host shell.
set -euo pipefail
cd "$(dirname "$0")/.."
fail() { printf 'LabelForge: %s\n' "$*" >&2; exit 1; }
[[ $EUID == 0 ]] || fail 'Run this in the Proxmox host shell as root.'
for cmd in pct pvesh pveam pvesm ip python3 tar; do
  command -v "$cmd" >/dev/null || fail "Missing $cmd. Use a Proxmox VE host."
done
[[ $(uname -m) == x86_64 ]] || fail 'This installer requires an amd64 Proxmox host.'
printf '\nLabelForge  |  Debian 13 (Trixie)  |  Unprivileged LXC\n\n'
echo '  1) Default   Next free CT ID, automatic storage, vmbr0, DHCP'
echo '  2) Advanced  Choose CT ID, storage, bridge, subnet and resources'
echo '  q) Cancel'
read -rp 'Installation mode [1] ' mode
case ${mode:-1} in
  1) advanced=0 ;;
  2) advanced=1 ;;
  q|Q) exit 0 ;;
  *) fail 'Choose 1, 2 or q.' ;;
esac
id=$(pvesh get /cluster/nextid)
bridge=vmbr0
network=''
cores=1
memory=1024
size=4
if (( advanced )); then
  read -rp "Container ID [$id] " choice
  id=${choice:-$id}
  pvesm status
fi
[[ $id =~ ^[1-9][0-9]{2,8}$ ]] || fail 'Invalid container ID.'
pvesh get /cluster/nextid --vmid "$id" >/dev/null || fail 'Container ID unavailable.'
storage() {
  local kind=$1 default=$2 label=$3 options value
  options=$(pvesm status --content "$kind" | awk '$3=="active" {print $1}')
  [[ -n $options ]] || fail "No active storage supports $kind."
  if ! grep -Fxq "$default" <<< "$options"; then default=${options%%$'\n'*}; fi
  value=''
  if (( advanced )); then read -rp "$label [$default] " value; fi
  value=${value:-$default}
  grep -Fxq -- "$value" <<< "$options" || fail "Invalid storage for $kind."
  printf '%s' "$value"
}
disk=$(storage rootdir local-lvm 'Root storage')
cache=$(storage vztmpl local 'Template storage')
if (( advanced )); then
  read -rp 'Bridge [vmbr0] ' choice
  bridge=${choice:-vmbr0}
  read -rp 'Trusted IPv4 subnet (blank uses the guest DHCP subnet): ' network
  read -rp 'CPU cores [1] ' choice
  cores=${choice:-1}
  read -rp 'RAM in MiB [1024] ' choice
  memory=${choice:-1024}
  read -rp 'Disk in GiB [4] ' choice
  size=${choice:-4}
  [[ $cores =~ ^[1-9][0-9]{0,2}$ ]] || fail 'Invalid CPU count.'
  [[ $memory =~ ^[1-9][0-9]{3,7}$ && $memory -ge 1024 ]] || fail 'Use at least 1024 MiB.'
  [[ $size =~ ^[1-9][0-9]{0,4}$ && $size -ge 4 ]] || fail 'Use at least 4 GiB.'
fi
[[ $bridge =~ ^[a-zA-Z0-9_.-]+$ ]] && ip link show "$bridge" >/dev/null || fail 'Bridge unavailable. Choose an existing bridge in Advanced mode.'
if [[ -n $network ]]; then
  python3 -c 'import ipaddress,sys; n=ipaddress.IPv4Network(sys.argv[1]); sys.exit(not n.is_private)' "$network" || fail 'Enter a private subnet such as 192.168.1.0/24.'
fi
echo "Create Debian 13 CT $id on $disk with $cores CPU(s), $memory MiB RAM, $size GiB disk."
echo "Template storage $cache, bridge $bridge, DHCP, HTTP port 8174 for ${network:-the guest subnet}."
echo 'Anyone on that subnet can use LabelForge without a password.'
read -rp 'Create this container? [y/N] ' go
[[ $go == [yY] ]] || { echo 'Cancelled.'; exit 0; }
echo '[1/4] Finding the Debian 13 template...'
pveam update
template=$(pveam available --section system | awk '$2 ~ /^debian-13-standard_.*_amd64\.tar\.(zst|xz|gz)$/ {print $2}' | sort -V | tail -1)
[[ -n $template ]] || fail 'No Debian 13 amd64 template found. Check pveam available --section system.'
cached=$(pveam list "$cache" | awk '{print $1}')
if ! grep -Fxq "$cache:vztmpl/$template" <<< "$cached"; then pveam download "$cache" "$template"; fi
bundle=$(mktemp)
trap 'unlink "$bundle"' EXIT
tar -cf "$bundle" VERSION server.py worker.py access.py install/accessctl.py web/login.html web/login.js requirements.txt web/{index.html,app.js,style.css} install/{debian.sh,labelforge.service,check.py,update.py}
echo "[2/4] Creating unprivileged CT $id..."
pct create "$id" "$cache:vztmpl/$template" --hostname labelforge --unprivileged 1 \
  --cores "$cores" --memory "$memory" --swap 0 --rootfs "$disk:$size" --onboot 1 \
  --net0 "name=eth0,bridge=$bridge,ip=dhcp,type=veth"
trap 'echo "Installation interrupted. Inspect the newly created CT $id before retrying." >&2' ERR
pct start "$id"
echo "[3/4] Waiting for CT $id to receive an IPv4 address..."
for _ in {1..45}; do
  cidr=$(pct exec "$id" -- ip -o -4 addr show dev eth0 scope global 2>/dev/null | awk 'NR==1 {print $4}') || true
  [[ -n $cidr ]] && break
  sleep 2
done
[[ -n $cidr ]] || fail "CT $id has no DHCP address. Check $bridge and DHCP."
host=${cidr%/*}
if [[ -z $network ]]; then
  network=$(python3 -c 'import ipaddress,sys; print(ipaddress.IPv4Interface(sys.argv[1]).network)' "$cidr")
fi
python3 - "$host" "$network" <<'PY'
import ipaddress,sys
host=ipaddress.IPv4Address(sys.argv[1])
network=ipaddress.IPv4Network(sys.argv[2])
if host not in network or not network.is_private or network.prefixlen < 8:
    sys.exit("Guest address must belong to the trusted private subnet. Check the CT network.")
PY
pct exec "$id" -- sh -ec '. /etc/os-release; test "$ID" = debian && test "$VERSION_ID" = 13' || fail "CT $id did not identify as Debian 13."
echo '[4/4] Installing LabelForge and checking the service...'
pct push "$id" "$bundle" /root/labelforge.tar
pct exec "$id" -- mkdir -p /root/labelforge
pct exec "$id" -- tar xf /root/labelforge.tar -C /root/labelforge
pct exec "$id" -- env LF_CLIENTS=network LF_HOST="$host" LF_NETWORK="$network" bash /root/labelforge/install/debian.sh
echo "Reserve $host for CT $id in DHCP to keep the service address stable."
echo "Open http://$host:8174 from $network"
