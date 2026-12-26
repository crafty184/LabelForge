# Proxmox installer pilot · 0.2.0

This is an independent LabelForge installer. The [stable installer](../install.sh) remains pinned to its previous revision. **The pilot creates a new guest. Do not run it to update an existing LXC.**

On a disposable amd64 Proxmox VE node with DHCP, open an interactive root shell and run the following command after reviewing the [bootstrap](../ct/labelforge.sh).

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge.sh)"
```

The public command trusts GitHub and this project's main branch for the first script. For a fixed installer, substitute a reviewed commit ID for main. The script pins the source revision and verifies each required file before use. No global Community Scripts settings are read or changed. If whiptail is missing, the pilot asks before installing the package on the host.

## What to expect

- Choose **Default Install** for an unprivileged Debian 13 amd64 guest with 1 CPU, 1 GiB RAM, 4 GiB disk, DHCP, Linux bridge and start on boot. Check the bridge in the summary. A single eligible storage pool is selected automatically. Multiple choices open a picker.
- **Advanced Install** uses Next, Back and Escape. Choose ID, hostname, disk, CPU, RAM, bridge, DHCP or static address and gateway, DNS, VLAN, a trusted subnet and verbosity. The trusted network must be a private subnet containing the guest within the guest network. Review the summary before choosing Create LXC.
- **User Defaults** and **App Defaults** are LabelForge-only JSON files in /etc/labelforge-installer. Use Settings to edit or forget preferences. CT IDs, static addresses and gateways are never saved. Review stored network settings before reuse.
- Choose specific device IPs for HTTP on port 8174, disable remote access pending HTTPS setup, or explicitly allow the full subnet. See [authentication and Caddy setup](access.md). Reserve the guest IP when using DHCP.
- The host log is /var/log/labelforge-install.log. A failed install preserves the guest. Retry the failed step when offered or stop to investigate. The pilot includes no automatic removal. If creation succeeded, inspect that guest before starting another installation.
- Success requires a barcode self-test and a synthetic two-page upload through the actual application. The probe checks orientation, dimensions, decoded values and exclusion of the insert. The URL and update command appear in the guest notes.

## Interrupted package downloads

The wizard checks whether Debian's download account can read the resolver configuration, checks the IPv4 default route and resolves both Debian mirrors as `_apt`. It retries while DHCP and DNS settle. If the checks fail, use a second node shell, replacing CTID with the displayed container number.

```sh
pct exec CTID -- sh -c 'ip -4 route; ls -ld /etc /etc/resolv.conf; runuser -u _apt -- cat /etc/resolv.conf; runuser -u _apt -- getent ahostsv4 deb.debian.org; runuser -u _apt -- getent ahostsv4 security.debian.org'
```

On a fresh dedicated pilot guest, if `/etc` is root-owned with mode 0700 and the download user gets permission denied, use `pct exec CTID -- chmod 0755 /etc` and repeat the checks. Never apply this recursively. Version 0.3.2 separates the wizard's private file mask from the mask used for guest creation.

When the route and both lookups work, choose **Retry this step** in the original wizard. If the installer is already busy, wait for completion. The creation command starts another guest. A successful lookup only confirms DNS at the time of the test.

## Updates, recovery and opt-in migration

The 0.2 updater has a fixed file list that excludes the new access files. Use the manual migration below for that transition. Once a policy is enabled, rollback to software without access controls is blocked.

Run `labelforge-update --check` **inside a pilot guest** to compare versions. Use `labelforge-update` to inspect and confirm a newer pilot release. The shorter `update` alias is installed only if unused. If another command owns either name, use `/opt/labelforge/current/install/update.py`. The updater fetches the [pilot manifest](../install/pilot.json) over GitHub HTTPS, validates individual files against it, and runs only the guest installer. The manifest is trusted through the repository and TLS. It is not a separately signed release.

The Debian installer saves a settings database backup under /opt/labelforge/backups, stages the new environment, and restores the previous software if the health check fails. Use `labelforge-update --rollback` to return to the prior software. Database restores are separate. Back up retained labels separately if needed. If the previous version predates the updater, use the verified source bundle to install again.

For an **opt-in** migration, first back up the guest. Transfer a reviewed pilot archive using the README instructions. In the existing Debian 13 guest only, run `bash install/labelforge-install.sh` from its extracted directory. This reuses /etc/labelforge.conf and /var/lib/labelforge. It does not invoke the host wizard, create a CT or change networking. Run `labelforge-access configure` in the guest to opt in.

## Upstream and release gates

The [reviewed Core loader](https://github.com/community-scripts/core/blob/079776e8192b01544181d2673f008746c26c68bb/core/build.func) can source additional remote files. Its [menu](https://github.com/community-scripts/core/blob/079776e8192b01544181d2673f008746c26c68bb/ui/menu.func) also manages diagnostics. Following the [plan](proxmox-installer-plan.md), this pilot adapts the menu and [wizard navigation](https://github.com/community-scripts/core/blob/079776e8192b01544181d2673f008746c26c68bb/ui/advanced.func) locally under the [MIT license](../install/upstream/LICENSE). The wizard deliberately excludes privileged containers, host hooks, root SSH, extra devices and diagnostics. It does not load the full upstream engine or provide every upstream setting.

Run the Python suite, `bash tests/proxmox.sh` and `bash tests/upgrade.sh`. For release maintenance bump VERSION, commit and push the payload, run `python3 tools/pin.py`, then review and publish the generated manifest and bootstrap together.

**Still required before promotion** — Compare keyboard navigation in a real Proxmox console and SSH session. Provision a disposable Debian 13 guest, test reboot and LAN access, exercise failure recovery and upgrade an older disposable guest with saved profiles. Do not repoint the stable command until those checks pass.
