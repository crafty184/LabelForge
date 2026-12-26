#!/bin/bash
# One entry point. Never install the Debian service on a Proxmox node.
set -euo pipefail
repo=https://raw.githubusercontent.com/crafty184/LabelForge/main

platform() {
  case "$(uname -s):$(uname -m)" in
    Darwin:arm64|Darwin:x86_64) echo mac ;;
    Linux:x86_64)
      if command -v pveversion >/dev/null || [[ -d /etc/pve || -x /usr/sbin/pveversion ]]; then
        echo pve
      elif [[ -f /etc/os-release && -d /run/systemd/system ]] && ( . /etc/os-release; [[ $ID == debian && $VERSION_ID == 13 ]] ); then
        echo debian
      else return 1; fi ;;
    *) return 1 ;;
  esac
}

mac_python() {
  # Use an existing compatible interpreter where available. Avoid Apple's developer tools stub.
  local p wheel sha
  for p in "$HOME/Library/Application Support/LabelForge/current/venv/bin/python" \
    /opt/homebrew/bin/python3.{13,12} /usr/local/bin/python3.{13,12}; do
    if [[ -x $p ]] && "$p" -I -c 'import sys; assert sys.version_info[:2] in [(3,12),(3,13)]' 2>/dev/null; then
      python="$p"; return
    fi
  done
  echo 'Preparing private Python 3.13 with uv 0.14.0…'
  case "$(uname -m)" in
    arm64)
      wheel=4f/b6/53273f03693939d28b735d44d37dadd578187efefab8f91e1b3fdfb5dbfe/uv-0.14.0-py3-none-macosx_11_0_arm64.whl
      sha=facb765f1064d5831935155ff350e181a691aeb57671edac3df03e4fc19c43ee ;;
    x86_64)
      wheel=cc/44/25800c67dc2bfc113b878c51d46efb9de2db785315106197530caa393fdf/uv-0.14.0-py3-none-macosx_10_12_x86_64.whl
      sha=278b26679b8213678e50c675d44fe374086ae4451c10503021fba1745af1317f ;;
    *) return 1 ;;
  esac
  curl -qfsSL --proto '=https' --max-time 180 "https://files.pythonhosted.org/packages/$wheel" -o uv.whl
  echo "$sha  uv.whl" | /usr/bin/shasum -a 256 -c -
  /usr/bin/unzip -p uv.whl '*/scripts/uv' > uv
  chmod 700 uv
  export UV_PYTHON_INSTALL_DIR="$HOME/Library/Application Support/LabelForge/python"
  ./uv --no-config python install 3.13 --no-bin
  python=$(./uv --no-config python find --managed-python 3.13)
}

main() {
  target=$(platform) || { echo 'Supported: Proxmox VE amd64, Debian 13 amd64 with systemd, macOS arm64 or x86_64.' >&2; exit 1; }
  echo "LabelForge · $target"
  if [[ $target == pve ]]; then
    [[ $EUID == 0 ]] || { echo 'Use the Proxmox node root shell.' >&2; exit 1; }
    script=$(curl -qfsSL --proto '=https' "$repo/ct/labelforge.sh")
    exec /bin/bash -c "$script"
  fi
  if [[ $target == debian ]]; then
    if [[ $EUID != 0 ]]; then
      command -v sudo >/dev/null || { echo 'Run the installer as root.' >&2; exit 1; }
      exec sudo /bin/bash -c "set -euo pipefail; repo=$repo; $(declare -f platform main); main"
    fi
    if [[ -L /opt/labelforge/current ]]; then
      exec /opt/labelforge/current/install/update.py
    fi
    apt-get update --error-on=any
    apt-get install -y ca-certificates python3 iproute2
    python=/usr/bin/python3
  elif [[ $EUID == 0 ]]; then
    echo 'Use Terminal as your signed-in Mac user without sudo.' >&2; exit 1
  fi
  if [[ $target == mac && -x "$HOME/Library/Application Support/LabelForge/current/venv/bin/python" && -f "$HOME/Library/Application Support/LabelForge/current/install/mac.py" ]]; then
    base="$HOME/Library/Application Support/LabelForge/current"
    exec "$base/venv/bin/python" -I "$base/install/mac.py" update
  fi
  umask 077
  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  cd "$work"
  if [[ $target == mac ]]; then mac_python; fi
  curl -qfsSL --proto '=https' --max-time 60 "$repo/install/release.json" -o release.json
  "$python" -I - "$target" <<'PY'
import hashlib, json, re, runpy, subprocess, sys
from pathlib import Path
manifest = json.loads(Path("release.json").read_bytes())
if "install/mac.py" not in manifest["files"]:
    sys.exit("Native release manifest unavailable. Retry after the GitHub cache refreshes.")
ref = manifest["ref"]
if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",ref):
    sys.exit("Invalid release reference")
data = subprocess.check_output(["curl","-qfsSL","--proto","=https","--max-time","60",
    f"https://raw.githubusercontent.com/crafty184/LabelForge/{ref}/install/update.py"])
if hashlib.sha256(data).hexdigest() != manifest["files"]["install/update.py"]:
    sys.exit("Updater checksum mismatch")
Path("fetch.py").write_bytes(data)
fetch=runpy.run_path("fetch.py")
files = fetch["REQUIRED"].copy()
if sys.argv[1] == "mac":
    files.add("install/mac.py")
fetch["unpack"](manifest,Path("verified"),fetch["download"](f"https://api.github.com/repos/crafty184/LabelForge/tarball/{ref}"),files)
print("Verified LabelForge", manifest["version"])
PY
  cd verified
  if [[ $target == mac ]]; then
    "$python" -I install/mac.py install
  else
    umask 022
    if [[ ! -e /etc/labelforge.conf ]]; then
      plan=$(python3 -I install/accessctl.py plan)
      read -r LF_HOST LF_NETWORK LF_CLIENTS <<< "$plan"
      export LF_HOST LF_NETWORK LF_CLIENTS
    fi
    bash install/labelforge-install.sh
    /opt/labelforge/current/install/update.py status
  fi
}
main
