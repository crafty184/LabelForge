#!/usr/bin/env bash
# Launched by the verified bootstrap in an isolated environment.
umask 022
export COMMUNITY_SCRIPTS_CORE_DIR="$PWD/engine" COMMUNITY_SCRIPTS_ROOT="$PWD/scripts"
LF_SOURCE="$PWD/verified"
export COMMUNITY_SCRIPTS_STATE_DIR=/etc/labelforge-installer/core
export COMMUNITY_SCRIPTS_CORE_URL="https://raw.githubusercontent.com/community-scripts/core/$CORE_REF"
export COMMUNITY_SCRIPTS_URL="https://raw.githubusercontent.com/crafty184/LabelForge/$APP_REF"
export DIAGNOSTICS=no LXC_PLATFORM=pve
source "$COMMUNITY_SCRIPTS_CORE_DIR/core/build.func" || exit 1

APP=LabelForge
var_tags=labelforge
var_cpu=1
var_ram=1024
var_disk=4
var_os=debian
var_version=13
var_unprivileged=1
var_ssh=no
var_cmode=shell
var_arm64=no

# No upstream catalog entry or diagnostics. Keep the upstream source prompt.
runtime_script_status_guard() { return 0; }
diagnostics_check() { export DIAGNOSTICS=no; }
diagnostics_menu() { whiptail --msgbox "LabelForge diagnostics are disabled." 8 55 || true; }
get_header() {
  printf '  LabelForge  /  Debian 13  /  Proxmox VE\n  Default: HTTP 8174, no login, guest private subnet\n  Proxmox Console opens a guest root shell by default.\n'
}
lf_validate() {
  [[ $var_os == debian && $var_version == 13 && $CT_TYPE == 1 &&
     $CORE_COUNT =~ ^[1-9][0-9]*$ && $RAM_SIZE =~ ^[1-9][0-9]*$ && $DISK_SIZE =~ ^[1-9][0-9]*$ &&
     $RAM_SIZE -ge 1024 && $DISK_SIZE -ge 4 ]] || {
    msg_error "Use an unprivileged Debian 13 guest with at least 1 CPU, 1024 MiB and 4 GiB disk."
    return 1
  }
  [[ ${SSH:-no} == no && -z ${SSH_AUTHORIZED_KEY:-} && ! -s ${SSH_KEYS_FILE:-/dev/null} &&
     -z ${var_post_install:-} && ${ENABLE_GPU:-no} == no && ${ENABLE_TUN:-no} == no &&
     ${ENABLE_FUSE:-no} == no && ${ENABLE_MKNOD:-0} == 0 && -z ${ALLOW_MOUNT_FS:-} ]] || {
    msg_error "LabelForge requires root SSH, devices, host hooks and mount passthrough disabled."
    return 1
  }
}
lf_access() {
  LF_SCOPE=network
  if [[ $METHOD == advanced ]]; then
    LF_SCOPE=$(whiptail --title "LabelForge access" --menu "HTTP without a login" 13 70 3 \
      network "Connected private subnet" devices "Selected private IPv4 addresses" locked "Disable remote access" 3>&1 1>&2 2>&3) || return 1
    if [[ $LF_SCOPE == devices ]]; then
      LF_SCOPE=$(whiptail --inputbox "Private IPv4 addresses separated by commas" 9 68 3>&1 1>&2 2>&3) || return 1
      python3 -I "$LF_SOURCE/install/prepare.py" clients "$LF_SCOPE" || return 1
    fi
  fi
  python3 -I "$LF_SOURCE/install/prepare.py" bundle "$LF_SCOPE"
}
lf_health() {
  local state rc=0 failed
  state=$(pct exec "$CTID" -- timeout 60s systemctl is-system-running --wait) || rc=$?
  if (( rc == 124 )); then
    msg_error "CT $CTID: timed out waiting for Debian to finish booting."
  elif (( rc != 0 )) || [[ $state != running ]]; then
    msg_error "CT $CTID: systemd reported ${state:-unknown state}."
  fi
  if ! failed=$(pct exec "$CTID" -- systemctl --failed --no-legend --no-pager --plain); then
    msg_error "CT $CTID: unable to check failed systemd units."
    return 1
  fi
  if [[ -n $failed ]]; then
    msg_error "CT $CTID: failed systemd units"
    printf '%s\n' "$failed" >&2
    return 1
  fi
  (( rc == 0 )) && [[ $state == running ]] || return 1
  if ! pct exec "$CTID" -- systemctl is-active --quiet labelforge; then
    msg_error "CT $CTID: LabelForge is inactive. Check journalctl -u labelforge inside the guest."
    return 1
  fi
}
lf_main() {
  install -d -m 700 "$COMMUNITY_SCRIPTS_STATE_DIR"
  header_info "$APP"
  variables
  export DIAGNOSTICS=no
  color
  catch_errors
  start
  lf_validate || exit 1
  lf_access || exit 1
  build_container
  if ! lf_health; then
    msg_warn "CT $CTID retained. Inspect it with pct enter $CTID before starting another install."
    exit 1
  fi
  local cidr url notes console
  cidr=$(pct exec "$CTID" -- ip -o -4 addr show dev eth0 scope global | awk 'NR==1{print $4}')
  url="http://${cidr%/*}:8174"
  if [[ $LF_SCOPE == network ]]; then
    LF_SCOPE=$(python3 -I -c 'import ipaddress,sys; print(ipaddress.IPv4Interface(sys.argv[1]).network)' "$cidr")
  elif [[ $LF_SCOPE == locked ]]; then
    url="Remote access disabled"
  fi
  console="Debian login. Set a password inside the guest with passwd root."
  if [[ ${CT_CMODE:-} == shell ]]; then
    console="Direct guest root shell for Proxmox console users."
  fi
  notes=$(printf 'LabelForge · CT %s\n%s\nInitial HTTP access: %s\n\nProxmox Console: %s\nProxmox node shell: pct enter %s\nInside the guest:\n  Configure app access: labelforge-access configure\n  Update: labelforge-update' "$CTID" "$url" "$LF_SCOPE" "$console" "$CTID")
  pct set "$CTID" --description "$notes" || msg_warn "Could not write CT notes"
  msg_ok "Debian running, no failed units, LabelForge active"
  printf '\n%s\n' "$notes"
}
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then lf_main; fi
