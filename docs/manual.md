# Manual installation

For a normal installation, use the [platform guides](getting-started.md). This page covers development and installing a reviewed source archive.

## Start locally

Use Python 3.12 or 3.13. On Linux install libseccomp2 first. Run these commands from a trusted checkout.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python server.py
```

Open [LabelForge on this computer](http://127.0.0.1:8174). Use this exact address because the app checks the host and origin.

## Manual installation

For a normal installation, use the [platform guides](getting-started.md). This page covers development and installing a reviewed source archive. on a trusted LAN

HTTP uses IP restrictions without a login. All permitted users can change settings and retrieve enabled history. Limit access at your firewall. Keep public port forwarding off. Plain HTTP exposes data to network observers. Prefer HTTPS on shared networks.

Use an inspected checkout of a specific commit. For a manual installation you can transfer a source-only bundle from a trusted computer.

```sh
git rev-parse HEAD
git archive --format=tar.gz --prefix=LabelForge/ -o LabelForge.tar.gz HEAD
shasum -a 256 LabelForge.tar.gz
```

Transfer the archive over SSH. Compare the output of `sha256sum LabelForge.tar.gz` on the target with the trusted digest before extracting. Run `tar xzf LabelForge.tar.gz` and `cd LabelForge` as the administrator. Installation and updates need access to package repositories. Runtime processing works offline.

### Existing Debian system or LXC

Target Debian 13 amd64 with systemd. Replace the example addresses with your server's fixed address and corresponding trusted subnet. Set LF_CLIENTS to the trusted computer's IP. Omitting LF_CLIENTS on a fresh native install restricts access to loopback. Run as root.

```sh
LF_HOST=192.168.1.42 LF_NETWORK=192.168.1.0/24 LF_CLIENTS=192.168.1.20 bash install/debian.sh
```

Without those variables the installer binds to loopback. Default port is 8174. The service runs as a dedicated labelforge user. Existing settings in `/etc/labelforge.conf` take precedence on subsequent installations. After changing the address or subnet in that file, restart the service.

Run `labelforge-access configure` inside the guest to change the client list or enable [HTTPS and authentication](access.md). After changing the guest IP or subnet, update the policy and any Caddy configuration to match.

### Maintenance

For routine administration use [the management commands](administration/management.md). If you manage releases manually, run `bash install/debian.sh` from the new reviewed source directory to upgrade. Run `bash install/debian.sh --rollback` to activate the previous release. [Database recovery](administration/backup-restore.md) is separate. Check available disk space periodically as old releases and backups remain on disk.
