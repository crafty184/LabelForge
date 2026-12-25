#!/bin/bash
# No host access. Stub every Proxmox command and exercise the real installer.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export work
# Allow testing as an unprivileged user on macOS.
sed 's/\[\[ $EUID == 0 \]\]/true/;s|^cd .*|:|' install/proxmox.sh > "$work/run"
uname(){ echo x86_64; }
pvesh(){ echo 108; }
ip(){ return 0; }
pvesm(){ echo 'pool zfspool active'; }
pveam(){
  if [[ $1 == available ]]; then
    echo 'system debian-12-standard_12.1-1_amd64.tar.zst'
    if [[ ${scenario:-} != missing ]]; then echo 'system debian-13-standard_13.1-2_amd64.tar.zst'; fi
  fi
}
pct(){
  echo "$*" >> "$work/log"
  case "$*" in
    *'ip -o -4'*) echo '2: eth0 inet 192.168.9.37/24 brd 192.168.9.255 scope global eth0' ;;
    *os-release*) [[ ${scenario:-} != wrong ]] ;;
    push*) tar tf "$3" > "$work/bundle" ;;
  esac
}
export -f uname pvesh ip pvesm pveam pct
run(){
  : > "$work/log"
  printf '\n%s\n' "$1" | bash "$work/run"
}
run n
[[ ! -s $work/log ]]
if scenario=missing run y; then exit 1; fi
[[ ! -s $work/log ]]
if scenario=wrong run y; then exit 1; fi
! grep -q '^push' "$work/log" || exit 1
run y
grep -q 'create 108 pool:vztmpl/debian-13-standard_.* --unprivileged 1' "$work/log"
grep -q 'LF_HOST=192.168.9.37 LF_NETWORK=192.168.9.0/24' "$work/log"
[[ $(wc -l < "$work/bundle") -eq 11 ]]
grep -Fxq 'install/debian.sh' "$work/bundle"
grep -q 'name=eth0,bridge=vmbr0,ip=dhcp' "$work/log"
printf '2\n130\n\n\nvmbr1\n192.168.9.0/24\n2\n2048\n8\ny\n' | bash "$work/run"
grep -q 'create 130 .*--cores 2 --memory 2048 --swap 0 --rootfs pool:8 .*bridge=vmbr1' "$work/log"
echo 'Proxmox simulation passed.'
