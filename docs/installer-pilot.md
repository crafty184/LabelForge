# LabelForge · Community Scripts Core installer

Run this only to **create a new LXC** on an amd64 Proxmox VE host with Bash 5, Python 3 and curl. For updates, use the guest instructions below. Review the [bootstrap](../ct/labelforge.sh) before running it in an interactive root shell.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge.sh)"
```

## What to expect

1. The bootstrap verifies a pinned LabelForge payload and the [upstream Core engine](https://github.com/community-scripts/core/tree/079776e8192b01544181d2673f008746c26c68bb). The initial command trusts GitHub and the current main branch. For reproducible installs use a reviewed commit in the command. Expect an unofficial source warning because the project is hosted by crafty184. No upstream listing or endorsement is implied.
2. **Default Install** creates an unprivileged Debian 13 guest with 1 CPU, 1024 MiB RAM, a 4 GiB disk, DHCP, vmbr0 and boot on start. Core handles template and container storage, host checks, creation, startup, networking and failure recovery. Reserve the assigned IP in DHCP.
3. **Default, User Defaults and App Defaults allow the entire directly connected private IPv4 subnet over HTTP without login.** Every allowed client can change settings and access enabled history. For narrower access, use **Advanced Install** to select device IPs or disable remote access. Settings and saved resource choices are separate under `/etc/labelforge-installer/core`. Host defaults never save device lists.
4. The upstream wizard shows general-purpose options. Use Debian 13, unprivileged, at least the default resources, no root SSH or SSH keys, no extra devices, host hooks or mount passthrough. Unsupported selections stop before creation. Default Install inherits Core’s nesting and keyctl settings for unprivileged guests. Use a trusted private IPv4 network and leave public port forwarding off.
5. The guest runs the native Debian installer and verifies extraction, rotation and both barcodes on a synthetic two-page return. The final console and container notes show the address, initial access and maintenance commands. Use `labelforge-access configure` in the guest to change access. See [access and recovery](access.md).

Core may offer in-place repairs, removal or a rebuild on failure. Review the options carefully. An empty answer or timeout at the installation failure menu keeps the guest. Inspect the log path printed by Core and the guest's `/root/.install-*.log` if the guest adapter started. Keep logs private.

## Debian health and LXC features

Starting in 0.4.2, Default Install uses the [Core backend](https://github.com/community-scripts/core/blob/079776e8192b01544181d2673f008746c26c68bb/pve/backend.func#L775-L786) defaults of `nesting=1,keyctl=1` for unprivileged Debian 13 containers. Nesting allows additional systemd isolation operations and exposes more host procfs and sysfs information to the guest. Keyctl permits the keyctl system call. Review the [Proxmox feature descriptions](https://github.com/proxmox/pve-container/blob/master/src/PVE/LXC/Config.pm#L444-L464). No Docker setup is required.

The host waits up to 60 seconds for systemd to settle, lists failed units and checks that LabelForge is active. A failed final check leaves the guest available for inspection. Run these commands inside the guest.

```sh
systemctl is-system-running
systemctl --failed
systemctl is-active labelforge
```

Expect `running`, zero failed units and `active`. If an older guest has failed mounts, check the unit journals and the guest's Features settings in Proxmox. In one Debian 13 installation, enabling both features and starting the container again cleared failures for `dev-mqueue.mount`, `run-lock.mount` and `tmp.mount`. The individual effect of each flag was not tested. Guest updates leave the host feature settings unchanged.

## Console and guest password

Default Install uses Proxmox shell mode. Anyone with Proxmox console permission can administer the guest as root. Use the [Debian console instructions](../README.md#open-the-debian-console) if the Proxmox Console tab asks for a login. In Advanced Install, TTY and Console use Debian authentication. Shell mode grants a direct root shell to anyone with Proxmox console permission.

## Fallback

The previous standalone wizard remains pinned at [0.3.2](../ct/labelforge-0.3.2.sh). It asks you to choose access explicitly. This also creates a new container. If a previous attempt failed, inspect its CT first.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge-0.3.2.sh)"
```

## Interrupted package downloads

The wizard checks whether Debian's download account can read the resolver configuration, checks the IPv4 default route and resolves both Debian mirrors as `_apt`. It retries while DHCP and DNS settle. If the checks fail, use a second node shell, replacing CTID with the displayed container number.

```sh
pct exec CTID -- sh -c 'ip -4 route; ls -ld /etc /etc/resolv.conf; runuser -u _apt -- cat /etc/resolv.conf; runuser -u _apt -- getent ahostsv4 deb.debian.org; runuser -u _apt -- getent ahostsv4 security.debian.org'
```

