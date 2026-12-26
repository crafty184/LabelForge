# LabelForge user guide

[First print and sizing](usage/printing.md) · [Crop and rotate](usage/cropping.md) · [Learning](usage/learning.md)

## Use the app

1. Drop, select or paste PDF files. You can add up to 10 files, 20 MiB each, with 50 MiB and 50 pages across a batch. Image-heavy or complex PDFs may hit additional rendering limits.
2. Compare the outlined selection on the original page with the upright 4 × 6″ preview. **Edit** opens the crop editor. Drag a selection or adjust its corners, then rotate as needed. Use **Select region** to add a missed label. Review uncertain choices before printing.
3. The print bar shows how many labels need review. Confirm or edit them, or select only ready labels and choose **Print selected**. Reorder or remove labels and resolve duplicate warnings. Print the whole batch or selected labels. **Download PDF** combines all pages. The PDF button on an individual card saves that label alone.
4. In the system print dialog choose the label printer, 4 × 6 inch paper, actual size, zero added margins and no headers. If the browser ignores custom paper sizes, use **Open PDF** or download the file. Select **Clear** when done.

The application identifies rectangular cut lines, shipping headings, image bounds and barcode orientation. A standalone package insert or drop-off QR code is not a shipping label. Documents with ambiguous layouts may require manual selection. LabelForge does not purchase postage or handle Bluetooth or physical media calibration.

The browser builds each PDF page from approved image pixels, without copying the original document. The print layout uses the same pixels and sizing directly in the browser. Each label is centered within a 3.75 × 5.75 inch area, preserving its aspect ratio. An already padded 4 × 6 page can retain its original size. Embedded label images can be extracted losslessly. Vector artwork and manual crops are rasterized, normally targeting 1800 pixels on the long side. Check small text, all codes and white space around the bars.

## Settings

| Section | What you can do |
| --- | --- |
| General | Choose light, dark or system appearance and configure label retention. |
| Printing | Review the printer setup and show or hide the printing tip in this browser. |
| Learning | Enable crop learning, inspect stored layouts, export profiles or reset them. |
| Security | Review allowed hosts, clients and transport. Use the management commands to change access. |
| About | Read the installed version, check for updates or open the license, matching release source and release notes on GitHub. |

## Privacy and learning

Uploads are processed in a short-lived local worker. The browser keeps source files and previews until cleared, navigation or 15 minutes of inactivity. The server does not maintain a job queue on disk. Linux workers restrict system calls after loading codecs. Other systems use process isolation and timeouts without the Linux filter. Use LabelForge with trusted inputs and users.

Settings and layout profiles live in SQLite under `.state` during local development, `/var/lib/labelforge` on Debian or `~/Library/Application Support/LabelForge/state` on macOS. Learning uses a coarse layout signature, normalized crop, rotation and counts. It never needs the recipient name or tracking number. A second consistent correction on a different file can promote a suggestion if the detector also considers it safe. Duplicate document checks are in memory and restart with the service. Review conflicting or tighter crops manually. Settings lets you disable learning, export profiles, or forget individual layouts.

History starts off. If enabled, printing or downloading saves the finalized label pixels for reprinting for 7, 30 or 90 days, even if the print dialog is cancelled. Disabling history clears saved entries. The hourly cleanup also runs on startup. Host swap, backups, browser downloads and print queues are outside the app's control. Exclude the state directory from backups when appropriate.
