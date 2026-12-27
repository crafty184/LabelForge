# Security and privacy

Use the latest [published release](https://github.com/crafty184/LabelForge/releases/latest) on a trusted network. Review the [access guide](docs/access.md) before allowing other clients. Default HTTP access does not encrypt labels in transit. Treat Proxmox console permission as guest administrator access.

## Report a security concern

Keep vulnerability details out of public issues, discussions and pull requests. If GitHub offers **Report a vulnerability** on the [Security page](https://github.com/crafty184/LabelForge/security), use that private form. Otherwise, open a public issue titled **Private security contact requested** with only a request for a confidential channel. Wait for the maintainer to arrange private contact before sharing details.

In private, include the affected version, installation method, impact and a minimal synthetic example. Never send actual returns, customer data, access tokens, passwords or private keys.

## Security review

The server, extension, installers and repository settings were last reviewed on December 27, 2026 for LabelForge 0.7.4. It was a source review with automated scans and attacks on a disposable copy. It was not an independent penetration test and does not establish that every PDF or dependency is safe. See also the [extension review](docs/extension/review.md).

- **PDF reader.** Versions before 0.7.4 bundle MuPDF 1.26.12, which contains [CVE-2026-3308](https://github.com/advisories/GHSA-6jrq-hjxp-2x5r). Update them. PyPI does not list flaws in the MuPDF library inside PyMuPDF, so `tools/audit.py` fails when that package is more than 90 days behind. Intel Macs stay on PyMuPDF 1.28.2, the last version with an Intel Mac build. It has the fix for that CVE but not later memory safety fixes.
- **Worker restrictions.** Each document is read in a new process, one at a time, for up to 60 seconds. Linux uses seccomp and a memory limit. macOS uses its sandbox, without a memory limit. Files, network and other programs are blocked on both. If the restrictions cannot be applied, the document is refused. Browser downloads, print spools and backups are outside this boundary.
- **Documents.** Uploads are limited to 20 MiB. The worker refuses encryption, attachments, forms and selected active content. Open only documents you trust.
- **Dependencies.** Every Python package is pinned by version and SHA-256. Run `python3 tools/lock.py` to change a pin and `python3 tools/audit.py` to check them against [PyPI release metadata](https://docs.pypi.org/api/json/). It sends package names and versions only. [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) in Pillow 13.0.0 is reviewed: LabelForge does not call the affected ImageMath operations and no fix is listed. Other active findings or a listed fix fail the check. System packages are not covered.
- **Access.** Tests exercise allowed networks, Host and Origin validation, trusted proxy handling, session expiry and login throttling. Everyone permitted by the default HTTP policy can change preferences and read saved labels. Use a narrower allowlist on shared networks. Keep history off unless needed.
- **Availability.** One address can hold 10 connections. Several devices together can still occupy the server.
