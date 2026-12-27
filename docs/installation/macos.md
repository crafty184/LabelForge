# macOS

Open **Terminal** on your Mac. Run the following command as the user who will print, **without sudo**. The installer supports Apple Silicon and Intel. We tested the full installation on Apple Silicon and verified package availability for Intel.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

The installer looks for Python 3.13 or 3.12 under Homebrew or /usr/local. If necessary, it downloads a checksum-pinned uv executable to temporary storage to provision private Python 3.13. It does not install Homebrew, modify shell profiles or replace system Python.

After the installer verifies a synthetic label, your browser opens [LabelForge](http://127.0.0.1:8174/). Closing the tab does not stop the login service. The service runs while your user is signed in, including after your next login. For availability with nobody logged in, use Debian.

## Check the installation

When the browser opens, [try a label](../usage/printing.md). To see the running version and address at any time, run this in Terminal.

```sh
~/.local/bin/labelforge status
```

### Optional shortcut

If `labelforge status` already works, skip this step. Otherwise add this line to your shell profile (usually `~/.zprofile`) and reopen Terminal for the short form.

```sh
export PATH="$HOME/.local/bin:$PATH"
```

## Change access or update

- Run `~/.local/bin/labelforge configure` to change the port or opt into the detected private LAN. HTTP access is shared with the entire chosen subnet without a login. Decline LAN access to return to local-only mode. VPN connections may obscure your usual network. Verify the address before confirming.
- Run `~/.local/bin/labelforge update` to install a newer release. If your Python installation changes, retain the interpreter used to create the environment until you have a working replacement.
- Data and logs live under `~/Library/Application Support/LabelForge`. The user LaunchAgent is `~/Library/LaunchAgents/com.github.crafty184.labelforge.plist`.
- PDFs are read in a separate process with a time limit. It cannot open files, use the network or start programs. The memory limit used on Linux does not apply.
- Intel Macs use PyMuPDF 1.28.2, the last version that supports them. It does not get later security fixes, so open only PDFs you trust.

[All commands](../administration/management.md) · [Backup and restore](../administration/backup-restore.md) · [Troubleshooting](../troubleshooting.md)
