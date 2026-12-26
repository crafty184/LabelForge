# Getting started

If someone already hosts LabelForge for you, open their URL in a browser on the computer that prints your labels. You only need one LabelForge service.

## Choose where to install

- **I print from my Mac.** Follow [macOS](installation/macos.md). No server, Homebrew or administrator account is needed.
- **I have a Debian PC, VM or existing Debian guest.** Follow [Debian](installation/debian.md). Choose LAN access if printing from a different computer.
- **I want Proxmox to create a container.** Follow [Proxmox VE](installation.md). The node command always creates a new guest.
- **I want to inspect and run a checkout.** Follow [manual installation](manual.md).

The one-line installer requires Bash, curl and internet access for setup. It trusts GitHub main and checks application files against SHA-256 hashes in the release manifest. Those hashes are not a separate signature. Downloads include Python packages and, on some Macs, a Python runtime. Review [install.sh](../install.sh) first. Windows browsers can use an existing server. Windows, Ubuntu, Docker and Raspberry Pi do not have native installers in this release.

## First label

1. Verify the printer already prints a normal 4 × 6″ PDF from your computer.
2. Open the exact URL shown by the installer. For local mode use [127.0.0.1](http://127.0.0.1:8174/) on the installed computer.
3. Drop a return PDF into LabelForge. Compare the orange selection with the upright preview. Use **Edit** to correct it.
4. Choose **Print**, select the printer and set 4 × 6″ paper at actual size. [More printing help](usage/printing.md).
5. Select **Clear** when done. History is off by default. Review **Settings → Security** before allowing other devices.

[User guide](usage.md) · [Manage the service](administration/management.md) · [Troubleshooting](troubleshooting.md)
