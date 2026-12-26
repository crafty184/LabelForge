# Getting started

**Have a LabelForge web address already?** Open it on the computer connected to your printer. You can [print your first label](usage/printing.md) without installing anything else. This works from a Windows browser too.

## Choose one installation

| What you want | Start here |
| --- | --- |
| Print from a Mac without a server | [Install on your Mac](installation/macos.md). The app starts when you sign in. |
| Run the app on an existing PC, VM or container | [Install on Debian 13](installation/debian.md). The service starts at boot. |
| Create a dedicated server in Proxmox VE | [Create a Debian container](installation.md). Pick this only for a new container. |
| Run the source code for development | [Manual setup](manual.md#start-locally) |

Each guide includes its own setup steps. There is no second installer to run. Windows, Ubuntu, Docker and Raspberry Pi have no native installer in this release.

## Before you start

- Check that you can print a normal 4 × 6″ PDF from the computer you’ll use. Install the printer driver there.
- Setup uses Bash, curl and internet access. [Review the script](../install.sh) before running it. It downloads code from GitHub and verifies application files against a manifest from the same repository. The manifest has no independent signature.
- Decide who should have access. Local mode works only in a browser on the installed machine. On a trusted home network, LAN mode lets other computers use LabelForge. Anyone allowed to connect over HTTP can change settings and read enabled history.

## After setup

Use the exact address the installer displays. A local address starting with `127.0.0.1` always points to the computer running the browser. If the app lives on a different computer, use the server’s LAN address instead.

[Print a label](usage/printing.md) · [Learn the controls](usage.md) · [Solve a connection problem](troubleshooting.md)
