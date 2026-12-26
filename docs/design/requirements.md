# LabelForge

> Historical design notes. For current behavior, see the [user guide](../usage.md) and [installation guide](../installer-pilot.md).


Product requirements · v1 draft · [crafty184/LabelForge](https://github.com/crafty184/LabelForge)

## 1. Product goal

Turn a retailer's return PDF into a shipping label that prints like a ready-made 4 × 6 inch carrier PDF. The everyday workflow should take one file drop and one click on **Print** before the system print dialog opens.

Today a user screenshots a sideways label from an 8.5 × 11 inch Amazon return sheet, rotates it, imports it into Labelife and prints it. LabelForge should remove those steps while keeping the original label legible and the document on the user's network.

**Reference setup** — A single user on a trusted home LAN, an unprivileged Proxmox LXC, a desktop browser and a PM-241-BT thermal printer with a gapless roll and no registration marks. The operating system already prints native 4 × 6 PDFs successfully. The application should work with other printers that accept the same page size.

**Scope** — Prioritize Amazon returns. Support other retailers and UPS, USPS and FedEx layouts through general detection and manual correction. Only extract shipping labels. Exclude packing slips, instructions, receipts, return authorization slips and standalone drop-off codes. Preserve every code that belongs to a shipping label.

**Outside v1** — Purchasing postage, accessing retailer accounts, monitoring email, designing labels, direct printer control, silent printing, printer drivers in the LXC, public hosting, accounts and cloud processing.

## 2. User experience

### One return

1. Open the local URL. The landing page shows a large drop target, a file picker and a brief privacy statement reflecting the current history setting. Support pasted PDF files where the browser exposes them. Do not read the clipboard in the background.
2. Start processing immediately. Show progress by file and page. Offer Cancel and Clear.
3. Show the finished 4 × 6 page with **Print** as the primary action, **Download PDF** and **Edit**. A confident single result requires no confirmation. Hide batch controls until useful.
4. Print the generated PDF through the browser's print dialog. The user selects the printer. Offer a short reminder to choose 4 × 6 paper and actual size, with no added margins or headers. If embedded printing fails, open the PDF in the browser viewer and offer download. Never claim the printer completed a job.
5. Keep the result available for another attempt until cleared or expired. Cancelling the dialog must leave the preview intact.

### When detection is uncertain

| State | What the user sees | Available actions |
| --- | --- | --- |
| Ready | Final page and confidence indicator | Print, download or edit |
| Needs review | Proposed crop over the source and a short reason | Confirm or adjust before inclusion |
| No shipping label found | Source thumbnails and explanation, including QR-only returns | Select a region manually or skip |
| Failed | File-specific reason, such as encrypted, corrupt or over limit | Remove or replace the file and continue |

**Edit** opens the original page with adjustable crop handles, page selector, zoom, quarter-turn rotation in either direction and a live output preview. Support keyboard and touch adjustment. Apply saves the correction and refreshes the output. Cancel discards the draft. Reset restores the original detection. Allow adding a missed label from any page. Prevent empty and out-of-page crops. Give users a chance to correct clipping before export.

### Several returns

- Accept multiple PDFs and scan every page for zero, one or several labels. Start in upload, page and reading order. Keep each result tied to its source page throughout edits.
- Show selectable thumbnails, status, source page, counts and progress. Allow removing, editing and reordering individual labels. Provide accessible move buttons alongside drag controls.
- Warn about possible duplicates using in-memory comparisons of decoded identifiers or normalized label images. Do not silently remove copies. Let the user keep both or remove one. Recheck after edits.
- **Print All** and **Print Selected** produce one PDF and one print request in displayed order. Offer combined and individual PDF downloads. Use neutral filenames such as labelforge-01.pdf.
- Show unresolved items and duplicate warnings before printing a batch. Require an explicit choice to resolve or skip affected items. Never silently omit failed files. One bad PDF must leave the rest usable.

Use a responsive layout with system, light and dark themes. Keep the paper preview white in all modes. Provide visible focus, text status alongside color and labeled controls. Put learning statistics, privacy settings and optional history behind secondary navigation.

## 3. Extraction and output contract

| Property | Required behavior |
| --- | --- |
| PDF page | One portrait page per label, exactly 288 × 432 PDF points (101.6 × 152.4 mm), matching media and crop boxes, zero page rotation after composition |
| Orientation | Resolve source page rotation and crop offsets, then orient the label upright in 90° steps. Flag ambiguous orientation for review. |
| Fit | Use the largest uniform scale that fits the full crop inside the usable page. Center on white. Preserve aspect ratio and barcode quiet zones. |
| Initial clearance | Start with 9 points (⅛ inch) per edge for printer clearance. Validate against physical output before release. No manual scale or positioning controls. |
| Quality | Preserve text, paths and original image detail where safe. Avoid screenshots, JPEG recompression and barcode reconstruction. Use lossless rendering when required. |
| Roll printing | No separator pages, added feed lengths, cut lines or inter-label padding. Each PDF page advances the intended six-inch layout. Printer settings govern physical feed. |

For an oriented crop of width W and height H in points, the proposed scale is the smaller of 270/W and 414/H. Keep fractional coordinates until final composition. An existing clean 4 × 6 label should pass through at original size if content already clears the edges. Avoid shrinking it repeatedly on reimport.

### Amazon return sheet observed in the first private sample

The two-page Letter PDF contains a single 1800 × 1200 pixel shipping-label image on page one between “Return Mailing Label” and “Return Authorization Slip”. The barcode and item details on page two belong to the insert placed inside the package. Exclude this insert from shipping output without flagging it for review. Preserve the return identifier printed within the UPS label. Continue scanning later pages for other shipping labels.

Use the dashed cut rectangle as supporting evidence for the label boundary. This PDF draws the four sides as many short, aligned vector marks. Group those marks into edges and look for a closed rectangle enclosing carrier content. A single dashed divider elsewhere on the page is insufficient. When the embedded image is unavailable, use the inside of the rectangle as a candidate crop, preserving barcode clear space. Omit the dashes from output. A missing border must not prevent extraction.

Prefer the original embedded image when the headings, geometry and carrier evidence agree and no required overlaid content would be lost. In this sample, rotate 90° clockwise and place the full 1200 × 1800 image at (9, 13.5) points with dimensions 270 × 405 points. Ignore surrounding cut lines. Do not hard-code object names, page numbers, dimensions or rotation. Fall back to page analysis if the image is split, masked or incomplete.

Create a synthetic regression fixture with the same structure. Require exactly one output page and matching decoded values for three Code 128 symbols and one UPS MaxiCode at 203 dpi. Check the MaxiCode region separately if whole-page detection misses it.

### Proposed processing pipeline

1. Validate the PDF in an isolated worker. Normalize page coordinates including nonzero origins, page boxes and rotation. Map preview selections back to source coordinates.
2. Inspect text positions, rules, image bounds, whitespace and barcode locations. Render bounded previews for image-only pages. Use local orientation analysis where needed. Treat carrier names and barcodes as supporting evidence. A return slip can also contain a barcode.
3. Locate candidate boundaries, separate adjacent instructions and preserve the entire carrier block. Compare with learned layouts. Check for clipped codes, conflicting candidates and implausible bounds. Prefer review over an unsafe automatic crop.
4. Compose a fresh PDF containing only the selected content. A visible crop box alone can leave the entire source recoverable. Remove unrelated content, metadata, attachments, forms, actions and links. If safe vector extraction is uncertain, render only the approved region losslessly at a target of at least 300 dpi at output size, subject to resource limits. Flag low-resolution sources.
5. Render the final PDF for preview. Use the same composition for printing and downloading. Invalidate stale results after edits or reordering.

## 4. Local learning

Use a local SQLite database of layout profiles. The goal is to recognize a recurring sheet even when addresses, order details and tracking numbers change.

- On **Apply**, record the normalized initial and corrected rectangles, rotation change, coarse confidence, candidate position and a versioned layout signature. For a missed label, record that the original proposal was absent. Include page geometry and coarse structural anchors such as separator positions. Exclude variable address and barcode patterns.
- A first correction may suggest a crop on a close match. Require review until two independent documents yield consistent confirmed corrections. Count repeated edits to one result once. Cancelled drafts never count. Undo or reset withdraws that result's contribution.
- Match by layout similarity and verify against current page evidence. Conflicting corrections, changed boundaries or possible clipping force review. A learned profile cannot override safety checks.
- Track matches, confirmed suggestions and further corrections. Show counts and a schematic crop in Settings. Support inspecting, exporting, deleting individual profiles and resetting all learning. Offer a learning toggle. Do not infer successful printing from opening the dialog.
- Keep learning independent of history. Never store source files, images, filenames, text, decoded identifiers, document hashes or addresses in learning records or diagnostic logs. Treat structural fingerprints as potentially sensitive. Test exports for leakage.

## 5. Local architecture and security

Proposed components are a locally bundled browser UI, a small same-origin HTTP service, a restricted PDF worker and SQLite for settings and learning. Select the PDF library after validating safe extraction, barcode fidelity, memory use and redistribution licensing. Start with one worker and queue additional files.

**Trust boundary** — No application login. Anyone who can reach the service can use it, change settings and read enabled history. Limit access to the intended trusted LAN. An untrusted or shared network requires additional access controls. No automatic port forwarding, public endpoint or background update traffic. Display the installed version offline. Only an explicit update check may fetch the fixed public GitHub manifest from the service. Compare versions locally and leave installation to the guest administrator.

| Area | Release requirement |
| --- | --- |
| Network | Bind to the selected LAN address, restrict inbound clients to the configured trusted subnet and cover IPv6 explicitly. Fall back to loopback if configuration is ambiguous. Provide local HTTPS setup and explain certificate trust. Plain HTTP exposes document traffic to network observers. |
| Browser | Validate Host and Origin, require anti-forgery protection for mutations, disable cross-origin access, prohibit framing of the app and restrict scripts and connections to local assets. Use unpredictable session-bound job IDs. |
| Uploads | Accept PDF bytes only. Check structure as well as type. Reject encrypted or malformed inputs, URL imports and unsupported active features. Never execute embedded code or fetch external references. |
| Isolation | Run as a dedicated non-root service. Restrict the worker to its job, with no network, secrets or database access. Apply process, memory, CPU, decoded-image and wall-time limits. Terminate stuck workers and recover the queue. |
| Starting limits | 10 files, 20 MiB per file, 50 MiB and 50 pages per batch, 25 megapixels per rendered image, 60 seconds per file. Bound concurrent jobs and queue size. Tune through load tests. |
| Dependencies | Bundle scripts, fonts, icons and recognition data. Pin dependencies. No CDN, analytics, remote error reporting, background update checks or remote AI. |

Implementation references include [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [OWASP request forgery prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### Document lifecycle

- **Default** — Keep uploads, previews and generated files in memory only. Disable request-body disk spooling, persistent browser storage for documents, response caching and crash dumps. Release job data on Clear, cancellation, failure or 15 minutes of inactivity. Revoke browser object URLs. Do not rely solely on tab-close events.
- **Optional history** — Warn about LAN visibility before enabling. Retain only finalized 4 × 6 PDFs for reprinting. Offer 7, 30 or 90 days, individual deletion and Clear All. Purge expired files on startup and periodically. Disabling history purges stored outputs after confirmation. Keep history outside the web root with restricted permissions.
- **Operational boundaries** — Explain host swap, backups, snapshots, browser downloads and OS print queues. These can retain copies outside the app's control. Document how to exclude history from backups and avoid swapping document memory. Keep request bodies, sensitive paths and parser error content out of logs.

## 6. Installation and maintenance

Ship both entry points in the same release. Use a shared, repeatable Debian installer and publish a tested compatibility matrix.

| Entry point | Required behavior |
| --- | --- |
| Proxmox host | Provide one documented command. Check prerequisites, select a free container ID, storage, bridge, network and trusted subnet. Show the plan before provisioning. Create an unprivileged Debian LXC, invoke the native installer inside it and display the reachable URL after a health check. |
| Existing Debian system or LXC | Run the native installer without Proxmox dependencies. Check compatibility, ports and existing configuration. Install dependencies, service user, restricted directories and systemd units. Enable on boot and report the URL. Preserve existing host networking and firewall rules. |

- Start tests with 1 vCPU, 1 GiB RAM and 4 GiB disk. Validate capacity with worst-case batches and optional history. Follow Core’s unprivileged defaults for nesting and keyctl on Debian 13. Verify systemd health and the LabelForge service before reporting success. Avoid privileged containers, Docker dependencies, host mounts and printer passthrough.
- Verify release integrity before privileged execution. Pin the installed version. Avoid executing an unverified moving branch as root. Never copy repository credentials into the service. Support a locally supplied release bundle for private deployments.
- Permit dependency downloads during installation and explicit updates only. Provide a documented update command that backs up settings and profiles, migrates data, verifies service health and supports rollback. Keep history out of configuration backups.
- Fail safely on interrupted installation. Never overwrite an existing container. Limit cleanup to newly created resources. Document service status, recovery, uninstall and separate removal of stored data.

## 7. Release acceptance tests

Use synthetic or irreversibly redacted fixtures in Git. Keep actual shipping documents and tracking data out of source control, build logs and screenshots. The following are proposed release gates, pending representative sample PDFs and physical printer tests.

| Test | Pass condition |
| --- | --- |
| Amazon happy path | Drop a Letter PDF with a sideways shipping label, instructions and return slip. One upright label appears. One click opens the print dialog on the primary desktop browser. |
| Detection quality | Hold out at least 20 representative Amazon shipping-label documents across layout variants. At least 90% produce the correct crop and orientation without edits. No known clipped or incorrect label is marked Ready in the release suite. Report review rates separately. |
| Negative cases | QR-only returns, receipts and packing slips produce zero Ready labels. Codes within genuine labels remain intact. |
| Geometry | Test all four rotations, offset page boxes, scans, already-sized PDFs and multiple labels per page. Verify page boxes, centering, aspect ratio and no extra pages. |
| Fidelity and privacy | Decode supported barcodes before and after at simulated 203 dpi and compare payloads locally. Inspect output objects and extracted text for excluded content. Verify a physical scan on the reference printer. |
| Batch | Mix five files including duplicates, a failed file and a multipage PDF. Correct, remove, reorder and select results. Confirm page count and order in print and download. |
| Learning | Correct a layout, restart, change recipient data and verify the suggestion. Confirm consistent corrections improve matching. Test conflict, reset, profile deletion and history independence. |
| Privacy and security | Trace filesystem writes and network requests. Verify offline operation, job isolation, cleanup, history expiry, blocked untrusted clients, cross-origin requests and recovery after oversized or hostile input. |
| Installation | Install both ways, reboot, update and exercise rollback. Confirm preserved settings and learning. Verify an existing unrelated LXC remains untouched. |
| Physical roll | Print five consecutive synthetic labels at actual size. Compare with a known-good native PDF. Check for drift, blank feeds, clipped edges and unreadable codes. |
| Usability | Test desktop Safari and Chromium plus mobile layouts. Verify keyboard editing and PDF viewer fallback. Target a preview within three seconds for a typical one-page vector PDF on the proposed LXC. Measure before promising performance. |

## 8. Delivery sequence

1. **Prove extraction.** Establish private test samples and synthetic fixtures. Validate a sideways Amazon sheet, exact PDF dimensions, safe content removal and the native print path on the PM-241-BT.
2. **Complete the workflow.** Add review, editing, mixed batches, duplicate warnings, responsive layouts and print/download parity.
3. **Add persistent features.** Implement correction learning, profile management and opt-in history. Verify that strict mode leaves no document data in application storage.
4. **Package and qualify.** Complete both installers, update and rollback paths, security checks, offline tests and the physical roll trial. Publish measured limits and known browser behavior in the README.

Security and resource controls apply from the first prototype. A local extraction trial on one private Amazon PDF preserved all four decoded values at simulated 203 dpi. Automatic detection across layouts and physical printer margins remain unverified.
