# LabelForge changelog

## 0.7.4

**Security update.** Install this version before opening more PDFs in the web app.

- Replaced the PDF reader. The old one contained [CVE-2026-3308](https://github.com/advisories/GHSA-6jrq-hjxp-2x5r), which a malicious PDF could use to run code.
- On a Mac, the process that reads PDFs can no longer open files, use the network or start programs. Linux already had these limits, which are now stricter.
- The installer checks the fingerprint of every Python package it downloads.
- One device can no longer use up every connection to the server, or most of its memory.
- **Settings → Security** calls the API panel **Chrome extension API**.

Intel Macs get an older PDF reader that includes the fix above but not later ones, because newer versions no longer support them.

Run `labelforge update` on the machine hosting LabelForge, then reload the web app. Settings, device keys, learned layouts and history are unchanged. The Chrome extension uses a different PDF reader and does not need an update.

## 0.7.3

- The Clear history button no longer touches the line above it.
- The footer is evenly spaced and says in plain words where labels stay and whether they are saved.

Run `labelforge update` on the machine hosting LabelForge, then reload the web app. Settings, device keys, learned layouts and history are unchanged. LabelForge Companion is still 0.8.4.

## 0.7.2

- LabelForge Companion 0.8.4 can save a label to your history. A device key can add labels only while history is on. It still cannot view or delete them, or change settings.
- Added links to the [privacy policy](https://github.com/crafty184/LabelForge/blob/main/docs/extension/privacy.md) and [terms](https://github.com/crafty184/LabelForge/blob/main/docs/terms.md) at the bottom of the web app.

Run `labelforge update` on the machine hosting LabelForge, then reload the web app. Settings, device keys, learned layouts and history are unchanged. LabelForge Companion is distributed separately.

## 0.7.1

- Labels surrounded by a single dashed or solid rectangle keep their original image pixels instead of being resampled.
- The processing API honors the camera rotation tag on uploaded images.
- A new API key stays in Settings → Security until you click Done, with Copy buttons for the key and server address. It no longer disappears after two minutes or when you leave the panel.
- Repaired the manual installation guide.

Run `labelforge update` on the machine hosting LabelForge, then reload the web app. Access settings, learned layouts and history are unchanged. LabelForge Companion is distributed separately.

## 0.7.0

- Added an opt-in [processing API](docs/extension/api.md) for status, label detection and 4 × 6 PDF rendering. Existing web access settings still apply. No changes to the default network configuration.
- Manage device keys in Settings → Security. Each key grants processing access only. Disabling the API revokes all keys.
- Companion 0.7.1 connects directly to the API over HTTPS or local HTTP, with a connection test and session-only credentials by default. Standalone image printing needs no server.

## 0.6.0

- One installer detects macOS, Debian 13 amd64 and Proxmox VE. The original Proxmox command and Community Scripts Core workflow remain available.
- Native Debian setup offers local-only access or a detected private IPv4 subnet. The Mac installer runs under your login, builds a private Python environment and opens the browser.
- Added `labelforge` commands for status, start, stop, restart, configuration, logs, updates and uninstall. Existing Debian commands and both update feeds remain supported.
- Expanded platform guides, printer setup, recovery and troubleshooting. Label extraction and printing are unchanged.

Existing Proxmox installations should run `labelforge-update` inside the guest. [Installation guide](https://github.com/crafty184/LabelForge/blob/main/docs/getting-started.md)

## 0.5.1

- Open the license, source for your installed release and release notes from **Settings → About**. Links open only on request.
- Added synthetic screenshots to the README, automated GitHub checks and a release verification tool.
- Added a runtime dependency advisory check and a regression test for embedded PDF attachments. See [the security review](https://github.com/crafty184/LabelForge/blob/main/SECURITY.md).
- Retired the earlier Proxmox wizards. The Community Scripts Core installer and both guest update URLs remain available.

Run `labelforge-update` inside your Debian guest, then reload the web app. No access, extraction or printing settings change.

## 0.5.0

- Compare each original page and its outlined crop with the extracted 4 × 6″ label side by side.
- Navigate General, Printing, Learning, Security and About in Settings. Version checks are under About. The printing tip can be hidden in this browser.
- Added a local favicon on the app and sign-in pages.
- Reorganized the installation and usage guides, added community reporting templates and added browser regression coverage.

Upgrade with `labelforge-update` inside the existing Debian guest, then reload the browser. The extraction and printing code is unchanged from v0.4.3.

## 0.4.3

**Printing baseline** — A physical Amazon return label was successfully parsed and printed on a PM-241-BT with continuous roll stock after an in-place upgrade.

- See the installed version in the footer and Settings, including when offline.
- Choose **Settings → Check for updates** to check GitHub on demand. The server compares versions locally. No labels, settings or installed version are sent.
- Get installation instructions when a newer version is available. Updates still require confirmation in the Debian guest console.
- Added upgrade troubleshooting and regression tests for preferences, learned layouts, access configuration, database backups and rollback.

**Upgrade from 0.3 or newer** by running `labelforge-update` as root inside the existing Debian guest. Confirm the update and refresh the page. No new LXC is needed.

## 0.4.2

- Restored Community Scripts Core defaults for nesting and keyctl in new unprivileged containers.
- Added guest systemd health checks during installation.

## 0.4.1

- Improved label review and clarified console access. The installer now opens a guest root shell directly in the Proxmox console by default.

## 0.4.0

- Adopted the pinned Community Scripts Core installer for Debian 13 on Proxmox and automatic private subnet access.
