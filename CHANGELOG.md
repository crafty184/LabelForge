# LabelForge changelog

## 0.4.3

- See the installed version in the footer and Settings, including when offline.
- Choose **Settings → Check for updates** to check GitHub on demand. The server compares versions locally. No labels, settings or installed version are sent.
- Get installation instructions when a newer version is available. Updates still require confirmation in the Debian guest console.
- Added upgrade troubleshooting and regression tests for preferences, learned layouts, access configuration, database backups and rollback.

**Upgrade from 0.3 or newer** by running `labelforge-update` as root inside the existing Debian guest. Confirm the update and refresh the page. No new LXC is needed.

## 0.4.2

- Restored Community Scripts Core defaults for nesting and keyctl in new unprivileged containers.
- Added guest systemd health checks during installation.

## 0.4.1

- Improved label review and clarified console access. The installer now opens a guest root shell directly in the Proxmox console by default.

## 0.4.0

- Adopted the pinned Community Scripts Core installer for Debian 13 on Proxmox and automatic private subnet access.
