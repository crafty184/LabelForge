#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $EUID == 0 ]] || exit 1
for cmd in pct pvesh pveam pvesm ip; do command -v "$cmd" >/dev/null; done
id=$(pvesh get /cluster/nextid)
read -rp "Container ID [$id] " choice
id=${choice:-$id}
[[ $id =~ ^[1-9][0-9]{2,8}$ ]]
pvesh get /cluster/nextid --vmid "$id" >/dev/null
pvesm status
read -rp 'Root storage [local-lvm] ' disk
read -rp 'Template storage [local] ' cache
read -rp 'Bridge [vmbr0] ' bridge
disk=${disk:-local-lvm}
cache=${cache:-local}
bridge=${bridge:-vmbr0}
for value in "$bridge" "$cache" "$disk"; do [[ $value =~ ^[a-zA-Z0-9_.-]+$ ]]; done
ip link show "$bridge" >/dev/null
read -rp 'Trusted IPv4 subnet, e.g. 192.168.1.0/24: ' network
python3 -c 'import ipaddress,sys; n=ipaddress.IPv4Network(sys.argv[1]); sys.exit(not n.is_private)' "$network"
echo "Create unprivileged Debian 13 LXC $id on $disk with 1 core, 1 GiB RAM, 4 GiB disk."
echo "Template storage $cache, bridge $bridge, DHCP, HTTP port 8174 for $network."
read -rp 'Create this container? [y/N] ' go
[[ $go == [yY] ]] || exit
pveam update
template=$(pveam available --section system | awk '$2 ~ /^debian-13-standard_.*amd64.tar/ {print $2}' | sort -V | tail -1)
[[ -n $template ]]
if ! pveam list "$cache" | grep -Fq "$template"; then pveam download "$cache" "$template"; fi
bundle=$(mktemp)
trap 'unlink "$bundle"' EXIT
tar -cf "$bundle" server.py worker.py requirements.txt web/{index.html,app.js,style.css} install/{debian.sh,labelforge.service}
pct create "$id" "$cache:vztmpl/$template" --hostname labelforge --unprivileged 1 \
  --cores 1 --memory 1024 --swap 0 --rootfs "$disk:4" --onboot 1 \
  --net0 "name=eth0,bridge=$bridge,ip=dhcp,type=veth"
trap 'echo "Installation interrupted. Inspect the newly created CT $id before retrying." >&2' ERR
pct start "$id"
for _ in {1..45}; do
  host=$(pct exec "$id" -- hostname -I 2>/dev/null | awk '{print $1}') || true
  [[ $host =~ ^[0-9.]+$ ]] && break
  sleep 2
done
[[ $host =~ ^[0-9.]+$ ]]
pct push "$id" "$bundle" /root/labelforge.tar
pct exec "$id" -- mkdir -p /root/labelforge
pct exec "$id" -- tar xf /root/labelforge.tar -C /root/labelforge
pct exec "$id" -- env LF_HOST="$host" LF_NETWORK="$network" bash /root/labelforge/install/debian.sh
echo "Reserve $host for CT $id in DHCP to keep the service address stable."
