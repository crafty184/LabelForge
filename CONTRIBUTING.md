# Contributing to LabelForge

Use [issues](https://github.com/crafty184/LabelForge/issues/new/choose) for bugs and feature requests. For vulnerabilities follow [SECURITY.md](SECURITY.md).

Maintainers should read the [handoff notes](docs/handoff.md) for the current status, design decisions and open items.

## Keep shipping data private

Use generated examples. Never attach real PDFs, labels, tracking numbers, barcodes, addresses, credentials, access configuration or unredacted logs. Check staged files with `git diff --cached` before publishing.

## Run locally

Follow [local setup](docs/manual.md#start-locally). Run the following from the repository root with the virtual environment installed.

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python worker.py --check
node --check web/app.js
bash tests/upgrade.sh
```

The tests use synthetic documents. The optional Core smoke test needs the archive matching [the Core lock](install/core.json) and Bash 5. Set `LF_CORE_ARCHIVE` and `LF_BASH` to their paths before running the suite.

For UI changes, install Playwright and Chromium in a disposable Node environment. Make the Playwright package available to Node, then run `.venv/bin/python tests/browser.py`. This starts a temporary loopback service, generates a synthetic PDF and intercepts printing. Set `CHROME_CHANNEL=chrome` to use installed Chrome.

For a local comparison of a two-page return with one embedded label rotated 90° and its downloaded output, run `.venv/bin/python tests/verify_label.py /path/to/source.pdf /path/to/output.pdf`. This optional check expects a specific layout with four codes and does not apply to all returns. Keep both files outside the checkout.

## Submit a change

- Keep the change focused and explain how you tested it. Include synthetic screenshots for UI changes.
- Preserve the [v0.4.3 printing baseline](https://github.com/crafty184/LabelForge/releases/tag/v0.4.3). Check the original page stays out of print and exported PDFs.
- Keep browser assets local. Avoid logging uploaded content or adding background requests.
- Maintain compatibility with the previously installed guest updater. Its file list determines what an existing installation can receive.
- Leave generated hashes to the [release process](#release-checks).

This repository hosts its own installer. Submit LabelForge-specific changes here. Upstream projects have their own [contribution process](https://github.com/community-scripts/ProxmoxVE#contributing).

## Release checks

1. Update `VERSION` and add a matching heading at the top of `CHANGELOG.md`. Run the tests and `python3 tools/audit.py`. Commit and push the payload to main.
2. Run `python3 tools/pin.py`. Review and verify the pinned downloads. Commit only the generated bootstrap and both update manifests as the next commit. Run `python3 tools/release.py` to check the pins and preview the notes.
3. Push the pin commit. Verify the Test workflow, guest upgrade and both published feeds. Run `python3 tools/release.py --publish` from a clean main checkout using authenticated GitHub CLI. This creates a public release at the checked commit using the version and changelog. CI has read-only permissions and cannot publish.
4. [Build the extension](docs/extension/publishing.md) and attach the self-hosted ZIP, the one without `-store`, to the new release. The install guide links to the latest release, so every release needs it, even if the extension has not changed.

For README screenshots, point `TEST_SHOTS` at an empty temporary directory before running the browser test. For the extension, set `SETUP_SHOTS` the same way with `--companion`. Review `preview1100.png`, `about1100.png` and `amazon.png` before copying them to `preview.png`, `about.png` and `extension.png` under `docs/screenshots`. They contain synthetic labels only. Keep private documents and other screenshots out of Git.

## Native installation tests

`tests/test_native.py` checks routing, LAN selection, guest compatibility and Mac recovery. The Debian CI job runs `tests/debian-container.sh` in a disposable Debian 13 container with a local release fixture and a systemctl substitute. It starts the actual app under its service account. Do not run the script on an installed system. Test real boot behavior separately. The existing Core smoke test remains independent.

Keep the 16-file guest allowlist compatible with older guests. The macOS installer is an extra file in the pinned manifest. Check both native paths using the generated manifest before publishing. Avoid putting personal configuration, release archives or test state into source control.
