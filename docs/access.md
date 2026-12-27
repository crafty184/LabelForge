# Control access to LabelForge

## Choose the initial access

| Installation | Default | Change it |
| --- | --- | --- |
| [Mac](installation/macos.md) | This Mac only | Run `~/.local/bin/labelforge configure` in Terminal. |
| [Standalone Debian](installation/debian.md) | This machine only | Choose the private subnet during setup or run `labelforge configure` as root. |
| [Proxmox](installation.md) | The container’s connected private subnet | Choose **Advanced Install** for selected device IPs or disabled remote access. Reserve selected addresses in DHCP. |

Default Install, User Defaults and App Defaults in Proxmox all allow the connected subnet. Advanced Install asks each time. Device lists are never saved in host defaults.

LAN access uses unencrypted HTTP without a login. Anyone allowed to connect can change preferences and read retained labels. Use a trusted network and never expose the service to the public internet.

## Extension API

The [processing API](extension/api.md) is disabled by default. Anyone with web app access can manage keys. Restrict the web interface before enabling the API on a shared network. A key authenticates requests without encrypting traffic.

## Advanced access on Debian

The rest of this guide applies to Debian, including Proxmox guests. Run commands as root on the Debian system. [Manage allowed addresses and sessions](#access-and-recovery) or [use an existing HTTPS proxy](#existing-https-proxy). For standalone Debian, the advanced HTTP policy uses the address and network already in `/etc/labelforge.conf`. A loopback-only configuration needs a LAN bind address before remote devices can connect.

For optional HTTPS, start with remote access disabled. Caddy handles certificates. Public certificate issuance needs internet access. For offline operation, use the [internal CA option](#internal-ca-alternative).

## Local Caddy with a Porkbun domain

1. Reserve the guest address. In your home DNS resolver, point a name such as `labels.example.org` to the guest's private IPv4 address. Use a domain you control. A hosts file entry on one computer also works. Verify the name resolves privately on that computer. Check that public DNS has no address, wildcard or forwarding rule routing this name to your home. A public certificate can disclose the hostname in certificate transparency logs.
2. In the guest's root console run `labelforge-access configure`. Choose `caddy`, enter that exact hostname without a scheme or port, select `password`, and enter the IPv4 addresses or private CIDRs allowed to reach the login. Separate entries with commas without spaces. Choose the remember period, username and a unique password of 15–256 characters. Review and confirm. This binds LabelForge to loopback. The web UI stays unavailable until Caddy is ready.
3. Confirm Porkbun serves the domain's authoritative DNS. Enable API access only for the domain you plan to use. Create a dedicated domain-restricted key with DNS management permission and no purchases. See [Porkbun's API instructions](https://kb.porkbun.com/article/307-getting-started-porkbun-api). Caddy uses a temporary public TXT record for [DNS-01 validation](https://letsencrypt.org/docs/challenge-types/#dns-01-challenge). No inbound internet port is needed.
4. Use a dedicated Caddy service in the guest. Install a [Caddy build](https://caddyserver.com/download) for Linux amd64 with [dns.providers.porkbun](https://github.com/caddy-dns/porkbun). Follow the [custom package instructions](https://caddyserver.com/docs/build#package-support-files-for-custom-builds-for-debianubunturaspbian) to retain systemd integration. Check `/usr/bin/caddy list-modules | grep -Fx dns.providers.porkbun` before continuing. Keep the custom build updated.
5. Create a root-only file `/etc/caddy/porkbun.env` with mode 0600 using a local editor. Set `PORKBUN_API_KEY` and `PORKBUN_API_SECRET_KEY` each on its own line as NAME=value. Keep both out of chat, shell history, LabelForge, Git and unprotected backups. Use `systemctl edit caddy` to add this drop-in. It replaces the [startup command](https://github.com/caddyserver/dist/blob/master/init/caddy.service) so that the service does not dump the environment to the journal.

```ini
[Service]
EnvironmentFile=/etc/caddy/porkbun.env
ExecStart=
ExecStart=/usr/bin/caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
```

6. Generate and inspect the configuration. These commands assume a dedicated guest with the default Caddy service. Stop if the file already serves other sites. The generated configuration disables Caddy's admin API, so use restart for changes. The adapter check verifies syntax. Actual issuance happens at startup.

```sh
labelforge-access caddyfile porkbun > /root/LabelForge.Caddyfile
caddy adapt --adapter caddyfile --config /root/LabelForge.Caddyfile >/dev/null
cat /root/LabelForge.Caddyfile
```

After a successful check and review, preserve the packaged file before replacing it.

```sh
cp -an /etc/caddy/Caddyfile /etc/caddy/Caddyfile.original
install -m 644 /root/LabelForge.Caddyfile /etc/caddy/Caddyfile
systemctl daemon-reload
systemctl enable caddy
systemctl restart caddy
systemctl status caddy labelforge
```

7. Allow TCP 443 only from trusted LAN clients. Open the HTTPS hostname from an allowed device. Verify a valid certificate, sign in, then sign out. Confirm a private browser window requires login and that the guest's LAN port 8174 is unreachable. Try a synthetic PDF before real returns. If issuance fails, inspect Caddy's journal locally and check DNS propagation, API permissions, local DNS overrides and outbound connectivity. Never bypass a certificate warning.

### Internal CA alternative

Follow steps 1 and 2 using a private name such as `labels.home.arpa`. Install standard Caddy in the dedicated guest. Skip all Porkbun and API steps. Use `labelforge-access caddyfile internal` in step 6. Securely transfer and trust only the [local CA public certificate](https://caddyserver.com/docs/automatic-https#local-https) on each client. Protect the CA private key. Proceed with the checks above.

## Access and recovery

**Settings → Security** shows the connection type, current client IP, known server names, permitted subnets and count of individual addresses. Individual device addresses, proxy lists and credentials stay out of this panel. Policy changes require local administrative access. If the console asks for a Debian password, see [guest login](installation.md#console-and-guest-password).

Run these commands as root inside the guest. They do not require the web password.

| Command | Effect |
| --- | --- |
| `labelforge-access status` | Show policy without the password verifier. |
| `labelforge-access configure` | Replace the policy after confirmation. For HTTP enter exact IPs, `network` or `locked`. Reconfigure Caddy separately when changing hostnames. |
| `labelforge-access password` | Reset the account and revoke active LabelForge sessions. |
| `labelforge-access revoke` | Restart LabelForge to clear all in-memory sessions. External sessions are managed at the proxy. |

For HTTPS, `password` prompts all clients, `mixed` skips login for specific allowed IPs, and `devices` or `network` grant access by address alone. A bypass remains active after sign-out. There is one shared workspace. Ordinary sessions expire after 30 minutes without a server request or 12 hours total. Remembered sessions have a fixed lifetime of 14 days by default, configurable from 0 (disabled) to 30 days. Restarting clears both. Already downloaded or displayed data can survive session expiry. Sign out before leaving a shared computer.

Password verifiers use salted scrypt. Cookies are Secure, HttpOnly and SameSite Strict. The service limits attempts to five per source and 30 overall in five minutes, with one password verification at a time. Login events include client IPs in the service journal. No passwords, session tokens or documents are included in those messages.

Advanced administrators can edit `/etc/labelforge-access.json` as root, preserving root:labelforge ownership and mode 0640. The hosts array takes exact lowercase authorities, including nonstandard ports. Client entries are private IPv4 addresses or CIDRs. The idle_minutes limit accepts 1–720. Restart labelforge after edits. A missing or invalid configured policy prevents startup. Use the console to reconfigure. Keep LF_ACCESS in the service environment. Existing installations without this setting keep their prior Host and network restrictions until explicitly enrolled.

## Existing HTTPS proxy

Choose `proxy` only for an administrator-controlled TLS terminator. Restrict backend traffic to the configured proxy IPs using a firewall and protect the HTTP hop with an isolated network or encrypted tunnel. Preserve the browser Host and Origin. Strip all incoming X-LF-* headers and overwrite X-LF-HTTPS with `yes` and X-LF-Client with one verified client IPv4 address. Standard forwarding headers do not authorize requests. Disable request spooling, caching and sensitive logs.

Only choose `external` if the proxy authenticates and authorizes every route, including API calls. It must set X-LF-User from authenticated identity and reject anonymous requests. LabelForge checks for a nonempty assertion and trusts the proxy's authorization decision. Any user the proxy permits gets full access. Check direct requests and spoofed headers are denied before uploading documents.
