#!/usr/bin/env bash
# Run under Bash 5 from a staged tree. No Proxmox commands or real network.
set -e
[[ -d engine && -f verified/install/core-host.sh && $BASH_VERSINFO -ge 5 ]] || exit 2
export COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL=1 TERM=xterm
export CORE_REF=test APP_REF=test
curl() { echo "Unexpected HTTP request: $*" >&2; exit 90; }
wget() { exit 90; }
[[ ! -f /etc/pve/storage.cfg ]] || exit 2
source verified/install/core-host.sh
export COMMUNITY_SCRIPTS_STATE_DIR="$PWD/state"
mkdir -p "$COMMUNITY_SCRIPTS_STATE_DIR"
cat() {
  if [[ $1 == /proc/sys/kernel/random/uuid ]]; then echo 12345678-0000-0000-0000-000000000000
  else command cat "$@"; fi
}
pveversion() { echo 'pve-manager/9.1/test'; }
pvesh() { echo 432; }
pct() { echo "Unexpected pct $*" >&2; exit 92; }
pvesm() { echo "Unexpected pvesm $*" >&2; exit 93; }
for fn in shell_check root_check pve_check ensure_whiptail arch_check arm64_notice ssh_check maxkeys_check storage_content_check resolve_os_version ensure_storage_selection_for_vars_file; do
  eval "$fn() { :; }"
done
get_next_container_identifier() { echo 432; }
is_container_id_available() { return 0; }
get_valid_container_id() { echo 432; }
ensure_global_default_vars_file() { echo "$COMMUNITY_SCRIPTS_STATE_DIR/default.vars"; }
whiptail() {
  [[ "$*" == *"Community-Scripts Options"* && "$*" == *"Default Install"* ]] || { echo "Unexpected dialog $*" >"$PWD/problem"; exit 94; }
  echo 1 >&2
}
variables
start
lf_validate
[[ $CT_TYPE == 1 && $METHOD == default && $DISK_SIZE == 4 && $RAM_SIZE == 1024 && $DIAGNOSTICS == no && $NET == dhcp ]]
lf_access
_pve_fetch_install_script
[[ $_install_script == *"LF_CLIENTS='network'"* && $_install_script != *'@PAYLOAD@'* ]]
"$BASH" -n scripts/install/labelforge-install.sh
(
  umask 077
  pct() {
    [[ $1 == create && $(umask) == 0022 ]] || exit 98
    mkdir "$COMMUNITY_SCRIPTS_STATE_DIR/etc"
  }
  _pct_create 432 local:vztmpl/debian-13-standard_13.6-1_amd64.tar.zst
  [[ -d $COMMUNITY_SCRIPTS_STATE_DIR/etc && $(umask) == 0077 ]]
  if _pct_create 432 local:vztmpl/debian-12-standard_12.0-1_amd64.tar.zst; then exit 99; fi
)
# Drive the upstream build path until the real CT creation boundary.
(
  lxc_os_support_check() { :; }
  pct_timezone() { :; }
  validate_storage_space() { :; }
  check_storage_health() { :; }
  create_lxc_container() {
    [[ $PCT_OSVERSION == 13 && $PCT_OSTYPE == debian && $CTTYPE == 1 &&
       $PCT_OPTIONS_STRING == *"-unprivileged 1"* && $PCT_OPTIONS_STRING != *"-features"* &&
       $PCT_OPTIONS_STRING == *"-cmode shell"* && $SSH == no &&
       $PCT_OPTIONS_STRING == *"-memory 1024"* && $PCT_OPTIONS_STRING == *"ip=dhcp"* &&
       $_install_script == *"LF_CLIENTS='network'"* ]] || exit 96
    echo "Core provisioning plan verified"
    exit 0
  }
  # Only the physical bridge existence check depends on Linux sysfs.
  BRG=vmbr0
  eval "$(declare -f build_container | sed 's|/sys/class/net/|$COMMUNITY_SCRIPTS_STATE_DIR/|g')"
  mkdir -p "$COMMUNITY_SCRIPTS_STATE_DIR/vmbr0"
  export TMPDIR="$COMMUNITY_SCRIPTS_STATE_DIR"
  build_container
  exit 97
)
CT_TYPE=0
if lf_validate; then exit 95; fi
CT_TYPE=1
METHOD=advanced
whiptail() {
  if [[ $* == *--menu* ]]; then echo devices >&2; else echo 192.168.7.15 >&2; fi
}
lf_access
_pve_fetch_install_script
[[ $_install_script == *"LF_CLIENTS='192.168.7.15'"* ]]
echo 'Core wizard, default resources, restrictions, advanced access and guest handoff passed.'
