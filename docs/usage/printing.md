# Printing a shipping label

Print from a browser on the computer with your printer installed. A server can run LabelForge without a printer driver.

1. Drop a return PDF into the browser or click **Choose PDFs**. Check that the **right-hand preview** contains the complete shipping label, including white space around every barcode. Click **Print** and select your label printer.
2. Choose 4 × 6 inch portrait paper (101.6 × 152.4 mm), actual size or 100% scale, no added margins, and no headers or footers.
3. For continuous stock, use the printer driver's continuous media mode if available. The app sets the page dimensions. Feed length, calibration and media sensing belong to the printer.
4. If the browser changes the size, choose **Download PDF** and print the saved PDF at actual size. Recheck the barcode edges.
5. Check the printed label for clipped edges. Follow the retailer’s instructions for any separate slip that goes inside the box.

Use **Clear** after printing. Downloaded PDFs and the operating system print queue are outside LabelForge's history controls.

## How sizing works

The page is 4 × 6″. Most labels fit inside a centered 3.75 × 5.75″ area without stretching. A ready-made 4 × 6″ label with sufficient padding can retain its original size.

The [v0.4.3 printing baseline](https://github.com/crafty184/LabelForge/releases/tag/v0.4.3) was verified with an Amazon return and a PM-241-BT on continuous stock.

[Correct the selection](cropping.md) · [Print a batch](../usage.md#review-and-print)
