"""Check exact runtime pins using the public PyPI release metadata API."""

import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lock import release

root = Path(__file__).resolve().parents[1]
# Reviewed in SECURITY.md. Never suppress other packages or future versions.
reviewed = {("pillow", "13.0.0", "GHSA-rr9w-vmjp-9cg9")}
# PyPI does not list flaws in the MuPDF library bundled with PyMuPDF, such as
# CVE-2026-3308. Its fixes arrive only in new releases, so do not fall behind.
STALE = timedelta(days=90)
# The last release with an Intel Mac wheel. Drop Intel support or replace it if
# a serious flaw is reported in MuPDF 1.28.2.
FROZEN = {("PyMuPDF", "1.28.2")}


def behind(name, version):
    """Return newer stable releases, oldest first, with their upload dates."""
    uploads = {
        v: min(datetime.fromisoformat(f["upload_time_iso_8601"]) for f in files)
        for v, files in release(name)["releases"].items()
        if files and re.fullmatch(r"[\d.]+", v)
    }
    order = lambda v: [int(n) for n in v.split(".")]
    return sorted((when, v) for v, when in uploads.items() if order(v) > order(version))


failed = False
text = (root / "requirements.txt").read_text().replace("\\\n", "")
for line in text.splitlines():
    if line.startswith("#"):
        continue
    pin = re.match(
        r"([\w.-]+)==([\w.]+)(?: ; [^#]+?)?((?:\s+--hash=sha256:[0-9a-f]{64})+)$", line
    )
    if not pin:
        sys.exit("Expected an exact package pin with hashes")
    name, version, _ = pin.groups()
    print(f"{name}=={version}")
    metadata = release(name, version)
    for issue in metadata["vulnerabilities"]:
        if issue.get("withdrawn"):
            continue
        known = (name.lower(), version, issue["id"]) in reviewed and not issue.get(
            "fixed_in"
        )
        print(
            "  reviewed" if known else "  review required",
            issue["id"],
            issue.get("fixed_in"),
        )
        failed |= not known
    newer = behind(name, version)
    if newer:
        print(f"  newer release available: {newer[-1][1]}")
        late = datetime.now(timezone.utc) - newer[0][0] > STALE
        if name == "PyMuPDF" and (name, version) not in FROZEN and late:
            print("  update required: PDF reader is more than 90 days behind")
            failed = True
sys.exit(int(failed))
