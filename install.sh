#!/usr/bin/env bash
# Public bootstrap. Keep terminal input available for the Proxmox wizard.
set -euo pipefail
[[ $EUID == 0 ]] && command -v pct >/dev/null || {
  echo 'Run this from the Proxmox VE host shell as root.' >&2
  exit 1
}
ref=83b8a1141a32f652445699bf41588b9983c0b68f5c3194e4f0cee087f3f7494e
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
echo 'Downloading LabelForge for Debian 13...'
curl -qfsSL --proto '=https' --retry 2 --max-time 120 \
  "https://api.github.com/repos/crafty184/LabelForge/tarball/$ref" -o "$work/source.tgz"
cd "$work"
tar -xzf source.tgz --strip-components=1 --no-same-owner
sha256sum -c - <<'FILES'
5a0692f0069008206d589941463ee4474f5f712dd1c2b6851c6ca02e76a4f423  install/proxmox.sh
dcfbc976678fd9e58d3e287f00c5e21b3a723ea8c274b7742748488ffeeb905f  install/debian.sh
6d3dc854bbbd192e0165cbe6ba4681c3c6a144ed6b088b7f4eda31982dd3baf2  install/labelforge.service
26f8f5cfee37e18b60b1528d91a1ee3732b69e67868bae5b85b8aa739d4d852f  server.py
5ee5837c6400175487e1c9b50bc221998b860113019251279d139fa2cf413892  worker.py
d4206be2a0635e7f21e32a44755a8969556bdf9fce4bd67988ecbf3447932040  requirements.txt
039f45f0f81977daeed41bc0aeca29379a5de80813f6446bb2c155298b296dd8  web/index.html
f928493f2754de2981a3808efc64b68f1aa26b17130fffa406ba2aededd510b4  web/app.js
187d7657dbd00898712188892ee624f8ce50b7b1cf41a9bdc342a9442e7e1161  web/style.css
FILES
bash install/proxmox.sh
