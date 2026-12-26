"""Check exact runtime pins using the public PyPI release metadata API."""

import json
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
# Reviewed in SECURITY.md. Never suppress other packages or future versions.
reviewed = {("pillow", "13.0.0", "GHSA-rr9w-vmjp-9cg9")}
failed = False
for line in (root / "requirements.txt").read_text().splitlines():
    if not re.fullmatch(r"[\w.-]+==[\w.]+", line):
        sys.exit("Expected an exact package pin")
    name, version = line.split("==")
    metadata = json.loads(
        subprocess.check_output(
            [
                "curl",
                "-qfsS",
                "--proto",
                "=https",
                "--max-time",
                "15",
                "--retry",
                "2",
                f"https://pypi.org/pypi/{name}/{version}/json",
            ]
        )
    )
    print(line)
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
sys.exit(int(failed))
