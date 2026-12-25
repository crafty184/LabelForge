"""Summarize configuration signals, not effective authentication, in a local script checkout."""

from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
patterns = {
    "host/domain setting": r"(?:allowed|trusted)[_-]?(?:hosts|domains)",
    "admin initialization": r"create_superuser|createsuperuser|is_superuser|admin[_ -]?(?:user|password|pass|token|credentials)|(?:user|pass)_admin",
    "federation or proxy": r"oidc|oauth|single.sign.on|reverse.proxy.auth|auth_request|forwardauth|remote_user",
    "password generator": r"random_password|generate_password|openssl rand|pwgen",
    "network allowlist": r"allowlist|ip_whitelist|trusted_networks|allowed_ips|trusted_proxies|ip_allowlist",
}
for category in ("ct", "install"):
    files = sorted((root / category).glob("*.sh"))
    hits = {key: [] for key in patterns}
    for f in files:
        script = "\n".join(
            line
            for line in f.read_text(errors="replace").splitlines()
            if not line.lstrip().startswith("#")
        )
        for key, pattern in patterns.items():
            if re.search(pattern, script, re.I):
                hits[key].append(f.name)
    print(category, len(files))
    for key, matched in hits.items():
        print(key, len(matched), ", ".join(matched[:4]))
