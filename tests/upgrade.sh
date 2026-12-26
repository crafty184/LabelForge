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
echo "LF_ACCESS=$work/access.json" >> "$work/config"
python3 - <<'PYTEST'
import json, os, sqlite3
from pathlib import Path
from install.accessctl import initial
root = Path(os.environ['work'])
env = dict(LF_HOST='192.168.5.3', LF_NETWORK='192.168.5.0/24', LF_PORT='8174')
(root/'access.json').write_text(json.dumps(initial(env, 'network')))
with sqlite3.connect(root/'state/settings.db') as db:
    db.executescript('''
        CREATE TABLE prefs(days INTEGER, learning INTEGER);
        INSERT INTO prefs VALUES (7,1);
        CREATE TABLE profiles(sig TEXT PRIMARY KEY, data TEXT);
        INSERT INTO profiles VALUES ('sample','{"box":[0.1,0.2,0.9,0.7],"angle":90,"count":3,"corrections":2}');
    ''')
PYTEST
cp "$work/state/settings.db" "$work/original"
cp "$work/config" "$work/original-config"
cp "$work/access.json" "$work/original-access"
check_state() {
  cmp "$work/config" "$work/original-config"
  cmp "$work/access.json" "$work/original-access"
  python3 - <<'PYTEST'
import os, sqlite3
from pathlib import Path
root = Path(os.environ['work'])
def dump(path):
    return list(sqlite3.connect(path).iterdump())
backups = list((root/'opt/backups').iterdir())
assert backups
for path in [root/'state/settings.db', *backups]:
    assert dump(path) == dump(root/'original')
PYTEST
}
bash "$work/guest"
first=$(readlink "$work/opt/current")
[[ -f $first/VERSION && -x $work/bin/update && ! -L $work/bin/update ]]
bash "$work/guest"
check_state
second=$(readlink "$work/opt/current")
[[ $first != "$second" && $(readlink "$work/opt/previous") == "$first" ]]
touch "$work/fail"
if bash "$work/guest"; then exit 1; fi
[[ $(readlink "$work/opt/current") == "$second" && -e $work/failed ]]
check_state
bash "$work/guest" --rollback
check_state
[[ $(readlink "$work/opt/current") == "$first" ]]
echo 'Isolated upgrade and rollback simulation passed.'
