<p align="center"><img src="docs/labelforge.svg" width="68" alt=""></p>
<h1 align="center">LabelForge</h1>
<p align="center">Turn a return PDF into a print-ready 4 × 6″ shipping label.</p>
<p align="center"><a href="https://github.com/crafty184/LabelForge/releases/latest">Latest release</a> · <a href="docs/usage.md">User guide</a> · <a href="docs/getting-started.md">Installation</a> · <a href="CHANGELOG.md">Changelog</a></p>

Drop in a return PDF, compare the highlighted area with the extracted label, then choose **Print** or **Download PDF**. LabelForge rotates the label and skips packing slips where it can identify them. You can adjust a crop before printing.

Documents stay on your machine or local server. Label history is off by default. The app needs no retailer account or cloud processing.

## Install

Run this in **Terminal on your Mac**, a **Debian 13 shell**, or the **Proxmox node root shell**. Read [the installer](install.sh) before running it. It detects your platform and verifies the application files against the published release manifest.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

| Choose your platform | What happens | Default access |
| --- | --- | --- |
| [macOS](docs/installation/macos.md) | Installs for your user, starts at login and opens your browser | This Mac only |
| [Debian 13 amd64](docs/installation/debian.md) | Installs a systemd service on this machine | This machine only, or choose a private subnet |
| [Proxmox VE amd64](docs/installation.md) | Runs the existing Community Scripts Core wizard and creates a **new** Debian 13 LXC | Directly connected private subnet |

On a Mac, run without sudo. On Debian, start as root or use an account with sudo and curl. If you already have LabelForge on Proxmox, **update inside the guest**. Running the installer on the node creates another container.

Open [LabelForge locally](http://127.0.0.1:8174/) for local-only installs. For LAN access use the address shown at the end of setup. HTTP allows everyone on the selected subnet to use the app and read enabled history. Do not forward the port to the internet.

[Getting started](docs/getting-started.md) · [Management and updates](docs/administration/management.md) · [Backup and restore](docs/administration/backup-restore.md) · [Troubleshooting](docs/troubleshooting.md)

## Preview

The orange outline shows the selected area. The right pane shows the upright label that will print. This example uses fictional data.

![Synthetic return sheet beside its extracted 4 × 6 label](docs/screenshots/preview.png)

## Existing Proxmox installer

Run this command as root in the **Proxmox node shell** to create a **new** container. Review the [installer](ct/labelforge.sh) before running it. LabelForge uses [Community Scripts Core](https://github.com/community-scripts/core) independently. Expect an unofficial source warning.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge.sh)"
```

| Default | Configuration |
| --- | --- |
| Container | Unprivileged Debian 13, amd64 |
| Resources | 1 CPU, 1 GiB RAM, 4 GiB storage |
| Network | DHCP on vmbr0, HTTP port 8174 |
| Console | Direct guest root shell for authorized Proxmox console users |

Open the URL in the container notes. Reserve the address in DHCP.

> **Access matters.** Everyone on the guest’s directly connected private IPv4 subnet can use the default HTTP installation and read enabled history without signing in. Use Advanced Install for a narrower allowlist. Keep the port off the public internet and restrict console permissions to trusted administrators.

[Access and HTTPS](docs/access.md) · [Troubleshooting](docs/installation.md) · [Local or manual installation](docs/manual.md)

## Update an existing installation

Open **Settings → About → Check for updates**. To install a newer version, use `labelforge update` on macOS or run it as root on Debian, including inside a Proxmox guest. For 0.3 through 0.5.1, run `labelforge-update` as root. The earlier command remains supported on Debian. Reload the browser after the update.

![About panel showing the installed version, source code and update check](docs/screenshots/about.png)

## Printing

Select your printer, 4 × 6″ paper and actual size in the system print dialog. Disable headers and added margins. Check all barcodes and edges before shipping.

**Verified baseline** · [v0.4.3](https://github.com/crafty184/LabelForge/releases/tag/v0.4.3) completed a physical Amazon return print on a PM-241-BT with continuous 4 × 6″ roll stock. Other printer and document combinations may need adjustment.

### Open the Debian console

**Default Install opens a guest root shell directly in the Proxmox Console tab.** Only grant console access to trusted administrators. This does not enable root SSH or change web access. For a Debian login prompt choose TTY in Advanced Install and set a guest password.

On an existing guest, run `pct list` in the **Proxmox node shell** to find the LabelForge ID. Replace 123 below with that ID. To switch to direct shell mode, run the following and reopen the Console tab.

```bash
pct set 123 --cmode shell
```

To restore the login prompt, use `pct set 123 --cmode tty`. To open a one-time root shell without changing console mode, use the following command.

```bash
pct enter 123
```

This opens a root shell in the guest. To set or reset the guest password interactively, run `passwd root`, enter the new password twice, then run `exit`. Use `root` and that password at a Debian login prompt. This does not change the web app’s access rules. See [Proxmox container management](https://pve.proxmox.com/pve-docs/pct.1.html).

## Project resources

- [Report a bug or suggest a change](https://github.com/crafty184/LabelForge/issues/new/choose) using synthetic examples only.
- [Contributing and tests](CONTRIBUTING.md) · [Security reporting](SECURITY.md)

## License

LabelForge is licensed under the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`).

[Community Scripts Core](https://github.com/community-scripts/core) retains its [MIT license and copyright notice](install/upstream/LICENSE). Other third-party dependencies retain their respective licenses.
