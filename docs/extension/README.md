# LabelForge Companion for Chrome

Turn a visible label into a 4 × 6″ print without downloading a shipping document. The Chrome extension runs independently of the web app. **LabelForge 0.7.0 or later** is optional for image printing and required for PDF parsing.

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

1. In the LabelForge web app open **Settings → Security**. Click **Enable API**, enter a device name and click **Generate API key**. Copy the key now. It disappears when you close the panel or after two minutes. Only a digest is stored on the server.
2. In Companion **Options**, enter the complete server address, including the scheme and port. Use `http://127.0.0.1:8174` on the same computer, a private IPv4 address on a trusted network, or your existing HTTPS address. Use an address that the server allows. HTTP sends the key and document unencrypted. For HTTPS see [server access](../access.md).
3. Paste the key, choose **Test connection** and grant Chrome access to the server if prompted. Check the reported server version and select **Connect**. The connection lasts for this browser session by default. To reuse it after restarting Chrome, explicitly select **Remember the key on this computer** before connecting.
4. To remove a device, **Disconnect** in the extension and **Revoke** its key on the server. Disconnect clears the local connection. Revoking prevents future use of a copied key. Disabling the server API revokes every key.

### Send a label

- For an image, **Parse with LabelForge** sends the displayed crop as a PNG after confirmation. The result replaces the preview. Local printing and cropping need no server.
- For PDFs, choose **Load original PDF** on supported direct .pdf tabs or **Choose PDF or image** for a local file. The original download uses no cookies and can fail on sign-in pages. Select the visible label instead if needed.
- Confirm only if you intend to send the entire selected PDF, including unrelated pages. The limit is 20 MiB and 50 pages. The extension contacts the server directly without a web session. The extension shows one detected shipping label. Use the web app for batches or manual PDF selection.
- **Clear preview**, close the tab or let it time out after five minutes of inactivity. Disable the Amazon button separately and reload open pages.

[API reference](api.md) · [Privacy policy](privacy.md) · [Build and store submission](publishing.md) · [LabelForge](../../README.md)
