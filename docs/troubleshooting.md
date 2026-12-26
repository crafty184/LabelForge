# Troubleshooting

Run service commands on the machine hosting LabelForge. Use `~/.local/bin/labelforge` on a Mac. On Debian use root or sudo. On Proxmox use the guest console. [Console asking for a password?](installation.md#console-and-guest-password)

| Symptom | What to check |
| --- | --- |
| Installer reports an unsupported platform | Use Debian 13 amd64 with systemd, a Proxmox VE amd64 node, or Terminal on a Mac. On a minimal Debian installation install curl and CA certificates as root first. |
| Mac reports a LaunchAgent error | Run in a logged-in desktop session without sudo. Check `~/Library/Application Support/LabelForge/service.log` and whether another application owns port 8174. |
| Command not found | On a Mac try `~/.local/bin/labelforge status`. On Debian try `/usr/local/bin/labelforge status`. Older guests should use `labelforge-update` first. Existing commands with the same name are not overwritten. |
| Connection refused | Check `labelforge status` and `labelforge logs`. Use the displayed address. Local mode is only reachable on the machine running the service. If you opened `127.0.0.1` on a different computer, run `labelforge configure` on the server, choose the trusted LAN and open the displayed address instead. |
| Forbidden or blank page | Use the exact displayed hostname or IPv4 address, scheme and port. Use 127.0.0.1 instead of localhost for local mode. Check the trusted client list and DHCP address. |
| Port already in use | Identify the service with `lsof -nP -iTCP:8174` on a Mac or `ss -ltn` on Debian. Resolve the conflict before initial installation. |
| No label or poor print | Check for a shipping label rather than an in-store drop-off code. Use [manual selection](usage/cropping.md) and [printing checks](usage/printing.md). |
| Update or installer failure | Check the system clock, DNS, internet connectivity and available disk space. Keep TLS verification enabled. See [Proxmox troubleshooting](installation.md#interrupted-package-downloads) or [rollback](administration/management.md#updates). |

If [opening a GitHub issue](https://github.com/crafty184/LabelForge/issues/new/choose), include the operating system, architecture, version and sanitized error. Use synthetic documents only. Do not share labels, addresses, barcodes, credentials or raw logs.
