# LabelForge Companion privacy policy

Effective December 26, 2026 for version 0.7.0.

LabelForge Companion prepares shipping labels for printing. Labels and screenshots can contain names, addresses, tracking numbers, barcodes and other personal information. The extension has no developer-operated backend, advertising, analytics, telemetry or data sales.

## What the extension reads

When you invoke the toolbar action or shortcut, the extension reads the active tab address and checks visible image elements for a shipping label. If direct extraction fails, it captures the visible tab area in memory, which can include other information. Select the desired region before printing or sending. With optional Amazon.com access, a script checks return label pages to offer a button. Extraction through that button requires a click.

You may choose a PDF or image file. **Load original PDF** makes a new request to the displayed PDF address without cookies. The original website may log that request.

## What leaves the browser

**Parse with LabelForge** asks for confirmation before sending the displayed image as a PDF or the entire chosen PDF to your configured local server. The extension sends no source page URL, Amazon session cookies, page text or file name as separate fields. The chosen file itself can contain metadata or additional pages. The local app may use its own sign-in cookie. HTTP is unencrypted. Use only a trusted server and network.

The companion uses the LabelForge parsing endpoint and never requests label archiving or saving corrections. Your server may use existing layout profiles. Its operator controls server logs, software, backups and any network intermediaries. No label data is sent to the extension publisher.

## Storage and choices

By default the extension writes no labels, captures, PDF files, source URLs or job history to persistent storage. The preview and original capture for Reset stay in memory until cleared, replaced or closed. Preview timeout is five minutes of inactivity, subject to browser timer suspension. Unclaimed capture handoffs expire after 30 seconds or when the worker stops.

The extension saves a local server address only when you explicitly choose to save one. Chrome remembers optional permissions and the Amazon button registration. Use Options to disconnect or disable these features. The extension does not use Chrome sync storage.

**Download PDF** creates a file you control. Printing passes the label to Chrome and the selected print system. Browser history, downloads, operating system caches, print queues and printer retention are outside the extension's control.

For questions, contact the maintainer through [LabelForge on GitHub](https://github.com/crafty184/LabelForge/issues). Never post real labels, screenshots, private URLs or credentials.
