# Install on Proxmox VE

Use this guide to create a **new container**. To update an existing one, open its **Console** tab and follow [Update LabelForge](administration/management.md#updates). To install inside an existing Debian guest, use the [Debian guide](installation/debian.md).

## Create the container

On an amd64 Proxmox VE node with Bash 5, Python 3 and curl, open **Shell** as root. The [universal installer](../install.sh) runs this same [Proxmox wizard](../ct/labelforge.sh). Run only one of them.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/ct/labelforge.sh)"
```

1. Review the unofficial source warning. LabelForge independently hosts this wizard and verifies a pinned [Community Scripts Core](https://github.com/community-scripts/core/tree/079776e8192b01544181d2673f008746c26c68bb) release. The command trusts GitHub and the current main branch.
2. Choose **Default Install** for an unprivileged Debian 13 container with 1 CPU, 1 GiB RAM, 4 GiB disk, DHCP on `vmbr0` and automatic startup. Anyone on its private subnet can use the app over HTTP without signing in. **Console access gives guest root access.** Limit console permissions to trusted administrators.
3. To limit access to specific devices or disable remote access, choose **Advanced Install** instead. Keep Debian 13, unprivileged mode and at least the default resources. Leave root SSH, SSH keys, devices, hooks and mount passthrough off. [Review access options](access.md).
4. Wait for the synthetic PDF check and the final service health result. Open the URL in the container notes on the computer with the printer. Reserve the guest IP in DHCP. [Print a label](usage/printing.md).

If the installer reports a failure, inspect the existing guest before retrying. The wizard may offer repair, removal or rebuild. An empty response or timeout at the failure menu keeps the guest. Check the log path shown by Core and, if present, `/root/.install-*.log` inside the guest. Keep logs private.

## Console and guest password

Default Install opens a root shell in the container’s **Console** tab. TTY and Console modes selected in Advanced Install use Debian authentication.

In the **Proxmox node shell**, run `pct list` to find the LabelForge container ID. Replace 123 below with that ID. To switch to direct shell mode, run the following and reopen the Console tab.

```bash
pct set 123 --cmode shell
```

To restore the login prompt, use `pct set 123 --cmode tty`. To open a one-time root shell without changing console mode, use the following command.

```bash
pct enter 123
```

This opens a root shell in the guest. To set or reset the guest password interactively, run `passwd root`, enter the new password twice, then run `exit`. Use `root` and that password at a Debian login prompt. This does not change the web app’s access rules. See [Proxmox container management](https://pve.proxmox.com/pve-docs/pct.1.html).

## Debian health and LXC features

Starting in 0.4.2, Default Install uses the [Core backend](https://github.com/community-scripts/core/blob/079776e8192b01544181d2673f008746c26c68bb/pve/backend.func#L775-L786) defaults of `nesting=1,keyctl=1` for unprivileged Debian 13 containers. Nesting allows additional systemd isolation operations and exposes more host procfs and sysfs information to the guest. Keyctl permits the keyctl system call. Review the [Proxmox feature descriptions](https://github.com/proxmox/pve-container/blob/master/src/PVE/LXC/Config.pm#L444-L464). No Docker setup is required.

The host waits up to 60 seconds for systemd to settle, lists failed units and checks that LabelForge is active. A failed final check leaves the guest available for inspection. Run these commands inside the guest.

```sh
systemctl is-system-running
systemctl --failed
systemctl is-active labelforge
```

Expect `running`, zero failed units and `active`. If an older guest has failed mounts, check the unit journals and the guest's Features settings in Proxmox. In one Debian 13 installation, enabling both features and starting the container again cleared failures for `dev-mqueue.mount`, `run-lock.mount` and `tmp.mount`. The individual effect of each flag was not tested. Guest updates leave the host feature settings unchanged.

## Interrupted package downloads

The wizard checks whether Debian's download account can read the resolver configuration, checks the IPv4 default route and resolves both Debian mirrors as `_apt`. It retries while DHCP and DNS settle. If the checks fail, use a second node shell, replacing CTID with the displayed container number.

```sh
pct exec CTID -- sh -c 'ip -4 route; ls -ld /etc /etc/resolv.conf; runuser -u _apt -- cat /etc/resolv.conf; runuser -u _apt -- getent ahostsv4 deb.debian.org; runuser -u _apt -- getent ahostsv4 security.debian.org'
```

On a fresh dedicated guest, if `/etc` is root-owned with mode 0700 and the download user gets permission denied, use `pct exec CTID -- chmod 0755 /etc` and repeat the checks. Never apply this recursively.

When the route and both lookups work, use the in-place retry option if the wizard offers one. If the installer is already busy, wait for completion. The creation command starts another guest. A successful lookup only confirms DNS at the time of the test.

## Troubleshooting updates

See [update and rollback instructions](administration/management.md#updates) and [connection checks](troubleshooting.md). The guest updater leaves Proxmox host settings unchanged.

## Updates, recovery and opt-in migration

For Debian installations before 0.3, the old updater omits the access controls. [Back up the guest](administration/backup-restore.md) before migrating. Transfer a reviewed source archive using the [manual installation instructions](manual.md). In the existing Debian 13 guest only, run `bash install/labelforge-install.sh` from its extracted directory. This reuses /etc/labelforge.conf and /var/lib/labelforge. It does not invoke the host wizard, create a CT or change networking. Run `labelforge-access configure` to enable the current access policy. Once enabled, rollback to software without access controls is blocked.

## Integration and validation

The [host adapter](../install/core-host.sh) runs the Core wizard. [Preparation](../install/prepare.py) verifies engine files against the [lock file](../install/core.json) and bundles the guest installer. [Catalog metadata](../json/labelforge.json) describes this independently hosted integration. See [Contributing](../CONTRIBUTING.md) for test and release procedures.
