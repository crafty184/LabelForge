# macOS

Use Terminal in your signed-in desktop session. Apple Silicon and Intel are supported by the installer. The release was exercised on Apple Silicon. Intel wheel availability was checked separately.

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/crafty184/LabelForge/main/install.sh)"
```

Do not use sudo. The installer looks for Python 3.13 or 3.12 under Homebrew or /usr/local. If necessary, it downloads a checksum-pinned uv executable to temporary storage to provision private Python 3.13. It does not install Homebrew, modify shell profiles or replace system Python.

After the installer verifies a synthetic label, your browser opens [LabelForge](http://127.0.0.1:8174/). Closing the tab does not stop the login service. The service runs while your user is signed in, including after your next login. For availability with nobody logged in, use Debian.

## Terminal commands

Use `~/.local/bin/labelforge status`. If that directory is already in your PATH, use `labelforge status`. Otherwise add this line to your shell profile (usually `~/.zprofile`) and reopen Terminal for the short form.

```sh
export PATH="$HOME/.local/bin:$PATH"
```

- Run `labelforge configure` to change the port or opt into the detected private LAN. HTTP access is shared with the entire chosen subnet without a login. Decline LAN access to return to local-only mode. VPN connections may obscure your usual network. Verify the address before confirming.
- Run `labelforge update` to install a newer release. If your Python installation changes, retain the interpreter used to create the environment until you have a working replacement.
- Data and logs live under `~/Library/Application Support/LabelForge`. The user LaunchAgent is `~/Library/LaunchAgents/com.github.crafty184.labelforge.plist`.
- macOS uses a separate worker process with time limits. Linux-only seccomp and address-space restrictions do not apply. Use trusted PDFs.

[All commands](../administration/management.md) · [Backup and restore](../administration/backup-restore.md) · [Troubleshooting](../troubleshooting.md)
