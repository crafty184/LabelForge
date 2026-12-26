# Manage LabelForge

On macOS, run commands as the signed-in user. Use `~/.local/bin/labelforge` if the short command is unavailable. On Debian, use a root shell or prefix each command with `sudo`. On Proxmox, open the [guest console](../installation.md#console-and-guest-password) to manage the app. For versions before 0.6.0, see [Updates](#updates) first.

| Command | Purpose |
| --- | --- |
| `labelforge status` | Show the installed version, URL and service status |
| `labelforge start` | Start the service |
| `labelforge stop` | Stop the service until started again or the next login or boot |
| `labelforge restart` | Restart after a configuration change |
| `labelforge configure` | Switch between local-only and private LAN access |
| `labelforge logs` | Show the latest service log lines |
| `labelforge update --check` | Compare versions without installing |
| `labelforge update` | Check for a newer release and ask before installing |
| `labelforge update --rollback` | Switch to the previous software if available |
| `labelforge uninstall` | Confirm removal of the service and installed releases |

## Updates

Check the version in the footer. **Settings → About → Check for updates** contacts GitHub only when requested. It does not install anything.

![About panel with installed version and manual update button](../screenshots/about.png)

Finish print jobs and [back up your data](backup-restore.md). Choose the command for the **installed** version.

| Installation | Where to run it | Command |
| --- | --- | --- |
| Mac | Terminal, signed in as the installing user | `~/.local/bin/labelforge update` |
| Debian 0.6.0 or later | Root shell on the server or inside the Proxmox guest | `labelforge update` |
| Debian 0.3 through 0.5.1 | Same root shell | `labelforge-update` |
| Debian before 0.3 | Inside the existing guest | [Manual migration](../installation.md#updates-recovery-and-opt-in-migration) |

Confirm the version when prompted. After the synthetic label check passes, reload the browser and verify the footer. If the check fails, the installer tries to restart the previous release. Check `labelforge status` before rolling back manually. Rollback changes the software and keeps current data. After a rollback to a version before 0.6.0, use the earlier Debian command again.

## Access

For advanced Debian access policies use [labelforge-access](../access.md). The simple configuration menu replaces an HTTP client allowlist with your selection. Proxy configurations use the advanced tool.

## Uninstall

Check the backup before typing `REMOVE`. Uninstall removes the service, managed commands and installed app releases. It leaves settings and stored labels on the machine. Debian retains the service account, installed system packages and database backups. macOS retains logs and any private Python runtime. Reinstalling reuses saved settings, including LAN access. Uninstall never destroys an LXC.
