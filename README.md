<p align="center"><img src="docs/labelforge.svg" width="68" alt=""></p>
<h1 align="center">LabelForge</h1>
<p align="center">Print shipping labels at 4 × 6″ without screenshots or scissors.</p>
<p align="center"><a href="#get-started">Get started</a> · <a href="docs/usage.md">User guide</a> · <a href="docs/extension/README.md">Chrome extension</a> · <a href="https://github.com/crafty184/LabelForge/releases/latest">Latest release</a></p>

Return labels often arrive on a full letter-size page, sideways, next to instructions you don't need. LabelForge finds the label, turns it upright and fits it to your thermal printer.

![A return page on the left with the shipping label outlined, and the upright 4 × 6 label ready to print on the right](docs/screenshots/preview.png)

## Get started

LabelForge is two separate programs: a Chrome extension, and a web app that the extension calls LabelForge Server. Use either one alone, or connect them to save labels from the extension to the web app. Each has its own version and updates.

| | Chrome extension | Web app |
| --- | --- | --- |
| **Best for** | Printing a label from the page you're on | Return PDFs, several labels at once and saved labels |
| **Runs on** | Desktop Chrome on Windows, Mac or Linux | A Mac, a Debian 13 machine or a Proxmox server |
| **Used from** | The same browser | Any browser that can reach it, including on Windows |
| **Setup** | [Add to Chrome](https://chromewebstore.google.com/detail/labelforge-4-%C3%97-6-label-pr/gaofpfkkegaidpbnhkeanihedhhipijh) | [Install the web app](#install-the-web-app) |

**Not sure?** Start with the extension. It needs no account or server.

## What it does

- Finds the shipping label on a return page or PDF and turns it upright.
- Shows you the crop before you print, so you can adjust it.
- Checks that barcodes are readable in the extension.
- Prints several labels at once from the web app, and can remember layouts you correct.
- Saves labels for 7, 30 or 90 days if you turn history on. It is off by default.
- Keeps files on your computer or your own server. There is no LabelForge cloud, account or tracking.

LabelForge doesn't sell postage or create shipments.

## The Chrome extension

![The extension showing a label ready to print, with rotate, crop, print and download buttons](docs/screenshots/extension.png)

Open a page with a shipping label and click the LabelForge icon. It opens Amazon return labels directly. On other sites, select the label on screen or open the PDF.

**[Add to Chrome](https://chromewebstore.google.com/detail/labelforge-4-%C3%97-6-label-pr/gaofpfkkegaidpbnhkeanihedhhipijh)** · [How to use the extension](docs/extension/README.md)

## Install the web app

**Already running it?** [Update your installation](docs/administration/management.md#updates) instead. Running the installer on a Proxmox node creates another container.

| Platform | Where to run the command | Who can connect by default |
| --- | --- | --- |
| [Mac](docs/installation/macos.md) | Terminal, without sudo | Only this Mac |
| [Debian 13 amd64](docs/installation/debian.md) | Debian shell with curl and root or sudo access | Only this machine |
| [Proxmox VE amd64](docs/installation.md) | Node shell as root | Everyone on the new container’s private subnet |

There is no installer for Windows, Docker or Raspberry Pi. On Windows, use the extension or open the web app from another machine.

[Review the installer](install.sh), then run this command once.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

Open the address the installer shows. Drop in a PDF, check the preview and choose **Print**. Select 4 × 6″ paper and actual size.

> [!IMPORTANT]
> Use LabelForge on a trusted network only. By default, network access uses HTTP without a login or encryption, and everyone allowed to connect can see saved labels. Keep port 8174 off the public internet. See [access and HTTPS](docs/access.md).

## Help

[Printer setup](docs/usage/printing.md) · [Adjust a crop](docs/usage/cropping.md) · [Troubleshooting](docs/troubleshooting.md) · [Manage LabelForge](docs/administration/management.md) · [Web app changelog](CHANGELOG.md) · [Extension changelog](extension/CHANGELOG.md)

[Report a bug or suggest a change](https://github.com/crafty184/LabelForge/issues/new/choose). Never post a real label. For vulnerabilities, see [security reporting](SECURITY.md). To work on the code, see [contributing](CONTRIBUTING.md).

## License and policies

LabelForge is licensed under the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`). It is an independent project with no affiliation with any retailer or carrier.

[Community Scripts Core](https://github.com/community-scripts/core) retains its [MIT license and copyright notice](install/upstream/LICENSE). Other third-party dependencies retain their respective licenses.

[Privacy policy](docs/extension/privacy.md) · [Terms of service](docs/terms.md)
