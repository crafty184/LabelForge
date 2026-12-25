#!/bin/bash
# Run the actual staging and rollback logic under temporary paths with fake system commands.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export work
mkdir -p "$work/bin" "$work/state" "$work/system"
sed -e 's/^\[\[ $EUID .* || {/true || {/' -e 's|^cd .*|:|' \
    -e 's|/run/lock|$work|g;s|/opt/labelforge|$work/opt|g;s|/etc/systemd/system|$work/system|g;s|/etc/labelforge.conf|$work/config|g;s|/usr/local/bin|$work/bin|g;s|/var/lib/labelforge|$work/state|g' \
    -e 's|^install -d -m 700|install -d -m 700|' install/debian.sh > "$work/guest"
echo 'LF_HOST=127.0.0.1
LF_NETWORK=127.0.0.0/8
LF_PORT=8174' > "$work/config"
for stub in apt-get systemctl runuser id flock useradd; do
  printf '#!/bin/bash\nexit 0\n' > "$work/bin/$stub"
done
cat > "$work/bin/python3" <<'STUB'
#!/bin/bash
if [[ $1 == -m && $2 == venv ]]; then
  mkdir -p "$3/bin"
  cp "$work/bin/id" "$3/bin/python"
else
  exec "$real_python" "$@"
fi
STUB
cat > "$work/bin/runuser" <<'STUB'
#!/bin/bash
if [[ $* == *health.py* && -e $work/fail ]]; then
  mv "$work/fail" "$work/failed"
  exit 1
fi
STUB
cp "$work/bin/id" "$work/bin/update"
chmod +x "$work/bin/"*
export real_python=$(command -v python3)
export PATH="$work/bin:$PATH"
python3 -c 'import os,sqlite3;sqlite3.connect(os.environ["work"]+"/state/settings.db").execute("create table prefs(days)")'
bash "$work/guest"
first=$(readlink "$work/opt/current")
[[ -f $first/VERSION && -x $work/bin/update && ! -L $work/bin/update ]]
bash "$work/guest"
second=$(readlink "$work/opt/current")
[[ $first != "$second" && $(readlink "$work/opt/previous") == "$first" ]]
touch "$work/fail"
if bash "$work/guest"; then exit 1; fi
[[ $(readlink "$work/opt/current") == "$second" && -e $work/failed ]]
bash "$work/guest" --rollback
[[ $(readlink "$work/opt/current") == "$first" ]]
echo 'Isolated upgrade and rollback simulation passed.'
