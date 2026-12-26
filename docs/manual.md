# Manual installation

## Start locally

Use Python 3.12 or 3.13. On Linux install libseccomp2 first. Run these commands from a trusted checkout.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python server.py
```

Open [LabelForge on this computer](http://127.0.0.1:8174). Use this exact address because the app checks the host and origin.

## Manual installation on a trusted LAN

HTTP uses IP restrictions without a login. All permitted users can change settings and retrieve enabled history. Limit access at your firewall. Keep public port forwarding off. Plain HTTP exposes data to network observers. Prefer HTTPS on shared networks.

Use an inspected checkout of a specific commit. For a manual installation you can transfer a source-only bundle from a trusted computer.

```sh
git rev-parse HEAD
git archive --format=tar.gz --prefix=LabelForge/ -o LabelForge.tar.gz HEAD
shasum -a 256 LabelForge.tar.gz
```

Transfer the archive over SSH. Compare the output of `sha256sum LabelForge.tar.gz` on the target with the trusted digest before extracting. Run `tar xzf LabelForge.tar.gz` and `cd LabelForge` as the administrator. Installation and updates need access to package repositories. Runtime processing works offline.

### Legacy host installer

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

Run `labelforge-access configure` inside the guest to change the client list or enable [HTTPS and authentication](access.md). After changing the guest IP or subnet, update the policy and any Caddy configuration to match.

### Maintenance

- Run `systemctl status labelforge` and `journalctl -u labelforge` for service diagnostics. Confirm the configured IP is assigned and the browser URL matches exactly.
- To update, transfer the new verified source into the Debian guest and run `bash install/debian.sh` there. This prepares a fresh virtual environment, saves a settings database backup under `/opt/labelforge/backups` and switches versions. It attempts rollback if the HTTP check fails.
- Run `bash install/debian.sh --rollback` from the extracted source to switch to the previous installed version. This preserves current data. For database recovery, stop the service, restore the chosen backup as `/var/lib/labelforge/settings.db` owned by labelforge with mode 0600 and start the service again.
- Old releases and backups remain until removed by the administrator. Check disk space before updates. The history cap is approximately 200 MiB.
- To uninstall, run `systemctl disable --now labelforge`, remove `/etc/systemd/system/labelforge.service` and run `systemctl daemon-reload`. Remove the dedicated account, configuration and releases after checking backups. Delete `/var/lib/labelforge` and settings backups separately only when you intend to discard saved data.
