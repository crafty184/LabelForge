# Extension build and Chrome Web Store listing

The extension has an independent version in `extension/manifest.json`. The server release and installer feeds do not change. Use Node.js 22.13+ and Python 3.12 or newer from the project root.

```bash
npm ci --prefix tools/companion --omit=optional --ignore-scripts
python3 tools/companion/site.py
python3 tools/package_companion.py
```

These commands populate the ignored `extension/vendor/` directory, generate the bundled privacy and terms pages and build two ZIPs under `private-output/companion/`.

- **Chrome Web Store** — upload only the ZIP ending in `-store.zip`. Network servers and remote PDF requests require HTTPS. Same-computer HTTP works at localhost and 127.0.0.1.
- **Self-hosted** — the ZIP without the suffix also supports a private HTTP server on the LAN. Publish it as a [separate release](#publish-an-extension-release).

The Chrome Web Store needs a public privacy policy URL. Use `https://github.com/crafty184/LabelForge/blob/main/docs/extension/privacy.md`, and `https://github.com/crafty184/LabelForge/blob/main/docs/terms.md` where terms are requested. No website is required.

The packager includes only named runtime files and the license, checks JavaScript syntax and verifies the ZIP. The manifest is at its root. Keep test overrides, screenshots and private files outside the ZIP.

For automated tests, install the app's Python requirements and Playwright for Node with Chromium. Run `python3 tests/browser.py --companion`. The test uses synthetic labels, a disposable server and fresh profiles. It checks initial permissions before pre-granting the two test sites in a temporary copy. Set `STORE_SCREENSHOT` to an absolute PNG output path to also create a synthetic preview and a sibling `tile.png`.

Before submission, load the extracted ZIP in Chrome. Check optional permission prompts, real Amazon image orientation, the toolbar screenshot fallback, server confirmation, clearing and one physical print. Test denial and revocation. Verify the public privacy page opens while signed out.

## Publish an extension release

The extension and the server are released separately in this repository. Server tags look like `v0.7.3` and extension tags like `extension-v0.8.5`. Versions up to 0.8.4 were called LabelForge Companion and used `companion-v` tags. File and folder names in the source still say companion. Never attach the extension to a server release.

1. Update the version in `extension/manifest.json`, add a matching heading at the top of `extension/CHANGELOG.md` and update the version and both download links in the [install guide](README.md). The packager stops if these differ.
2. Build and test both ZIPs, then push to `main`.
3. Create a GitHub release at that commit with the tag `extension-v` plus the version. Use the changelog entry as the notes and attach the ZIP without `-store`.
4. For the release label, choose **None**, not **Latest** or **Pre-release**, so that the server release stays the latest.

## Listing text

**LabelForge: 4 × 6 Label Printer**

```text
Print shipping labels at 4 × 6 inches without screenshots, scissors or wasted paper.

Return labels often arrive on a full letter-size page, sideways, next to instructions you don't need. LabelForge finds the label, turns it upright and gets it ready for your thermal printer.

It works on its own. There is no account to create and nothing else to install.

WHAT YOU CAN DO
• Open a PDF or image and let LabelForge find the label
• Click the toolbar icon on an Amazon return label to open it directly
• Select a label on any other web page
• Right-click a label image or PDF link to open it
• Crop, rotate and check the result before you print
• See whether the barcodes in the image are readable
• Print at 4 × 6 inches or download a PDF

PRIVATE BY DESIGN
Labels contain names and addresses, so LabelForge finds, crops and checks them on your own computer. There are no ads, no tracking and no LabelForge cloud. Labels are not saved, and disappear when you close the tab.

OPTIONAL: CONNECT YOUR OWN SERVER
If you run LabelForge Server, the free web app, you can connect it to save labels to your history or get help with labels that are hard to find. Most people don't need this. Nothing is sent to your server unless you choose it.

GOOD TO KNOW
• Always check the preview before printing. The barcode check looks at the image and can't confirm that a shipment is valid.
• LabelForge prints labels you already have. It doesn't sell postage or create shipments.
• Automatic Amazon detection works on Amazon.com.

LabelForge is open source. It is an independent project with no affiliation with Amazon or any other retailer or carrier.
```

## Dashboard notes

- **Single purpose** — prepare shipping labels for 4 × 6 printing.
- **activeTab** gives temporary access to the invoked tab for label detection and visible-area capture.
- **scripting** reads the original image and provides the optional return-page button.
- **contextMenus** adds actions on images and direct PDF links.
- **storage** keeps the selected server and API key in session storage by default, with explicit opt-in local persistence and no Chrome sync.
- **Optional site access** covers www.amazon.com for the return-page button. The optional HTTP and HTTPS patterns support user-selected servers and temporary access to a site when the user loads an original PDF. The extension requests access for the chosen server and supports plain HTTP only on loopback in the store ZIP. No host permissions are required on installation.
- **Remote code** — all extension code ships in the ZIP. Direct API requests return data only.
- **Privacy** — disclose website content and identifying information in labels and API authentication information, and review other applicable dashboard categories for user-selected documents. Use the [privacy policy](privacy.md) after it is publicly accessible. Describe the optional transfer and saving to a user-operated server.
- **Assets** — use `extension/128.png`, the synthetic 1280 × 800 preview and the 440 × 280 promotional tile.
- **Reviewer instructions** — use the toolbar on a page with a visible sample label, choose **Select area on this page** if preview does not open automatically, rotate and open the print dialog. No sign-in or server is needed for that flow. For server testing, follow the [installation guide](../getting-started.md) and [connection instructions](README.md). Never provide private server details.

Read the [security review](review.md) before submission. Review Google's [store images](https://developer.chrome.com/docs/webstore/images) and [privacy disclosures](https://developer.chrome.com/docs/webstore/cws-dashboard-privacy) before publishing.
