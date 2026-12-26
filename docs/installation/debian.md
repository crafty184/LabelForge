# Debian 13

Use an amd64 Debian 13 computer, VM or existing container with systemd. This installs directly on that machine. For a Proxmox node use the [container wizard](../installation.md).

Run in an interactive shell as root or as a sudo user. If curl is missing, first run `apt-get update && apt-get install -y curl ca-certificates` as root.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

1. Authorize sudo if prompted. The installer downloads the required packages.
2. **Printing on this computer?** Press Enter for local access. **Printing from another computer?** Enter the number next to your trusted private subnet. Everyone on that subnet can use the app over unencrypted HTTP without a login. Unattended setup defaults to local access.
3. Wait for the synthetic shipping label and barcode check. For local access, open [LabelForge](http://127.0.0.1:8174/) on this machine. For LAN access, open the displayed server URL on the computer with the printer and reserve the server address in DHCP. [Try a label](../usage/printing.md).

The installer creates a dedicated service account, a virtual environment under `/opt/labelforge` and a systemd service enabled at boot. It stores state under `/var/lib/labelforge` and configuration in `/etc/labelforge.conf` and `/etc/labelforge-access.json`. No printer drivers are needed on the server.

If you are already root, omit `sudo`. Run `sudo labelforge status` to check the service. Use `sudo labelforge configure` to switch between local and LAN access. For individual clients, password access or proxy configuration, use [the advanced access guide](../access.md). Reinstalling with existing configuration retains it. Use [management commands](../administration/management.md) for updates and removal.
