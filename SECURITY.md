# Security and privacy

Use the latest [published release](https://github.com/crafty184/LabelForge/releases/latest) on a trusted network. Review the [access guide](docs/access.md) before allowing other clients. Default HTTP access does not encrypt labels in transit. Treat Proxmox console permission as guest administrator access.

## Report a security concern

Keep vulnerability details out of public issues, discussions and pull requests. If GitHub offers **Report a vulnerability** on the [Security page](https://github.com/crafty184/LabelForge/security), use that private form. Otherwise, open a public issue titled **Private security contact requested** with only a request for a confidential channel. Wait for the maintainer to arrange private contact before sharing details.

In private, include the affected version, installation method, impact and a minimal synthetic example. Never send actual returns, customer data, access tokens, passwords or private keys.

## Security review

The last full review was for 0.5.1. Later changes to device keys, saving from the extension and extension permissions are covered in the [Companion review](docs/extension/review.md). Dependencies are checked again on every change.

The review covered the pinned Python packages, document handling and access controls. It was a source review with synthetic regression tests. It does not establish that every PDF or dependency is safe.

- **Dependencies.** Run `python3 tools/audit.py` with curl installed to check exact runtime pins against [PyPI release metadata](https://docs.pypi.org/api/json/). It sends package names and versions only. The review found [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) in Pillow 13.0.0. LabelForge does not call the affected ImageMath operations. The check reports this advisory and allows this specific pin while no fix is listed. Reassess if ImageMath is introduced. Other active findings or a listed fix fail the check. This check does not cover all bundled native libraries or system packages.
- **Documents.** The service limits PDF uploads to 20 MiB and runs one worker at a time with a 60-second timeout. The worker checks for encryption, attachments, forms and selected active content. Linux adds memory and system call restrictions. Use trusted documents. Browser downloads, print spools and backups are outside the worker boundary.
- **Access.** Tests exercise allowed networks, Host and Origin validation, trusted proxy handling, session expiry and login throttling. All clients permitted by the default HTTP policy can change preferences and read enabled history. Use a narrower allowlist on shared networks. Keep history off unless needed.
