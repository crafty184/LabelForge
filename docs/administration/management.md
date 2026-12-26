# Manage LabelForge

On macOS, run commands as the signed-in user. Use `~/.local/bin/labelforge` if the short command is unavailable. On Debian, use a root shell or prefix each command with `sudo`. On Proxmox, open the **guest** console to manage the app.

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

Use **Settings → About** to check manually. Finish active print jobs and [back up your data](backup-restore.md) first. Updates stage a separate environment, check the worker and verify a synthetic PDF through the service. A failed activation attempts to restore the previous version. Reload the browser after success. Software rollback does not restore the database.

Debian installations on 0.3 through 0.5.1 should first run `labelforge-update`. The original commands remain available on Debian. If you roll back to a release before 0.6.0, use those original commands again. For releases before 0.3 see [manual migration](../installation.md#updates-recovery-and-opt-in-migration).

For advanced Debian access policies use [labelforge-access](../access.md). The simple configuration menu replaces an HTTP client allowlist with your selection. Proxy configurations use the advanced tool.

## Uninstall

Check the backup before typing `REMOVE`. Uninstall removes the service, managed commands and installed app releases. It leaves settings and stored labels on the machine. Debian retains the service account, installed system packages and database backups. macOS retains logs and any private Python runtime. Reinstalling reuses saved settings, including LAN access. Uninstall never destroys an LXC.
