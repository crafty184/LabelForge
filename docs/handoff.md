# Maintainer handoff

Status on December 27, 2026. Start here before changing the project with a new maintainer or AI assistant, and update this page when the status changes.

## Current state

| Part | Version | Where it is |
| --- | --- | --- |
| LabelForge Server, the web app | 0.7.4 | On `main`, pinned in both update feeds. Installed copies can update. [Releases](https://github.com/crafty184/LabelForge/releases) are published by hand |
| LabelForge for Chrome, the extension | 0.8.5 | Source on `main`. Released separately with `extension-v` tags. See [how to publish it](extension/publishing.md#publish-an-extension-release) |

The two versions are independent. A server release does not ship the extension, and an extension build does not need a server release.

## Where things live

| Path | Purpose |
| --- | --- |
| `server.py`, `access.py` | Web service, [processing API](extension/api.md), device keys and [access policy](access.md) |
| `worker.py` | Short-lived restricted process that reads PDFs, finds labels and renders them |
| `web/` | Web app |
| `extension/` | Chrome extension. `settings.*` is the dropdown and setup tab, `preview.*` the print page, `worker.js` page capture, `scan.js` barcode reading |
| `install.sh`, `install/`, `ct/` | Installers, guest updater and generated release pins |
| `tools/` | Release pinning, extension packaging and dependency audit |
| `tests/` | See [how to run them](../CONTRIBUTING.md#run-locally) |

## What changed in 0.7.4

From a [security review](../SECURITY.md#security-review).

- **PyMuPDF 2.3** fixes CVE-2026-3308. It is installed with `--no-deps`, because it lists numpy, onnxruntime and other packages LabelForge never imports. Intel Macs stay on 1.28.2.
- **`requirements.txt` is generated** by `tools/lock.py` and includes hashes. Change `PINS` there, not the file.
- **Mac sandbox.** `restrict_mac` in `worker.py` denies everything after warm-up. `tests/test_sandbox.py` checks both platforms, and the `mac` CI job installs the real service.
- **Limits.** `limit_clients` caps connections per address, except behind a proxy. `flat` refuses JSON that would expand in memory.

## What changed in extension 0.8.5

- **Name.** LabelForge Companion became **LabelForge: 4 × 6 Label Printer** in the store and **LabelForge** in Chrome, because it works without a server. In the extension, the web app is always **LabelForge Server**. Source paths, the test flag and the database table keep the old name.
- **API panel.** `web/index.html` stopped saying Companion in 0.7.4. Older servers still show it.

## What changed in 0.7.2 and Companion 0.8.4

- **Save to LabelForge.** The button shows whenever a server is connected. History status is checked on click, not when a preview opens, so the extension never contacts the server unprompted. If history is off, it says where to turn it on. With a server older than 0.7.2, it asks for an update.
- **Label lifetime.** The preview says whether the label is saved and that closing the tab removes it. The five-minute clear was removed so this is accurate.
- **Privacy policy and terms.** `docs/extension/privacy.md` covers the extension and the web app, and keeps its path because it is the store listing URL. `docs/terms.md` is new and has not had a legal review.

## What changed in Companion 0.8.3

Based on the first real setup and Amazon print, which both worked.

- **Finish screen.** Connecting ends on `#ready`, with an arrow to the toolbar icon, three steps and a button to close the tab. Pinning instructions show only while the icon is not pinned.
- **Server buttons.** "Parse with LabelForge" appeared even when the label was already found, where it had nothing to do. The buttons are now named for what they do and hidden once the label is found. `found` in `preview.js` tracks this. A manual crop brings them back. If the server returns the same crop, the preview keeps the original pixels, because the server resamples to 300 dpi. `unchanged` in `parse.js` decides this from the returned box and angle.

## What changed in 0.7.1 and Companion 0.8.2

- **Connecting the extension.** Setup used to run in the toolbar dropdown, which Chrome closes on any click away. The web app also erased a new key after two minutes or on leaving its panel, so the two could not be used together. **Connect a server** now opens `settings.html#setup` in a tab, or returns to the one already open. A typed address is kept as `draft` in session storage until connecting or disconnecting. Addresses can be pasted without a scheme or with a path.
- **New API keys** stay visible until **Done**, or until the key is revoked or the page is closed or reloaded. **Generate API key** is disabled meanwhile so an unsaved key is not replaced. Copy buttons fall back to `execCommand`, because browsers offer no clipboard API on plain HTTP LAN addresses.
- **Load original PDF** asks Chrome for access to that one site and removes newly granted access afterward. Without a grant, the browser's cross-origin rules blocked most sites.
- **USPS hint** accepts barcodes with a 420 + ZIP prefix. The reader returns these as `(420)90210(92)…`, not as plain digits.
- **Framed labels** keep their original pixels when an unfilled rectangle surrounds the image. A line crossing the label still forces rendering.
- **Uploaded images** follow the camera rotation tag.

## Decisions to keep

- Do not move setup back into the dropdown. The web app's key panel must also survive changing tabs and closing Settings. `tests/companion.cjs` covers both.
- Local printing works without a server or account. Every transfer to a server needs confirmation.
- Keep server and extension releases separate, with their own tags and changelogs. The server release stays marked as the latest.
- The extension installs with no site access. Request one site at a time, from a click.
- The store build allows plain HTTP only on the same computer. The self-hosted build also allows private LAN addresses. Test both ZIPs.
- The PDF worker blocks opening files after startup on Linux. Load anything it imports lazily in `warm_up()`.
- After editing `docs/extension/privacy.md` or `docs/terms.md`, run `python3 tools/companion/site.py`. The packager fails if the generated pages differ.

## Releasing

Follow the [release checks](../CONTRIBUTING.md#release-checks). Three details are easy to miss:

- Installed copies see an update as soon as the pin commit reaches `main`, before a GitHub release exists. Publish promptly, or the app's **Source code** link returns 404.
- The pin commit must directly follow the payload commit on `main`. Merge a pull request first and pin afterward. Do not pin inside the pull request, because merging can change the commit it refers to.
- Claude Code cloud sessions cannot create GitHub releases. Publish from the GitHub website or your own computer.
- Publish before pushing anything else. `tools/release.py` only accepts the pin commit as the tip of `main`.

## Commit history was rewritten

On December 27, 2026 the author email was replaced throughout the history, so every commit ID changed. File contents did not. Start from a fresh clone. Never merge or push a clone made before then, because that would bring the old commits back. Update pins inside releases before 0.7.3 refer to the old commit IDs, so install only the current version.

## Not tested

Automated tests use synthetic labels and Chromium. These still need a person:

- Chrome's real permission prompt for **Load original PDF**. The tests simulate the answer. Connecting a server has been confirmed by hand.
- Live Walmart, Target and eBay pages. Amazon has been confirmed by hand.
- One physical 4 × 6″ print.
- An upgrade on a real Proxmox guest and on a personal Mac. CI installs and removes the service on hosted Macs.

## Open items

- **v0.7.0 has no tag or release.** Copies still running it have a broken **Source code** link until they update. Tagging `06e3056` as v0.7.0 would repair it.
- **Repository cleanup.** The optional `companion-site/` website was removed. The policy and terms are read on GitHub and bundled with the extension.
- **Chrome Web Store.** [Approved and listed](https://chromewebstore.google.com/detail/labelforge-4-%C3%97-6-label-pr/gaofpfkkegaidpbnhkeanihedhhipijh). Upload each new version's `-store.zip` there as well as publishing the GitHub release. See the [publishing guide](extension/publishing.md).
- **Pillow advisory.** The dependency audit reports one reviewed advisory. See [SECURITY.md](../SECURITY.md).
