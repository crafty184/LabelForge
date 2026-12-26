# Debian 13

Use an amd64 Debian 13 computer, VM or existing container with systemd. This installs directly on that machine. For a Proxmox node use the [container wizard](../installation.md).

Run in an interactive shell as root or as a sudo user. If curl is missing, first run `apt-get update && apt-get install -y curl ca-certificates` as root.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

1. Review the package installation and authorize sudo when requested.
2. Press Enter for local access or enter the number of the trusted private subnet you recognize. Noninteractive setup defaults to loopback. On a remote server use the LAN option or an SSH tunnel. Never select a shared or untrusted network.
3. Wait for the synthetic shipping label and barcode check. Open the displayed URL. Reserve the LAN address in DHCP.

The installer creates a dedicated service account, a virtual environment under `/opt/labelforge` and a systemd service enabled at boot. It stores state under `/var/lib/labelforge` and configuration in `/etc/labelforge.conf` and `/etc/labelforge-access.json`. No printer drivers are needed on the server.

Run `sudo labelforge status` to check the service. Use `sudo labelforge configure` to switch between local and LAN access. For individual clients, password access or proxy configuration, use [the advanced access guide](../access.md). Reinstalling with existing configuration retains it. Use [management commands](../administration/management.md) for updates and removal.