On a fresh dedicated guest, if `/etc` is root-owned with mode 0700 and the download user gets permission denied, use `pct exec CTID -- chmod 0755 /etc` and repeat the checks. Never apply this recursively. Version 0.3.2 separates the wizard's private file mask from the mask used for guest creation.

When the route and both lookups work, use the in-place retry option if the wizard offers one. If the installer is already busy, wait for completion. The creation command starts another guest. A successful lookup only confirms DNS at the time of the test.

## Troubleshooting updates

- **Missing version or button** — In the Debian guest, run `cat /opt/labelforge/current/VERSION`. For 0.3 through 0.4.2, use `labelforge-update` once to get the web controls. Reload the page after an upgrade. Keep the existing container.
- **Check unavailable** — Run `labelforge-update --check` in the guest. Check the guest clock, DNS with `getent ahostsv4 raw.githubusercontent.com`, and outbound HTTPS connectivity. The web check requires curl and a valid TLS certificate. No inbound port or HTTPS configuration on your LAN is needed. Processing and printing work offline.
- **Versions differ** — The footer shows the running service version. The web check and guest command compare against the same manifest. GitHub may briefly cache an older manifest. Retry later if a release just appeared.
- **Upgrade failed** — Check `systemctl status labelforge` and `journalctl -u labelforge -n 50 --no-pager`. Confirm which version is active before using the rollback command below. Avoid sharing logs containing private information.

## Updates, recovery and opt-in migration

The 0.2 updater has a fixed file list that excludes the new access files. Use the manual migration below for that transition. Once a policy is enabled, rollback to software without access controls is blocked.

Run `labelforge-update --check` **inside the guest** to compare versions. Use `labelforge-update` to inspect and confirm a newer release. The shorter `update` alias is installed only if unused. If another command owns either name, use `/opt/labelforge/current/install/update.py`. The updater fetches the [update manifest](../install/pilot.json) over GitHub HTTPS, validates individual files against it, and runs only the guest installer. The manifest is trusted through the repository and TLS. It is not a separately signed release.

The Debian installer saves a settings database backup under /opt/labelforge/backups, stages the new environment, and restores the previous software if the health check fails. Use `labelforge-update --rollback` to return to the prior software. Database restores are separate. Back up retained labels separately if needed. If the previous version predates the updater, use the verified source bundle to install again.

For an **opt-in** migration, first back up the guest. Transfer a reviewed source archive using the [manual installation instructions](manual.md). In the existing Debian 13 guest only, run `bash install/labelforge-install.sh` from its extracted directory. This reuses /etc/labelforge.conf and /var/lib/labelforge. It does not invoke the host wizard, create a CT or change networking. Run `labelforge-access configure` in the guest to opt in.

## Integration and validation

The [host adapter](../install/core-host.sh) loads Core and calls its native start and build_container functions. The [preparation code](../install/prepare.py) checks each engine file against [the lock file](../install/core.json), then applies compatibility changes to a temporary copy. These isolate defaults and diagnostics, keep local DNS, check resolver access as _apt, enforce Debian 13, and keep failed guests on timeout. The guest adapter receives only verified application files, without a second repository checkout. Core's own connectivity checks and package downloads still require external network access during installation. Runtime PDF processing stays local.

The [application metadata](../json/labelforge.json) follows the [JSON generator](https://community-scripts.org/json-generator). This repository is independently hosted. The [upstream license](../install/upstream/LICENSE) applies to Core. The legacy standalone installer is separate from this integration.

To exercise the actual engine in the isolated tests, set LF_CORE_ARCHIVE to the tar.gz archive of the locked Core revision and LF_BASH to a Bash 5 executable, then run the Python suite in [Contributing](../CONTRIBUTING.md) on a development computer. The smoke test uses simulated answers and stops before creating a container. Also run `bash tests/proxmox.sh` and `bash tests/upgrade.sh` for legacy provisioning and guest rollback checks. To refresh the release, commit and push the payload, run `python3 tools/pin.py`, verify both downloads and publish the regenerated bootstrap and manifest together.

**Validation status** — A fresh Proxmox installation succeeded on 0.4.0. For additional release testing, run Default and Advanced on disposable Proxmox guests. Verify console and SSH navigation, storage choice, reboot, private subnet and device access, failed install recovery and upgrade with existing settings. Keep the working guest intact.
