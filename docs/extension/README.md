# LabelForge for Chrome

Open a PDF, capture a shipping label or right-click an image. LabelForge checks barcodes and prepares one 4 × 6″ label at a time on your computer. **No account or server is required.**

## Install

Use desktop Chrome 140 or newer.

1. Open [LabelForge in the Chrome Web Store](https://chromewebstore.google.com/detail/labelforge-4-%C3%97-6-label-pr/gaofpfkkegaidpbnhkeanihedhhipijh) and choose **Add to Chrome**.
2. Pin **LabelForge** in Chrome’s Extensions menu. Click the icon on an ordinary page for **Print**, **Quick start** and **Settings**. On an Amazon return label, a recognized shipping label or a PDF URL, the icon opens preview directly. Use **Settings** in preview to reopen the dropdown without losing the label.

Chrome keeps it up to date. The extension is separate from LabelForge Server, the web app. It has its own version and [changelog](../../extension/CHANGELOG.md), and `labelforge update` does not change it.

### Connecting to a server over plain HTTP

The store version connects to a LabelForge server over HTTPS, or over HTTP on the same computer. If your server's address starts with `http://` and it runs on another machine, such as a default Proxmox install, use the ZIP instead. Remove the store version first so you don't have two copies.

1. Download [LabelForge for Chrome 0.8.5](https://github.com/crafty184/LabelForge/releases/download/extension-v0.8.5/LabelForge-Extension-0.8.5.zip). It is also on the [release page](https://github.com/crafty184/LabelForge/releases/tag/extension-v0.8.5). Don't use the source code downloads there, which leave out the PDF and barcode readers.
2. Extract it to a folder you'll keep. Chrome loads the extension from there each time.
3. Open `chrome://extensions`, turn on **Developer mode**, choose **Load unpacked** and select the extracted folder containing `manifest.json`.

The ZIP does not update itself. To update it, replace the files in that folder with the new version and choose the reload arrow for LabelForge in `chrome://extensions`. To run it from source, [build it first](publishing.md).

## Print a label

- **PDF or image file** — choose **Choose PDF or image**. Use **Previous page** and **Next page** for multipage returns. Look for the shipping label and skip any authorization slip for inside the package. Open unlocked files up to 20 MiB and 50 PDF pages. Complex pages may require a flattened copy.
- **Return website** — click the toolbar icon or press Alt + Shift + L (Option on Mac). The Amazon.com rule selects the mailing label and skips the separate slip. Enable the optional inline Amazon button in **Settings** and reload the page. Walmart, Target and eBay have additional image naming rules. These are best-effort matches and do not require ongoing access to those sites.
- **Right-click** — choose **Open image in LabelForge** on a label image or **Open PDF in LabelForge** on a direct .pdf link. Loading a linked original requires confirmation. Chrome may also ask for access to that site, which the extension gives up again after the request. If sign-in or site restrictions prevent loading it, choose a downloaded copy or use screen capture.
- **Screenshot** — on a regular page choose **Select area on this page** in the dropdown. Amazon return pages and PDF URLs can open screen selection automatically if the original image is unavailable. Fit the whole label on screen. If the orange outline surrounds only the label, click **Use detected area**. Otherwise drag to select the label and the white space around every barcode. A barcode inside a rectangular border is the best match.

Confirm the crop and orientation in the preview. Barcode direction can correct rotation automatically. Use **Rotate 90°**, **Crop** or **Reset** as needed. Readability refers to the image, not a physical scan or shipment validation. UPS, USPS, FedEx and DHL hints are estimates from image labels, document text or recognized barcode patterns. If a barcode is blurry or unreadable, use the original file.

Select **Print 4 × 6″**, your thermal printer, actual size and no margins. Turn off browser headers and footers. **Download PDF** explicitly saves a copy.

## Optional server parsing

Most people do not need this. Amazon labels, and any label you can outline yourself, print without a server. Connect one to save labels to your LabelForge history, or for help with labels the extension cannot find or crop. The Chrome Web Store build accepts HTTPS and same-computer HTTP. The [ZIP](#connecting-to-a-server-over-plain-http) also accepts private LAN HTTP.

1. In the LabelForge 0.7.0 or newer web app open **Settings → Security**. Click **Enable API**, enter a device name and click **Generate API key**. The server address and key stay on screen, each with a Copy button, until you click **Done** or close the page. The key cannot be shown again because only a digest is stored on the server.
2. In the toolbar dropdown choose **Settings → Connect a server**. This opens a tab that stays open while you copy from LabelForge. Paste the server address, including the port. Use `http://127.0.0.1:8174` on the same computer, a private IPv4 address on a trusted network, or your existing HTTPS address. Use an address that the server allows. HTTP sends the key and document unencrypted. For HTTPS see [server access](../access.md).
3. Paste the key, choose **Test connection** and grant Chrome access to the server if prompted. Check the reported server version and select **Connect**. The connection lasts for this browser session by default. To reuse it after restarting Chrome, explicitly select **Remember the key on this computer** before connecting. The last screen shows where to find the toolbar icon. You can then close the tab.
4. To remove a device, **Disconnect** in the extension and **Revoke** its key on the server. Disconnect clears the local connection. Revoking prevents future use of a copied key. Disabling the server API revokes every key.

### Save a label

**Save to LabelForge Server** appears in the preview once a server is connected. It adds the displayed label to **History** in the web app, where it is kept for the period you chose. If history is off, the extension tells you where to turn it on. This needs LabelForge 0.7.2 or newer. Everyone who can open the web app can see saved labels.

### Get help finding a label

The preview offers these under **Label not cropped right?** when the extension has not already found the label. They stay hidden for a label it recognized.

- **Find the label in this image** sends the displayed crop as a PNG after confirmation. Your server finds the label, crops it and turns it upright. If the result matches what you already have, the preview keeps its original pixels and says so. Otherwise the result replaces it. Local printing and cropping need no server.
- **Search the whole PDF** sends every page and any embedded metadata. Use this only if you intend to share the full document with your server. The extension shows one detected label. Use the web app for batches.
- A label that is not saved disappears when you choose **Clear preview** or close the tab. There is no timeout. Disable the Amazon button separately and reload open pages.

[API reference](api.md) · [Privacy policy](privacy.md) · [Terms](../terms.md) · [Build and store submission](publishing.md) · [LabelForge](../../README.md)
