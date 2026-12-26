# Contributing to LabelForge

Use [issues](https://github.com/crafty184/LabelForge/issues/new/choose) for bugs and feature requests. For vulnerabilities follow [SECURITY.md](SECURITY.md).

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
- The release maintainer runs `python3 tools/pin.py` after committing the payload, verifies the downloaded build, then commits the generated bootstrap and both manifests together before tagging a release. Avoid editing the generated hashes manually.

This repository hosts its own installer. Submit LabelForge-specific changes here. Upstream projects have their own [contribution process](https://github.com/community-scripts/ProxmoxVE#contributing).
