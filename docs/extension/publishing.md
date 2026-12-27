# Companion build and Chrome Web Store listing

The extension has an independent version in `extension/manifest.json`. The server release and installer feeds do not change. Use Node.js and Python 3.12 or newer from the project root.

```bash
python3 tools/package_companion.py
```

Upload the versioned ZIP from `private-output/companion/`. The packager includes only named runtime files and the license, checks JavaScript syntax and verifies the ZIP. The manifest is at its root. Keep test overrides, screenshots and private files outside the ZIP.

For automated tests, install the app's Python requirements and Playwright for Node with Chromium. Run `python3 tests/browser.py --companion`. The test uses synthetic labels, a disposable server and fresh profiles. It checks initial permissions before pre-granting the two test sites in a temporary copy. Set `STORE_SCREENSHOT` to an absolute PNG output path to also create a synthetic preview and a sibling `tile.png`.

Before submission, load the extracted ZIP in Chrome. Check optional permission prompts, real Amazon image orientation, the toolbar screenshot fallback, server confirmation, clearing and one physical print. Test denial and revocation. Verify the public privacy page opens while signed out.

## Listing draft

**LabelForge Companion**

Prepare 4 × 6 shipping labels in Chrome. Capture an original mailing label on supported Amazon.com return pages or drag around a visible label on another site. Review the crop, rotate and print through Chrome or explicitly download a PDF.

Printing images works locally without an account. For PDF extraction and barcode checks, connect your own LabelForge 0.7.0 server using a device key. You approve each transfer. The extension keeps no label history.

Independent project. No affiliation with Amazon or any carrier.

## Dashboard notes

- **Single purpose** — prepare shipping labels for 4 × 6 printing.
- **activeTab** gives temporary access to the invoked tab for label detection and visible-area capture.
- **scripting** reads the original image, provides the optional return-page button.
- **storage** keeps the selected server and API key in session storage by default, with explicit opt-in local persistence and no Chrome sync.
- **Optional site access** covers www.amazon.com for the return-page button. The optional HTTP and HTTPS patterns support user-selected servers. The extension requests access for the chosen server and supports plain HTTP only on loopback or private IPv4 addresses. No host permissions are required on installation.
- **Remote code** — all extension code ships in the ZIP. Direct API requests return data only.
- **Privacy** — disclose website content and identifying information in labels and API authentication information, and review other applicable dashboard categories for user-selected documents. Use the [privacy policy](privacy.md) after it is publicly accessible. Describe the optional transfer to a user-operated server.
- **Assets** — use `extension/128.png`, the synthetic 1280 × 800 preview and the 440 × 280 promotional tile.
- **Reviewer instructions** — use the toolbar on a page with a visible sample label, select an area, rotate and open the print dialog. No sign-in or server is needed for that flow. For server testing, follow the [installation guide](../getting-started.md) and [connection instructions](README.md). Never provide private server details.

Review HTTP transport against the current user data policy before submission. Do not assume that the exception for user-specified servers applies. Review Google's [store images](https://developer.chrome.com/docs/webstore/images) and [privacy disclosures](https://developer.chrome.com/docs/webstore/cws-dashboard-privacy) before publishing.
