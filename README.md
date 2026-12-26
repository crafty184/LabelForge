# LabelForge

Drop a return PDF onto the page, check the extracted shipping label, and choose **Print** or **Download PDF**. LabelForge runs on your computer or a trusted home network. It needs no retailer login, external API, cloud service, or printer driver on the server.

## Install on Proxmox VE

**For a new installation**, run this command as root in the Proxmox **node shell**. The [installer](ct/labelforge.sh) creates an unprivileged Debian 13 LXC on amd64. The Community Scripts Core workflow was tested from scratch on Proxmox with LabelForge 0.4.0.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge.sh)"
```

Core identifies LabelForge as an unofficial source because this repository hosts its own installer. Review the source before continuing.

- **Default Install** uses DHCP, 1 CPU, 1 GiB RAM and a 4 GiB disk. Starting in 0.4.2, the installer follows Core’s unprivileged defaults for nesting and keyctl and checks Debian for failed units before reporting success. Open the address in the CT notes and reserve the assigned IP in DHCP.
- **Access** defaults to the guest’s directly connected private IPv4 subnet. Everyone on it can use the app and read enabled history over unencrypted HTTP on port 8174. Choose **Advanced Install** for individual device restrictions or to disable remote access.
- **Existing installation** users can run `labelforge-update` inside a 0.3 or newer guest. The host installer always creates a new container.

See the [installation guide and fallback](docs/installer-pilot.md), [access options](docs/access.md) and [product requirements](PRD.md).

### Check for updates

Starting in **0.4.3**, the footer and **Settings** show the installed version even offline. Choose **Settings → Check for updates** to compare it with the [published build](install/pilot.json). Only this action asks the server to contact GitHub. The request includes no documents, settings or installed version. There is no scheduled check.

To upgrade an existing 0.3 or newer guest, open its **Console** in Proxmox and run the following as root. Confirm the version when prompted, then reload the web app.

```bash
labelforge-update
```

The web app cannot install software. An in-place upgrade keeps your access policy, preferences and learned layouts. See the [changelog](CHANGELOG.md), [releases](https://github.com/crafty184/LabelForge/releases) and [troubleshooting guide](docs/installer-pilot.md#troubleshooting-updates).

### Open the Debian console

**Default Install opens a guest root shell directly in the Proxmox Console tab.** Only grant console access to trusted administrators. This does not enable root SSH or change web access. For a Debian login prompt choose TTY in Advanced Install and set a guest password.

On an existing guest, run `pct list` in the **Proxmox node shell** to find the LabelForge ID. Replace 108 below with that ID. To switch to direct shell mode, run the following and reopen the Console tab.

```bash
pct set 108 --cmode shell
```

To restore the login prompt, use `pct set 108 --cmode tty`. To open a one-time root shell without changing console mode, use the following command.

```bash
pct enter 108
```

This opens a root shell in the guest. To set or reset the guest password interactively, run `passwd root`, enter the new password twice, then run `exit`. Use `root` and that password at a Debian login prompt. This does not change the web app’s access rules. See [Proxmox container management](https://pve.proxmox.com/pve-docs/pct.1.html).

## Start locally

Use Python 3.12 or 3.13. On Linux install libseccomp2 first. Run these commands from a trusted checkout.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python server.py
```

