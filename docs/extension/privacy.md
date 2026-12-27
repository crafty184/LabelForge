# LabelForge privacy policy

December 27, 2026 · LabelForge for Chrome 0.8.5 and LabelForge Server 0.7.3

This policy covers the LabelForge extension for Chrome and LabelForge Server, the web app that you run yourself. Both prepare shipping labels for printing. A document or screenshot may contain names, addresses, order details, barcodes and tracking numbers. The maintainer operates no server for LabelForge and receives none of your labels, keys or usage data. There are no analytics, advertising, telemetry or data sales.

## What stays in Chrome

Invoking the toolbar or shortcut reads the active tab address and checks visible image elements for a shipping label. On Amazon return label pages and PDF URLs, a failed extraction can automatically open screen selection. On other ordinary pages, choose screen selection in the dropdown. Screen selection captures the entire visible area of the tab in memory, including unrelated content. Confirm a suggested area or drag a selection before printing or sending a screenshot. The right-click menu uses the selected image or PDF link. Optional Amazon.com access lets a script display a button on return pages. Extraction through that button requires a click.

You can open a local PDF or image. PDF rendering, crop detection, barcode reading, rotation and carrier hints run on this device. Decoded barcode contents are processed temporarily. They are not written to history or sent separately to a server.

## What leaves Chrome

**Load original PDF** asks before requesting a document from its website. If needed, Chrome first asks you to allow access to that site. The extension removes newly granted access after the request. The request includes the document URL and omits cookies and referrer information. The source website may log that request.

**Test connection** and **Connect** send your device API key to the server you choose. **Find the label in this image** sends only the displayed label as a PNG after confirmation. **Search the whole PDF** requires separate confirmation and sends the full original file, including other pages and embedded metadata. **Save to LabelForge Server** sends the displayed label to that server when you click it. It first asks the server whether history is on, and sends no label if it is off. The device API key accompanies each of these requests. No original website URL, website cookies or filename is attached separately. Redirects are rejected.

Use a trusted server. The store build requires HTTPS for network servers. The self-hosted build also allows private LAN HTTP, which exposes the key and contents in transit. Both support local HTTP on this computer. Nothing is saved to history unless you click **Save to LabelForge Server**. The extension never changes learned layouts. The server may apply existing layout profiles. Its operator controls server software, logs and backups.

## Storage and your choices

The extension keeps captures and the original document for resetting and page selection in memory. Clear the preview, replace the document or close the tab to release them. There is no idle timeout, so close the tab on a shared computer. Unclaimed handoffs expire after 30 seconds. The extension writes no label, tracking number, source URL or job history to persistent storage.

By default the server address, including one you have started typing, and key use session storage until Chrome restarts or the extension reloads. **Remember the key on this computer** stores them in the local Chrome profile until disconnected or uninstalled. This storage is not an encrypted password vault. Chrome remembers permission choices and optional script registration. The extension does not use sync storage.

Disconnect under Settings → Manage connection in the toolbar dropdown to clear credentials. Disable the Amazon button separately. Revoke the device key in the server’s Security settings to remove its record, which contains a key digest, device name, creation time and last use time.

**Download PDF** saves a file you control. Printing passes the label to Chrome and the selected print system. Browser history, operating system caches, print queues and printer retention are outside the extension’s control.

## The web app and your server

Documents you open in the web app go only to the LabelForge server you are using. It processes each one temporarily and does not keep the original. If history is on, finished labels are stored on that server for 7, 30 or 90 days, including any you save from the extension. History is off by default. Everyone who can open that web app can view, print or delete saved labels. Learned layouts store crop positions, not label contents.

If someone else runs the server, they control its settings, logs and backups. The web app contacts GitHub only when you choose **Check for updates** or open a link.

## Limited use

The use of information received through Chrome extension permissions adheres to the [Chrome Web Store User Data Policy](https://developer.chrome.com/docs/webstore/program-policies/user-data-faq), including the Limited Use requirements. Information is used only to prepare, print and save the labels you choose. It is never sold, used for advertising or credit decisions, or read by the maintainer.

## Changes

The date at the top shows the latest version. Earlier versions stay in the [project history](https://github.com/crafty184/LabelForge/commits/main/docs/extension/privacy.md).

## Contact

Contact the maintainer through [LabelForge on GitHub](https://github.com/crafty184/LabelForge/issues). Never post a real label, screenshot, private URL or credential.
