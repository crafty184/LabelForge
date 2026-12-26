"""Verify a pinned release and optionally publish it from a clean checkout."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "crafty184/LabelForge"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def verify():
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        sys.exit("Invalid VERSION")
    notes = (ROOT / "CHANGELOG.md").read_text().split("\n## ")
    if len(notes) < 2 or notes[1].partition("\n")[0] != version:
        sys.exit("First changelog entry must match VERSION")
    body = notes[1].partition("\n")[2].strip()
    manifest = (ROOT / "install/release.json").read_bytes()
    release = json.loads(manifest)
    if (
        not body
        or release["version"] != version
        or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", release["ref"])
    ):
        sys.exit("Check notes and run tools/pin.py after committing the payload")
    if manifest != (ROOT / "install/pilot.json").read_bytes():
        sys.exit("Update feeds differ")
    bootstrap = (ROOT / "ct/labelforge.sh").read_text()
    if "<<'MANIFEST'\n" + manifest.decode() + "MANIFEST\n" not in bootstrap:
        sys.exit("Bootstrap does not match the update feed")
    for name, digest in release["files"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            sys.exit(f"Unpinned change in {name}")
    if git("rev-parse", "HEAD^") != release["ref"]:
        sys.exit("Release commit must immediately follow its pinned payload")
    return "v" + version, body


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Create a public GitHub release at the verified main commit",
    )
    args = parser.parse_args()
    tag, notes = verify()
    print(tag, notes, sep="\n")
    if args.publish:
        head = git("rev-parse", "HEAD")
        if git("status", "--porcelain") or git("branch", "--show-current") != "main":
            sys.exit("Publish from a clean main checkout")
        remote = subprocess.check_output(
            ["gh", "api", f"repos/{REPO}/commits/main", "--jq", ".sha"], text=True
        ).strip()
        if remote != head:
            sys.exit("GitHub main differs from the verified commit")
        subprocess.run(
            [
                "gh",
                "release",
                "create",
                tag,
                "--repo",
                REPO,
                "--target",
                head,
                "--title",
                "LabelForge " + tag,
                "--notes-file",
                "-",
            ],
            input=notes + "\n",
            text=True,
            check=True,
        )
