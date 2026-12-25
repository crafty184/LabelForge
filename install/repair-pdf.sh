#!/bin/bash
# One-time repair for the first LabelForge Debian installer.
set -euo pipefail
[[ $EUID == 0 && -L /opt/labelforge/current ]] || {
  echo 'Run as root inside the existing LabelForge container.' >&2
  exit 1
}
cd /opt/labelforge/current
old=7300f2042a386f1d792a4ec108931d01f233c2aedb843fb77071e260426710c9
new=5ee5837c6400175487e1c9b50bc221998b860113019251279d139fa2cf413892
ref=83b8a1141a32f652445699bf41588b9983c0b68f5c3194e4f0cee087f3f7494e
check_worker() {
  runuser -u labelforge -- "$PWD/venv/bin/python" -I "$PWD/$1" --check
}
case $(sha256sum worker.py | cut -d' ' -f1) in
  "$new") check_worker worker.py; exit 0 ;;
  "$old") ;;
  *) echo 'Worker version differs. No changes made.' >&2; exit 1 ;;
esac
file=$(mktemp ./worker.XXXXXXXX.py)
trap 'rm -f -- "$file"' EXIT
curl -qfsSL --proto '=https' --max-time 60 "https://raw.githubusercontent.com/crafty184/LabelForge/$ref/worker.py" -o "$file"
printf '%s  %s\n' "$new" "$file" | sha256sum -c -
chmod 644 "$file"
check_worker "$file"
cp -p worker.py worker.py.pre-rotation-fix
mv -f "$file" worker.py
echo 'Updated worker. Retry your PDF in LabelForge. No restart is needed.'
