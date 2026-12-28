# Extension security and privacy review

Last updated December 27, 2026 for extension version 0.8.5. This is a maintainer review with automated scans and synthetic tests. The Chrome Web Store has accepted the extension. Independent human review remains outstanding.

## Decisions

- **Processing stays local by default.** PDF.js renders one page at a time from bytes. The viewer does not run embedded PDF scripts. ZXing runs in a short-lived worker and returns locations, angles and possible carrier names. The UI never displays decoded strings. These operations do not require a connection to LabelForge.
- **Capture is user-initiated.** The toolbar temporarily reads the current tab. The right-click menu uses the selected element or link. Only Amazon.com offers an optional persistent content script and its match pattern is restricted to return label pages. A full screenshot can include unrelated content. Sending or printing it requires selecting a region first.
- **Server access is optional.** No host grants are installed by default. The extension rejects wildcard server names, follows no redirects, omits cookies and requires confirmation for transfers. A whole PDF has a separate action from sending the visible crop. The self-hosted build allows private LAN HTTP. A malicious or compromised LAN can observe or change this traffic. Use HTTPS on shared networks.
- **Store distribution.** The store package restricts HTTP to localhost and 127.0.0.1 in both permissions and connection policy. It does not depend on an exemption for user-selected LAN servers. Review [Google’s user data guidance](https://developer.chrome.com/docs/webstore/program-policies/user-data-faq) before submission.
- **Bundled code.** JavaScript, workers, codecs, fonts and WebAssembly are packaged locally. The build removes the reader’s CDN fallback. Script execution is restricted to packaged scripts with the WebAssembly exception. See [remote code requirements](https://developer.chrome.com/docs/extensions/develop/migrate/remote-hosted-code) and [extension CSP](https://developer.chrome.com/docs/extensions/reference/manifest/content-security-policy).
- **Retention.** The extension uses volatile session storage unless persistent credentials are explicitly selected. The server stores a key digest and device metadata. A saved extension key is accessible to someone with control of the Chrome profile. Revoke it if a device is lost. Do not include captured documents or keys in issue reports.

## Changes since 0.8.0

- **Setup runs in an extension tab.** The typed server address is held in session storage until connecting or disconnecting. The key field is never stored before connecting.
- **Load original PDF requests one site.** The grant follows a click, and newly granted access is removed after the request. Access that already existed is kept.

- **Save to LabelForge Server adds to server history.** It sends the displayed label after a click, and only if the server reports that history is on. A device key can add labels but not list, read or delete them. A leaked key could fill the history, which is capped at 500 labels and 200 MB. Revoke it and clear history if that happens. The server checks that the image data matches its stated size.
- **No idle timeout.** The five-minute clear was removed because it surprised people reviewing a label. A label stays in an open tab until it is cleared or closed.

## Checks and remaining risks

The test suite exercises an empty profile, offline PDF extraction with network monitoring, synthetic screenshot selection, barcode readability and direction, carrier hints, retailer matching, session and local storage choices, revocation, history isolation and printed page size. Browser integration uses test-only host grants after verifying the stock manifest. Simulated retail pages cannot prove live site compatibility. Check real Chrome prompts, context menus, a physical label and HTTPS through an actual proxy before publishing.

The npm lockfile pins both readers. Recheck with `npm audit --prefix tools/companion --omit=optional`. The initial npm audit reported no known vulnerabilities. A Bandit scan of the Python service, worker, access controls and installer reported no medium or high findings. The existing Python dependency review still reports the [Pillow advisory](../../SECURITY.md). These checks do not cover every native codec, every PDF or downstream handling by Chrome, the operating system and printers. Open only trusted documents.

Verify the [privacy policy](privacy.md) is current at its public URL. Check the permission explanations and data disclosures against the exact ZIP uploaded, especially website content, personal information and credentials. No compliance certification is implied.
