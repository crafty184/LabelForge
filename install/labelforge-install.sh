#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
. /etc/os-release
[[ $ID == debian && $VERSION_ID == 13 && $(dpkg --print-architecture) == amd64 ]] || {
  echo "LabelForge requires Debian 13 amd64." >&2
  exit 1
}
exec bash install/debian.sh
