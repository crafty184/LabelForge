# Back up and restore

Use [the management commands](management.md) on the machine hosting LabelForge. Stop the service before copying data. A consistent copy includes the SQLite database and any SQLite sidecar files. Keep backups private and encrypt them. Enabled history contains names, addresses and barcodes.

| Platform | Configuration | State |
| --- | --- | --- |
| Debian and Proxmox guests | `/etc/labelforge.conf` and `/etc/labelforge-access.json` if present | `/var/lib/labelforge/` |
| macOS | `~/Library/Application Support/LabelForge/network.json` if present | `~/Library/Application Support/LabelForge/state/` |

1. Run `labelforge stop` and copy the listed paths to protected storage. Use root on Debian. Preserve ownership and file modes. Exclude `*.label` files unless you want a copy of saved labels. Browser appearance and printing tips live in browser storage.
2. Run `labelforge start` and verify the page opens. Check that your backup contains `settings.db`.
3. To restore on the same platform, install the matching release, stop the service, and move the current state aside. Restore the saved paths, preserving permissions. Debian state belongs to the labelforge user. The configuration belongs to root. The Debian access policy must be readable by the labelforge group. Mac files belong to the signed-in user.
4. Check the saved IP and access policy before starting. Run `labelforge start` and `labelforge status`, then review **Settings → Learning** and **Security**.

Debian updates also save database snapshots in `/opt/labelforge/backups`. These exclude the access policy and saved label files. Do not copy virtual environments between machines.
