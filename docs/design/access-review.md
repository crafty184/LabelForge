# LabelForge access review

> Historical design notes. For current behavior, see the [user guide](../usage.md) and [installation guide](../installer-pilot.md).


**Pilot decision** — Offer explicit client restrictions and optional HTTPS login or proxy authentication. Existing guests keep their access model until the administrator opts in. See [configuration and recovery](../access.md).

## Recommendation for a single-user home installation

Keep the fast upload → preview → print workflow. Keep exact Host and Origin checks. If an authenticated HTTPS proxy is already deployed, use it for the entire application and restrict the backend to that proxy. Otherwise, for a home installation with history off, consider restricting access to the owner's reserved device addresses in the firewall. That is a device-level convenience choice, with no individual login or encryption on plain HTTP. For saved returns or shared networks, prefer authenticated HTTPS. Do not enable a blanket password bypass for an entire private subnet.

### Four different controls

| Question | Control | Implication |
| --- | --- | --- |
| Which address did the browser use for LabelForge? | Allowed hosts and origins | Reject unexpected server names and cross-site writes. Adding a hostname gives no proof of who made a request. |
| Where did the connection come from? | Client IP or subnet rules | Useful for a small set of reserved addresses. DHCP changes, NAT, shared devices and proxying can make an IP a poor identity. |
| Who may use the application? | Login, proxy session or device identity | A remembered login can protect every route without asking on every label. |
| Can someone on the network read the label in transit? | Trusted HTTPS | Protects addresses, tracking numbers and login credentials on the wire. [OWASP TLS guidance](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) |

Today LabelForge binds to one address, accepts a configured client network and compares the request Host to the configured origin. POST requests must also present the same origin and a custom header. These are useful browser protections. **Any allowed network client can still access the APIs, change settings, enable history and retrieve or delete saved labels.** History starts off. A user who enables it could cause another user's future downloads to be saved. An origin or a custom header is not a credential.

## What other applications actually do

| Application | Observed behavior | Lesson for LabelForge |
| --- | --- | --- |
| [Bazarr](https://wiki.bazarr.media/Additional-Configuration/Settings/) | Allowed Hosts lists the names the server accepts. It addresses unexpected hostnames and DNS rebinding. | Keep exact names. If aliases are added, pair each with its allowed scheme and port. Check the request's own origin. Never infer the client from the Host header. |
| [Sonarr](https://wiki.servarr.com/sonarr/settings), [Radarr](https://wiki.servarr.com/radarr/settings), [Prowlarr](https://wiki.servarr.com/prowlarr/settings) | Login policy can allow local requests to bypass authentication. Their guides call out proxy trust and forwarded-client addresses. | Reuse the distinction between local clients and authenticated users. Avoid assuming that every private address or forwarded address is trustworthy. |
| [Paperless-ngx](https://docs.paperless-ngx.com/configuration/) | Host validation, automatic login, regular user login and proxy identity are separate controls. Trusted header login has a separate API option. Its [Proxmox installer](https://github.com/community-scripts/ProxmoxVE/blob/980d5fbc0b983d7f491fca1ce223da82eea0110c/install/paperless-ngx-install.sh) provisions an admin account. | Treat shipping documents as private. Cover every API route and keep any automatic access explicit. Do not reuse a database credential as a web password. |
| [Homepage](https://gethomepage.dev/installation/) | The [installer](https://github.com/community-scripts/ProxmoxVE/blob/980d5fbc0b983d7f491fca1ce223da82eea0110c/install/homepage-install.sh) lists loopback and guest addresses. Homepage documents a separate role for proxy protection. | This is closest to a low-friction LAN utility. Keep the backend private even when adding a reverse proxy. |
| [Immich](https://docs.immich.app/administration/user-management/) | The first registered account becomes administrator. | If local accounts are chosen, use console-based setup or a one-time enrollment secret. Avoid an unclaimed administrator slot on a reachable LAN. |
| [Mealie installer](https://github.com/community-scripts/ProxmoxVE/blob/980d5fbc0b983d7f491fca1ce223da82eea0110c/install/mealie-install.sh) | Documents optional proxy authentication and a separate proxy secret. | A distinct trust boundary matters. LabelForge needs only an access decision at the proxy, without accepting identity headers. |

### Catalog-wide check and limits

I reviewed a frozen [ProxmoxVE catalog](https://github.com/community-scripts/ProxmoxVE/tree/980d5fbc0b983d7f491fca1ce223da82eea0110c) with [a reproducible scanner](../../tools/catalog_review.py). It reads all 752 host scripts and 738 guest installers in the top-level ct and install directories. Run `python3 tools/catalog_review.py /path/to/ProxmoxVE` against that revision. It never executes third-party scripts.

| Text pattern, excluding comment lines | Host files | Guest files |
| --- | ---: | ---: |
| Allowed or trusted host/domain variables | 1 | 10 |
| Admin setup or token terms | 41 | 94 |
| Proxy or federation terms | 15 | 14 |
| Password or random secret generation | 17 | 284 |
| Allowlist or trusted network terms | 0 | 5 |

These are overlapping counts of text matches. They cannot establish whether an application requires a login. For example, the network group includes an email-domain setting and trusted proxies. The password group includes database setup. Some applications delegate access entirely to first-run setup. The review checked selected application documentation and script contents directly. It did not run every application, inspect each application's runtime code, or cover unrelated VM templates.

## Options for a decision

| Option | Daily use | Cost and residual risk |
| --- | --- | --- |
| Existing LAN model plus exact host aliases | No login | Every permitted client has full access. Aliases only improve usability. |
| Reserved client IPs, history off | No login from known devices | Requires DHCP reservations and recovery through the console if addresses change. Plain HTTP still carries label data in cleartext. |
| Authenticated HTTPS for the whole app | Existing proxy login or one password per browser session | Best fit for retained labels. Needs certificate trust and a proxy. [Caddy](https://caddyserver.com/docs/caddyfile/directives/basic_auth) can use a hashed password, or [Authelia](https://www.authelia.com/integration/proxies/introduction/) can manage sessions. [Local HTTPS](https://caddyserver.com/docs/automatic-https) requires trusting the local CA on client devices. |
| Open printing with admin-only history and settings | Printing stays immediate | Separate public and admin APIs are required. Anonymous jobs must never be archived by a global toggle. More complexity and still exposes PDF processing to other clients. |

If using a proxy, bind the backend to loopback when colocated or firewall it to the proxy on a protected network. Do not permit direct access on port 8174, trust arbitrary forwarding headers or leave APIs unprotected. Disable request spooling and sensitive logs. Keep print files ephemeral. Leave learning separately controllable, with only layout geometry and counters retained.

## Tests required before any policy change

- Verify allowed and unknown hostnames, wrong ports and mixed origins. Check direct and proxied requests, including requests with untrusted forwarding headers.
- Verify a disallowed client cannot parse a PDF, read history, change preferences or modify learned layouts. Test all routes, not just the landing page.
- Test expired sessions, logout and console recovery. Ensure anonymous jobs cannot enter history. Check that browser print and PDF download still work after login.
- Never silently broaden access during an update. Require explicit opt-in for a new login policy. Keep real return PDFs, credentials and site-specific network addresses out of public tests and logs.
