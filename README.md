<p align="center"><img src="docs/labelforge.svg" width="68" alt=""></p>
<h1 align="center">LabelForge</h1>
<p align="center">Turn a return PDF into a print-ready 4 × 6″ shipping label.</p>
<p align="center"><a href="https://github.com/crafty184/LabelForge/releases/latest">Latest release</a> · <a href="docs/usage.md">User guide</a> · <a href="docs/getting-started.md">Installation</a> · <a href="CHANGELOG.md">Changelog</a></p>

LabelForge finds and rotates the shipping label so you can skip the screenshot and scissors. Review the crop, then print from your browser or download the PDF. Files stay on your computer or local server. Label history is off by default.

## Install

**Already running LabelForge?** [Update your installation](docs/administration/management.md#updates). Running the installer on a Proxmox node creates another container.

| Platform | Where to run the command | Who can connect by default |
| --- | --- | --- |
| [Mac](docs/installation/macos.md) | Terminal, without sudo | Only this Mac |
| [Debian 13 amd64](docs/installation/debian.md) | Debian shell with curl and root or sudo access | Only this machine |
| [Proxmox VE amd64](docs/installation.md) | Node shell as root | Everyone on the new container’s private subnet |

[Review the installer](install.sh), then run this command once.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

**Printing from another computer?** On Debian, choose your trusted subnet during setup. Everyone on the allowed subnet can use the app and read saved labels over unencrypted HTTP without a login. Keep port 8174 off the public internet.

## Print your first label

Open [LabelForge on this computer](http://127.0.0.1:8174/) for a local install or use the LAN address shown during setup. Drop in a PDF, check the preview and choose **Print**. Select 4 × 6″ paper and actual size.

![Example return PDF with the selected crop outlined in orange beside the upright label that prints](docs/screenshots/preview.png)

[Adjust a crop](docs/usage/cropping.md) · [Printer setup](docs/usage/printing.md) · [Troubleshooting](docs/troubleshooting.md) · [Manage LabelForge](docs/administration/management.md)

[LabelForge Companion for Chrome](docs/extension/README.md) opens PDFs, captures images and checks barcodes locally. No server is required.

## Project resources

- [Report a bug or suggest a change](https://github.com/crafty184/LabelForge/issues/new/choose) using synthetic examples only.
- [Maintainer handoff](docs/handoff.md) · [Contributing and tests](CONTRIBUTING.md) · [Security reporting](SECURITY.md)

[Privacy policy](docs/extension/privacy.md) · [Terms of service](docs/terms.md)

## License

LabelForge is licensed under the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`).

[Community Scripts Core](https://github.com/community-scripts/core) retains its [MIT license and copyright notice](install/upstream/LICENSE). Other third-party dependencies retain their respective licenses.
