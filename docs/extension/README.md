# LabelForge Companion for Chrome

Turn a visible label into a 4 × 6″ print without downloading a shipping document. The Chrome extension runs independently of the web app. **LabelForge 0.6.0** is optional for image printing and required for PDF parsing.

## Install from source

1. Use desktop Chrome 116 or newer. Download and extract the companion ZIP or check out this repository.
2. Open `chrome://extensions`, enable Developer mode, click **Load unpacked** and select the folder containing `manifest.json` (the `extension` directory in the repository). Keep that folder in place.
3. Pin **LabelForge Companion** using Chrome’s Extensions menu. To configure it, right-click the icon and choose **Options**.

## Print a return

1. On a return page, click the toolbar icon or press **Alt + Shift + L** (Option + Shift + L on Mac). Change conflicts in `chrome://extensions/shortcuts`.
2. On supported Amazon.com returns, the extension selects the image named **Return Mailing Label** and skips the authorization slip. For an inline **Print 4 × 6 with LabelForge** button, enable Amazon access in Options and reload the return page. Use the toolbar if the button is unavailable.
3. On other sites the extension looks for a single clearly named label image. Otherwise, it shows the visible tab area. Drag around just the shipping label. Include the white space around the barcodes. If the label is cut off, return to the original tab, adjust zoom and capture again.
4. Review the upright preview. Use **Rotate 90°**, **Crop** or **Reset** as needed. A landscape image gets an initial quarter turn. It can still be upside down. Low resolution or a blurry barcode warrants a better source.
5. Click **Print 4 × 6″**. Select the thermal printer, actual size, 4 × 6″ paper and no margins. Disable headers and footers. **Download PDF** explicitly saves a copy.

## Optional server parsing

In Options enter your own local HTTP origin, for example `http://127.0.0.1:8174` for a server on this computer. For a separate server, use its private IPv4 address and port. Click **Save address and allow**. Sign in to the web app separately if needed. Use a trusted network because HTTP is unencrypted.

- For an image, **Parse with LabelForge** sends the displayed crop as a fresh single-page PDF after confirmation. The result replaces the preview. Local printing and cropping need no server.
- For PDFs, choose **Load original PDF** on supported direct .pdf tabs or **Choose PDF or image** for a local file. The original download uses no cookies and can fail on sign-in pages. Select the visible label instead if needed.
- Confirm only if you intend to send the entire selected PDF, including unrelated pages. The limit is 20 MiB and 50 pages. A temporary background tab opens your configured app and closes after parsing. The extension shows one detected shipping label. Use the web app for batches or manual PDF selection.
- **Clear preview**, close the tab or let it time out after five minutes of inactivity. Disconnect in Options to forget the server address and revoke its permission. Disable the Amazon button separately and reload open pages.

[Privacy policy](privacy.md) · [Build and store submission](publishing.md) · [LabelForge](../../README.md)
