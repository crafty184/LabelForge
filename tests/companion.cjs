// Run with python tests/browser.py --companion in a disposable Chromium profile.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path");
(async () => {
  const origin = process.env.TEST_URL,
    sheet = process.env.TEST_SHEET;
  assert.equal(new URL(origin).hostname, "127.0.0.1");
  const tmp = path.dirname(sheet),
    ext = path.join(tmp, "extension");
  fs.cpSync(path.resolve(__dirname, "../extension"), ext, { recursive: true });
  const launch = (folder) =>
    chromium.launchPersistentContext("", {
      channel: "chromium",
      executablePath: process.env.TEST_CHROMIUM,
      headless: true,
      viewport: { width: 1280, height: 800 },
      args: [
        "--disable-extensions-except=" + folder,
        "--load-extension=" + folder,
      ],
    });
  // Verify the stock manifest before using test-only permission grants.
  const stock = await launch(ext);
  try {
    stock.setDefaultTimeout(10000);
    const sw =
      stock.serviceWorkers()[0] || (await stock.waitForEvent("serviceworker"));
    assert.deepEqual(
      await sw.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    assert.deepEqual(
      await sw.evaluate(
        async () => (await chrome.permissions.getAll()).origins,
      ),
      [],
    );
    const p = await stock.newPage();
    await p.goto(sw.url().replace("worker.js", "preview.html"));
    await p.setInputFiles("#file", path.join(tmp, "label.png"));
    await p.locator("body.ready").waitFor();
    assert.deepEqual(
      await sw.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    if (process.env.STORE_SCREENSHOT) {
      await p.setViewportSize({ width: 440, height: 280 });
      await p.goto(
        require("node:url").pathToFileURL(
          path.resolve(__dirname, "../tools/companion-tile.html"),
        ).href,
      );
      await p.screenshot({
        path: path.join(path.dirname(process.env.STORE_SCREENSHOT), "tile.png"),
      });
    }
  } finally {
    await stock.close();
  }
  // Pre-grant the two opt-in sites for unattended testing only.
  const file = path.join(ext, "manifest.json"),
    manifest = JSON.parse(fs.readFileSync(file));
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.host_permissions, undefined);
  manifest.host_permissions = [origin + "/*", "https://www.amazon.com/*"];
  fs.writeFileSync(file, JSON.stringify(manifest));
  const ctx = await launch(ext);
  try {
    ctx.setDefaultTimeout(8000);
    const errors = [];
    ctx.on("page", (p) => p.on("pageerror", (e) => errors.push(e.message)));
    const worker =
      ctx.serviceWorkers()[0] || (await ctx.waitForEvent("serviceworker"));
    const base = worker.url().replace("worker.js", "");
    const settings = await ctx.newPage();
    await settings.goto(base + "settings.html");
    const app = await ctx.newPage();
    await app.goto(origin);
    await app.click("#settingsBtn");
    await app.click("#tabSecurity");
    await app.getByText("Enable API", { exact: true }).click();
    await app.fill("#deviceName", "Synthetic test browser");
    await app.click("#newKey");
    await app.locator("#secretKey").waitFor();
    const key = await app.inputValue("#secretKey");
    await app.click("#hideKey");
    assert.equal(await app.inputValue("#secretKey"), "");
    await settings.fill("#address", "http://example.com");
    await settings.click("form button.primary");
    await settings.getByText(/Use an HTTPS/).waitFor();
    assert.equal(
      await settings.evaluate(() =>
        localOrigin("https://demo.example.org:9443"),
      ),
      "https://demo.example.org:9443",
    );
    await settings.fill("#address", origin);
    await settings.fill("#key", key);
    settings.on("dialog", (d) => d.accept());
    await settings.click("#test");
    await settings.getByText(/Test successful/).waitFor();
    await settings.click("form button.primary");
    await settings.getByText(/Connected to LabelForge v/).waitFor();
    assert.equal(await settings.inputValue("#key"), "");
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    await settings.check("#remember");
    await settings.click("form button.primary");
    await settings.getByText(/Saved on this computer/).waitFor();
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.session.get(null)),
      ),
      [],
    );
    await settings.uncheck("#remember");
    await settings.click("form button.primary");
    await settings.getByText(/Session only/).waitFor();
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    console.log("Device registration and connection passed");
    await settings.click("#toggle");
    await settings.getByText("Disable Amazon button").waitFor();
    const png = fs.readFileSync(path.join(tmp, "label.png")).toString("base64");
    await ctx.route("https://www.amazon.com/**", (route) =>
      route.fulfill({
        contentType: "text/html",
        body:
          '<button id="print-label-button-browser-announce">Print</button><img alt="Return Mailing Label" width="600" src="data:image/png;base64,' +
          png +
          '"><img alt="Return Authorization Slip" src="data:image/png;base64,' +
          png +
          '">',
      }),
    );
    const amazon = await ctx.newPage();
    await amazon.goto("https://www.amazon.com/spr/returns/label/demo");
    const next = ctx.waitForEvent("page");
    await amazon.click("#labelforge-print");
    const view = await next;
    await view.locator("body.ready").waitFor();
    assert.equal(
      await view.innerText("#kind").then((x) => x.toLowerCase()),
      "amazon mailing label",
    );
    assert.deepEqual(
      await view.locator("canvas").evaluate((c) => [c.width, c.height]),
      [864, 1296],
    );
    view.once("dialog", (d) => d.dismiss());
    await view.click("#send");
    assert.equal(
      await view.innerText("#kind").then((x) => x.toLowerCase()),
      "amazon mailing label",
    );
    view.once("dialog", (d) => d.accept());
    await view.click("#send");
    await view.getByText("LabelForge result").waitFor();
    if (process.env.STORE_SCREENSHOT) {
      await view.evaluate(() => {
        document.activeElement.blur();
      });
      await view.mouse.move(0, 0);
      await view.screenshot({ path: process.env.STORE_SCREENSHOT });
    }
    console.log("Amazon button and server parsing passed");
    const download = view.waitForEvent("download");
    await view.click("#save");
    await (await download).saveAs(path.join(tmp, "output.pdf"));
    await view.emulateMedia({ media: "print" });
    assert.deepEqual(
      await view
        .locator("canvas")
        .evaluate((c) => [c.offsetWidth, c.offsetHeight]),
      [384, 576],
    );
    await view.pdf({
      path: path.join(tmp, "print.pdf"),
      preferCSSPageSize: true,
    });
    await view.emulateMedia({ media: "screen" });
    await view.setInputFiles("#file", sheet);
    await view.getByText("PDF ready").waitFor();
    view.once("dialog", (d) => d.accept());
    await view.click("#send");
    await view.getByText("LabelForge result").waitFor();
    await view.click("#clear");
    assert.equal(await view.locator("canvas").evaluate((c) => c.width), 0);
    await view.clock.install();
    await view.evaluate(
      (data) => show({ data, select: true, kind: "Screen selection" }),
      "data:image/png;base64," + png,
    );
    assert(await view.isDisabled("#send"));
    assert(await view.isDisabled("#print"));
    const box = await view.locator("canvas").boundingBox();
    await view.mouse.move(box.x + 10, box.y + 10);
    await view.mouse.down();
    await view.mouse.move(box.x + box.width - 10, box.y + box.height - 10);
    await view.mouse.up();
    assert(await view.isEnabled("#send"));
    await view.click("#reset");
    assert(await view.isDisabled("#send"));
    await view.clock.fastForward(301000);
    assert.equal(await view.locator("canvas").evaluate((c) => c.width), 0);
    await view.reload();
    await view.getByText(/Capture a label from/).waitFor();
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    assert(
      await worker.evaluate(
        async () =>
          !!(await chrome.storage.session.get("connection")).connection,
      ),
    );
    app.on("dialog", (d) => d.accept());
    await app.getByText("Revoke", { exact: true }).click();
    await app.locator("#deviceList .row").waitFor({ state: "detached" });
    await settings.click("#test");
    await settings.getByText(/Check the device key/).waitFor();
    await settings.click("#remove");
    await settings.getByText(/Disconnected/).waitFor();
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.session.get(null)),
      ),
      [],
    );
    await app.click("#apiToggle");
    await app.getByText("Enable API", { exact: true }).waitFor();
    assert.deepEqual(errors, []);
    console.log(
      "PDF, print sizing, screenshot selection and privacy checks passed",
    );
  } catch (err) {
    for (const page of ctx.pages()) {
      const msg = await page
        .locator("[role=status]")
        .first()
        .textContent({ timeout: 300 })
        .catch(() => "");
      if (msg) console.error(msg.replace(/lf_[A-Za-z0-9_-]+/g, "[redacted]"));
    }
    throw err;
  } finally {
    await ctx.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