Open [LabelForge on this computer](http://127.0.0.1:8174). Use this exact address because the app checks the host and origin.

## Use the app

1. Drop, select or paste PDF files. You can add up to 10 files, 20 MiB each, with 50 MiB and 50 pages across a batch. Image-heavy or complex PDFs may hit additional rendering limits.
2. Check the preview. **Edit** opens the original page. Drag a selection or adjust its corners, then rotate as needed. Use **Select region** to add a missed label. Review uncertain choices before printing.
3. The print bar shows how many labels need review. Confirm or edit them, or select only ready labels and choose **Print selected**. Reorder or remove labels and resolve duplicate warnings. Print the whole batch or selected labels. **Download PDF** combines all pages. The PDF button on an individual card saves that label alone.
4. In the system print dialog choose the label printer, 4 × 6 inch paper, actual size, zero added margins and no headers. If the browser ignores custom paper sizes, use **Open PDF** or download the file. Select **Clear** when done.

The application identifies rectangular cut lines, shipping headings, image bounds and barcode orientation. A standalone package insert or drop-off QR code is not a shipping label. Documents with ambiguous layouts may require manual selection. LabelForge does not purchase postage or handle Bluetooth or physical media calibration.

The browser builds each PDF page from approved image pixels, without copying the original document. The print layout uses the same pixels and sizing directly in the browser. Each label is centered within a 3.75 × 5.75 inch area, preserving its aspect ratio. An already padded 4 × 6 page can retain its original size. The sample's embedded label is extracted losslessly. Vector artwork and manual crops are rasterized, normally targeting 1800 pixels on the long side. Check small text, all codes and white space around the bars.

## Manual installation on a trusted LAN

HTTP uses IP restrictions without a login. All permitted users can change settings and retrieve enabled history. Limit access at your firewall. Keep public port forwarding off. Plain HTTP exposes data to network observers. Prefer HTTPS on shared networks.

Use an inspected checkout of a specific commit. For a manual installation you can transfer a source-only bundle from a trusted computer.

```sh
git rev-parse HEAD
git archive --format=tar.gz --prefix=LabelForge/ -o LabelForge.tar.gz HEAD
shasum -a 256 LabelForge.tar.gz
```

Transfer the archive over SSH. Compare the output of `sha256sum LabelForge.tar.gz` on the target with the trusted digest before extracting. Run `tar xzf LabelForge.tar.gz` and `cd LabelForge` as the administrator. Installation and updates need access to package repositories. Runtime processing works offline.

### New Proxmox container

From the extracted project on the Proxmox host, run as root.

```sh
bash install/proxmox.sh
```

Choose the container ID, storage locations, bridge and trusted IPv4 subnet. Review the plan before approving. The script creates an unprivileged Debian 13 amd64 LXC with one core, 1 GiB RAM, no swap and 4 GiB disk. It uses DHCP and the shared Debian installer. Reserve the displayed address in DHCP. An interrupted install leaves the new container available for inspection. The script never destroys an existing guest. If creation succeeded, use the native installer inside that guest to retry.

### Existing Debian system or LXC

Target Debian 13 amd64 with systemd. Replace the example addresses with your server's fixed address and corresponding trusted subnet. Set LF_CLIENTS to the trusted computer's IP. Omitting LF_CLIENTS on a fresh native install restricts access to loopback. Run as root.

```sh
LF_HOST=192.168.1.42 LF_NETWORK=192.168.1.0/24 LF_CLIENTS=192.168.1.20 bash install/debian.sh
```

Without those variables the installer binds to loopback. Default port is 8174. The service runs as a dedicated labelforge user. Existing settings in `/etc/labelforge.conf` take precedence on subsequent installations. After changing the address or subnet in that file, restart the service.

Run `labelforge-access configure` inside the guest to change the client list or enable [HTTPS and authentication](docs/access.md). After changing the guest IP or subnet, update the policy and any Caddy configuration to match.

### Maintenance

- Run `systemctl status labelforge` and `journalctl -u labelforge` for service diagnostics. Confirm the configured IP is assigned and the browser URL matches exactly.
- To update, transfer the new verified source into the Debian guest and run `bash install/debian.sh` there. This prepares a fresh virtual environment, saves a settings database backup under `/opt/labelforge/backups` and switches versions. It attempts rollback if the HTTP check fails.
- Run `bash install/debian.sh --rollback` from the extracted source to switch to the previous installed version. This preserves current data. For database recovery, stop the service, restore the chosen backup as `/var/lib/labelforge/settings.db` owned by labelforge with mode 0600 and start the service again.
- Old releases and backups remain until removed by the administrator. Check disk space before updates. The history cap is approximately 200 MiB.
- To uninstall, run `systemctl disable --now labelforge`, remove `/etc/systemd/system/labelforge.service` and run `systemctl daemon-reload`. Remove the dedicated account, configuration and releases after checking backups. Delete `/var/lib/labelforge` and settings backups separately only when you intend to discard saved data.

## Privacy and learning

Uploads are processed in a short-lived local worker. The browser keeps source files and previews until cleared, navigation or 15 minutes of inactivity. The server does not maintain a job queue on disk. Linux workers restrict system calls after loading codecs. Other systems use process isolation and timeouts without the Linux filter. This is a personal utility for trusted inputs and users.

Settings and layout profiles live in SQLite under `.state` during local development or `/var/lib/labelforge` in the service. Learning uses a coarse layout signature, normalized crop, rotation and counts. It never needs the recipient name or tracking number. A second consistent correction on a different file can promote a suggestion if the detector also considers it safe. Duplicate document checks are in memory and restart with the service. Review conflicting or tighter crops manually. Settings lets you disable learning, export profiles, or forget individual layouts.

History starts off. If enabled, printing or downloading saves the finalized label pixels for reprinting for 7, 30 or 90 days, even if the print dialog is cancelled. Disabling history clears saved entries. The hourly cleanup also runs on startup. Host swap, backups, browser downloads and print queues are outside the app's control. Exclude the state directory from backups when appropriate.

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python worker.py --check
```

The standard suite generates its inputs in memory. For a private Amazon UPS sample matching the structure described in the PRD, run the following locally with the original and the generated PDF.

```sh
.venv/bin/python tests/verify_private.py /path/to/source.pdf /path/to/output.pdf
```

This checks exact page dimensions, rotated pixels and four barcode values at 203 dpi without logging their contents. Keep private documents outside Git. No physical printer, Safari, live LXC or 20-document accuracy benchmark has been verified yet.
