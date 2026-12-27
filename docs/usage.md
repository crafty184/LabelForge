# LabelForge user guide

[Print your first label](usage/printing.md) · [Adjust a crop](usage/cropping.md) · [Manage learned layouts](usage/learning.md)

## Choose the right document

Use a PDF containing a shipping label. A package insert or a QR code for an in-store return cannot replace a shipping label. LabelForge does not purchase postage.

Drop, select or paste up to 10 PDFs. Each file can be up to 20 MiB, with a combined limit of 50 MiB and 50 pages. Complex documents may reach rendering limits earlier.

## Review and print

The left pane highlights the selected area. The right pane shows what will print. If the selection is wrong, choose **Edit**. If the app missed a label, use **Select region**. Check every barcode before confirming a suggestion.

- **One label** — Choose **Print** to open the system print dialog.
- **Several labels** — Reorder them, check duplicate warnings and use **Print all**. To print only ready labels, check the ones you want and choose **Print selected**.
- **Save a PDF** — **Download PDF** combines all labels in order. In a batch, **PDF** on an individual card saves that label alone.

The browser builds a new image-only PDF. The original document, links and metadata stay out of the output.

## Settings

| Section | What you can do |
| --- | --- |
| General | Choose light, dark or system appearance and configure label retention. |
| Printing | Review the printer setup and show or hide the printing tip in this browser. |
| Learning | Enable crop learning, inspect stored layouts, export profiles or reset them. |
| Security | Review allowed hosts, clients and transport. Use the management commands to change access. |
| About | Read the installed version, check for updates or open the license, matching release source and release notes on GitHub. |

## Privacy and history

The server processes each upload in a short-lived worker. Select **Clear** to remove the current batch from the browser. The app also clears it when leaving the page or after 15 minutes of inactivity.

History is off by default. **Settings → General** lets you keep finished labels for 7, 30 or 90 days. Printing or downloading saves the label even if you cancel the print dialog. Labels saved from [the Chrome extension](extension/README.md#save-a-label) appear here too. Everyone with access can read saved labels. Disabling history clears saved entries. **Clear** alone does not delete history, downloads or print jobs.

[Backup and restore](administration/backup-restore.md) · [Security and privacy](../SECURITY.md) · [Privacy policy](extension/privacy.md) · [Terms](terms.md)
