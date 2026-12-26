#!/bin/bash
# Only for the fresh, disposable Debian CI job. Run the real Python service without PID 1.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && -f /.dockerenv && ! -e /opt/labelforge && ! -e /etc/labelforge.conf && ! -e /run/systemd/system ]] || exit 2
fixture=$(mktemp -d)
export fixture PATH="$fixture:/usr/local/bin:$PATH"
mkdir -p /run/systemd/system /etc/systemd/system
# Serve this checkout as a candidate release before the public manifest advances.
python3 - <<'PY'
import hashlib,json,os,tarfile
from pathlib import Path
from install.update import REQUIRED
fixture=Path(os.environ["fixture"])
files={}
with tarfile.open(fixture/"release.tgz","w:gz") as tar:
    for name in REQUIRED | {"install/mac.py"}:
        files[name]=hashlib.sha256(Path(name).read_bytes()).hexdigest()
        tar.add(name,arcname="source/"+name)
(fixture/"release.json").write_text(json.dumps(dict(files=files,version=Path("VERSION").read_text().strip(),ref="a"*40)))
(fixture/"update.py").write_bytes(Path("install/update.py").read_bytes())
PY
cat > "$fixture/curl" <<'STUB'
#!/bin/bash
case "$*" in
  *install/release.json*) cp "$fixture/release.json" release.json ;;
  *install/update.py*) cat "$fixture/update.py" ;;
  *LabelForge/tarball/*) cat "$fixture/release.tgz" ;;
  *) exec /usr/bin/curl "$@" ;;
esac
STUB
cat > "$fixture/systemctl" <<'STUB'
#!/bin/bash
set -e
case "$1" in
  daemon-reload|enable) exit 0 ;;
  stop|disable)
    if [[ -f "$fixture/pid" ]]; then
      kill "$(cat "$fixture/pid")" || true
      rm "$fixture/pid"
    fi ;;
  start|restart)
    systemctl stop
    install -d -o labelforge -g labelforge -m 700 /var/lib/labelforge
    set -a
    source /etc/labelforge.conf
    set +a
    cd /opt/labelforge/current
    LF_STATE=/var/lib/labelforge setpriv --reuid=labelforge --regid=labelforge --init-groups venv/bin/python -B server.py </dev/null >"$fixture/output" 2>&1 &
    echo $! >"$fixture/pid" ;;
  is-active) kill -0 "$(cat "$fixture/pid")"; echo active ;;
  *) exit 2 ;;
esac
STUB
chmod +x "$fixture/curl" "$fixture/systemctl"
trap 'cat "$fixture/output" 2>/dev/null || true; systemctl stop' EXIT
bash install.sh </dev/null
labelforge status | grep '127.0.0.1:8174'
labelforge-access status
test -x /usr/local/bin/labelforge-update
labelforge stop
labelforge start
sleep 2
/usr/bin/curl -fsS http://127.0.0.1:8174/ | grep -q 'LabelForge'
echo REMOVE | labelforge uninstall
test -f /var/lib/labelforge/settings.db
test ! -L /usr/local/bin/labelforge
