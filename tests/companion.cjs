// Run with python tests/browser.py --companion in a disposable Chromium profile.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path"),
  http = require("node:http");
(async () => {
  const origin = process.env.TEST_URL,
    sheet = process.env.TEST_SHEET;
  assert.equal(new URL(origin).hostname, "127.0.0.1");
  const tmp = path.dirname(sheet),
    ext = path.join(tmp, "extension");
  fs.cpSync(
    process.env.TEST_EXTENSION || path.resolve(__dirname, "../extension"),
    ext,
    { recursive: true },
  );
  // A retailer that serves PDFs without any cross-origin headers.
  let pdfRequests = 0;
  const shop = http.createServer((request, response) => {
    pdfRequests++;
    response.writeHead(200, { "Content-Type": "application/pdf" });
    response.end(fs.readFileSync(sheet));
  });
  await new Promise((resolve) => shop.listen(0, "127.0.0.1", resolve));
  const shopOrigin = "http://127.0.0.1:" + shop.address().port;
  async function openLink(ctx, sw) {
    const next = ctx.waitForEvent("page");
    await sw.evaluate(
      (link) => openPreview({ link }),
      shopOrigin + "/label.pdf",
    );
    const page = await next;
    page.on("dialog", (d) => d.accept());
    await page.locator("#original").waitFor();
    // Chrome's own prompt cannot be driven here. Record what is asked for.
    await page.evaluate(() => {
      window.asked = [];
      window.removed = [];
      const { permissions } = chrome;
      permissions.request = async (p) => {
        asked.push(...p.origins);
        return window.allow;
      };
      permissions.remove = async (p) => removed.push(...p.origins);
    });
    return page;
  }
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
    const popup = await stock.newPage();
    const manifest = await sw.evaluate(() => chrome.runtime.getManifest());
    assert(!manifest.options_page);
    assert.equal(manifest.action.default_popup, "settings.html");
    await popup.goto(
      sw.url().replace("worker.js", manifest.action.default_popup),
    );
    const tabs = stock.pages().length;
    for (const id of ["guide", "settings", "home"]) {
      await popup
        .locator('[data-view="' + id + '"]:visible')
        .first()
        .click();
      await popup.locator("#" + id).waitFor();
      assert.equal(stock.pages().length, tabs);
      assert(
        await popup.evaluate(
          () =>
            document.body.offsetHeight <= 600 &&
            document.body.scrollWidth <= 366,
        ),
      );
    }
    // Connecting opens a tab that survives switching away and is reused.
    const base = popup.url();
    const setupOpened = stock.waitForEvent("page");
    await popup.click('[data-view="settings"]');
    await popup.click("#configure");
    const setup = await setupOpened;
    await setup.locator("#setup").waitFor();
    assert.equal(setup.url(), base + "#setup");
    await setup.fill("#address", "192.168.1.5:8174");
    await setup.fill("#key", "half typed");
    const again = await stock.newPage();
    await again.goto(base);
    await again.click('[data-view="settings"]');
    const count = stock.pages().length;
    const closed = again.waitForEvent("close");
    await again.click("#configure").catch(() => {});
    await closed;
    assert.equal(stock.pages().length, count - 1);
    await setup.waitForFunction(
      () => document.visibilityState === "visible",
    );
    assert.equal(await setup.inputValue("#address"), "192.168.1.5:8174");
    assert.equal(await setup.inputValue("#key"), "half typed");
    await setup.reload();
    await setup.waitForFunction(
      () => document.querySelector("#address").value === "192.168.1.5:8174",
    );
    assert.deepEqual(
      await setup.evaluate(() =>
        [
          "localhost:8174",
          "http://127.0.0.1:8174/#x",
          "labels.example.org/",
        ].map(typedOrigin),
      ),
      [
        "http://localhost:8174",
        "http://127.0.0.1:8174",
        "https://labels.example.org",
      ],
    );
    await setup.evaluate(() => chrome.storage.session.remove("draft"));
    await setup.close();
    console.log("Setup tab checks passed");
    const home = await stock.newPage();
    await home.goto(base);
    const opened = stock.waitForEvent("page");
    await home.click("#start");
    const p = await opened;
    p.on("console", (m) => {
      if (m.type() === "error") console.error(m.text().slice(0, 130));
    });
    p.on("pageerror", (e) => console.error(e.message));
    const network = [];
    stock.on("request", (r) => {
      if (/^https?:/.test(r.url())) network.push(r.resourceType());
    });
    await p.waitForURL("**/preview.html");
    assert.equal(await p.evaluate(() => typeof ZXingWASM), "undefined");
    const lanAllowed = await p.evaluate(() => {
      try {
        return !!localOrigin("http://192.168.1.2:8174");
      } catch {
        return false;
      }
    });
    assert.equal(
      lanAllowed,
      JSON.parse(
        fs.readFileSync(path.join(ext, "manifest.json")),
      ).optional_host_permissions.includes("http://*/*"),
    );
    assert(await p.isHidden("#help"));
    assert(await p.isHidden("#keep"));
    assert(
      await p.evaluate(() => {
        try {
          localOrigin("https://*.example.org");
          return false;
        } catch {
          return true;
        }
      }),
    );

    await p.setInputFiles("#file", path.join(tmp, "label.png"));
    await p.locator("body.ready").waitFor();
    await p
      .locator("#scan")
      .filter({ hasText: /readable/ })
      .waitFor();
    assert(await p.evaluate(() => canvas.height > canvas.width));
    console.log("Barcode reader passed");
    const screenshot = await p.evaluate(() => {
      const c = document.createElement("canvas");
      c.width = 1200;
      c.height = 1500;
      const g = c.getContext("2d");
      g.fillStyle = "#252933";
      g.fillRect(0, 0, c.width, c.height);
      g.drawImage(canvas, 160, 100, 864, 1296);
      return c.toDataURL();
    });
    await p.evaluate(
      (data) => show({ data, select: true, kind: "Screen selection" }),
      screenshot,
    );
    await p.locator("#accept").waitFor();
    assert(await p.isDisabled("#print"));
    await p.click("#accept");
    await p
      .locator("#scan")
      .filter({ hasText: /2 barcodes readable/ })
      .waitFor();
    assert(
      await p.evaluate(
        () =>
          Math.abs(canvas.width - 864) < 14 &&
          Math.abs(canvas.height - 1296) < 14,
      ),
    );
    console.log("Screenshot detection and confirmation passed");
    await p.setInputFiles("#file", sheet);
    await p.locator("#accept").waitFor();
    await p.click("#accept");
    await p
      .locator("#scan")
      .filter({ hasText: /2 barcodes readable/ })
      .waitFor();
    if (process.env.STORE_SCREENSHOT) {
      await p.mouse.move(0, 0);
      await p.screenshot({
        path: path.join(
          path.dirname(process.env.STORE_SCREENSHOT),
          "offline.png",
        ),
      });
    }
    const localDownload = p.waitForEvent("download");
    await p.click("#save");
    await (await localDownload).saveAs(path.join(tmp, "offline.pdf"));
    for (const name of ["UPS", "USPS", "USPS-routed", "DHL", "FedEx"]) {
      const carrier = name.split("-")[0];
      await p.click("#clear");
      await p.setInputFiles("#file", path.join(tmp, name + ".png"));
      await p
        .locator("#scan")
        .filter({ hasText: carrier + " likely" })
        .waitFor();
      assert(!/\d{8}/.test(await p.locator("#scan").innerText()));
    }
    console.log("Synthetic carrier checks passed");
    assert.deepEqual(network, []);
    console.log("Standalone PDF detection passed without network traffic");
    const source = fs.readFileSync(path.join(ext, "worker.js"), "utf8");
    const read = source.slice(
      source.indexOf("function readLabel"),
      source.indexOf("// One-use"),
    );
    const png = fs.readFileSync(path.join(tmp, "label.png")).toString("base64");
    for (const [host, desc, shop] of [
      ["walmart.com", "carrier-label", "Walmart"],
      ["target.com", "ship-label", "Target"],
      ["ebay.com", "postage-label", "eBay"],
    ]) {
      const preview = await stock.newPage();
      await preview.route("**/*", (route) =>
        route.fulfill({
          contentType: "text/html",
          body:
            '<img data-testid="' +
            desc +
            '" src="data:image/png;base64,' +
            png +
            '">',
        }),
      );
      await preview.goto("https://www." + host + "/test");
      await preview.addScriptTag({ content: read });
      const result = await preview.evaluate(() => [
        readLabel(false)?.kind,
        readLabel(false, document.images[0].src)?.kind,
      ]);
      assert.deepEqual(result, [shop + " label", "Selected image"]);
      await preview.close();
    }
    console.log("Synthetic retailer and selected image checks passed");
    const linked = await openLink(stock, sw);
    await linked.click("#original");
    await linked.getByText(/Access declined/).waitFor();
    assert.equal(pdfRequests, 0);
    await linked.evaluate(() => (window.allow = true));
    await linked.click("#original");
    await linked.getByText(/Could not load this PDF/).waitFor();
    assert.deepEqual(await linked.evaluate(() => [asked, removed]), [
      [shopOrigin + "/*", shopOrigin + "/*"],
      [shopOrigin + "/*"],
    ]);
    await linked.close();
    for (const width of [375, 1280]) {
      await p.setViewportSize({ width, height: 800 });
      await p.goto(
        require("node:url").pathToFileURL(
          path.resolve(__dirname, "../companion-site/index.html"),
        ).href,
      );
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      if (width === 1280 && process.env.STORE_SCREENSHOT)
        await p.screenshot({
          path: path.join(
            path.dirname(process.env.STORE_SCREENSHOT),
            "site.png",
          ),
        });
      await p.click('a[href="privacy.html"]');
      await p.getByText("Contact", { exact: true }).waitFor();
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
    }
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
  } catch (e) {
    for (const page of stock.pages())
      if (page.url().includes("preview.html"))
        console.log(await page.locator("aside").innerText());
    throw e;
  } finally {
    await stock.close();
  }
  // Pre-grant the two opt-in sites for unattended testing only.
  const file = path.join(ext, "manifest.json"),
    manifest = JSON.parse(fs.readFileSync(file));
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.host_permissions, undefined);
  manifest.host_permissions = [
    origin + "/*",
    shopOrigin + "/*",
    "https://www.amazon.com/*",
  ];
  fs.writeFileSync(file, JSON.stringify(manifest));
  const ctx = await launch(ext);
  try {
    ctx.setDefaultTimeout(8000);
    const errors = [];
    ctx.on("page", (p) => p.on("pageerror", (e) => errors.push(e.message)));
    const worker =
      ctx.serviceWorkers()[0] || (await ctx.waitForEvent("serviceworker"));
    const base = worker.url().replace("worker.js", "");
    const linked = await openLink(ctx, worker);
    await linked.click("#original");
    await linked.getByText(/PDF · Page 1 of 2/i).waitFor();
    assert.deepEqual(await linked.evaluate(() => [asked, removed]), [[], []]);
    await linked.close();
    console.log("Linked PDF access checks passed");
    const settings = await ctx.newPage();
    await settings.goto(base + "settings.html#setup");
    const app = await ctx.newPage();
    await app.goto(origin);
    await app.click("#settingsBtn");
    await app.click("#tabSecurity");
    await app.getByText("Enable API", { exact: true }).click();
    await app.fill("#deviceName", "Synthetic test browser");
    await app.click("#newKey");
    await app.locator("#secretKey").waitFor();
    const key = await app.inputValue("#secretKey");
    // The key must survive leaving the panel, closing Settings and reopening it.
    await app.click("#tabAbout");
    await app.click("#tabSecurity");
    await app.keyboard.press("Escape");
    await app.click("#settingsBtn");
    await app.locator("#deviceList .row").waitFor();
    assert.equal(await app.inputValue("#secretKey"), key);
    assert.equal(await app.inputValue("#serverAddress"), origin);
    assert(await app.locator("#newKey").isDisabled());
    // Plain HTTP LAN addresses have no clipboard API.
    await app.evaluate(() =>
      Object.defineProperty(navigator, "clipboard", { value: undefined }),
    );
    await app.click("#copyKey");
    await app.getByText("Copied", { exact: true }).waitFor();
    await app.click("#deviceName");
    await app.keyboard.press("ControlOrMeta+V");
    assert.equal(await app.inputValue("#deviceName"), key);
    if (process.env.SETUP_SHOTS)
      await app.screenshot({ path: process.env.SETUP_SHOTS + "/web.png" });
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
    await settings.fill("#address", origin.replace("http://", "") + "/");
    await settings.fill("#key", key);
    if (process.env.SETUP_SHOTS)
      await settings.screenshot({ path: process.env.SETUP_SHOTS + "/ext.png" });
    settings.on("dialog", (d) => d.accept());
    await settings.click("#test");
    await settings.getByText(/Test successful/).waitFor();
    await settings.click("form button.primary");
    await settings.getByText(/Connected to LabelForge v/).waitFor();
    assert.equal(await settings.inputValue("#key"), "");
    // Finishing setup points at the toolbar icon.
    await settings.getByText(/click this icon up/).waitFor();
    await settings.getByText("You can now close this tab.").waitFor();
    await settings.locator("#pin").waitFor();
    assert(await settings.isHidden("#setup"));
    if (process.env.SETUP_SHOTS)
      await settings.screenshot({ path: process.env.SETUP_SHOTS + "/ready.png" });
    const finished = await ctx.newPage();
    await finished.goto(base + "settings.html#ready");
    const gone = finished.waitForEvent("close");
    await finished.click("#done").catch(() => {});
    await gone;
    await settings.click("#edit");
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
    await settings.click("#edit");
    await settings.uncheck("#remember");
    await settings.click("form button.primary");
    await settings
      .getByRole("status")
      .filter({ hasText: /Session only/ })
      .waitFor();
    assert.deepEqual(
      await worker.evaluate(async () =>
        Object.keys(await chrome.storage.local.get(null)),
      ),
      [],
    );
    console.log("Device registration and connection passed");
    // A finished tab is not mistaken for one still on the form.
    const menu = await ctx.newPage();
    await menu.goto(base + "settings.html");
    await menu.click('[data-view="settings"]');
    await menu.click("#toggle");
    await menu.getByText("Disable Amazon button").waitFor();
    const manage = ctx.waitForEvent("page");
    await menu.click("#configure").catch(() => {});
    const managed = await manage;
    await managed.locator("#setup").waitFor();
    await managed.close();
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
    await amazon.bringToFront();
    const direct = ctx.waitForEvent("page");
    await worker.evaluate(() => chrome.action.openPopup());
    const automatic = await direct;
    await automatic.locator("body.ready").waitFor();
    assert.equal(
      (await automatic.innerText("#kind")).toLowerCase(),
      "amazon mailing label",
    );
    // Exercise the actual browser action popup, not just its document in a tab.
    const before = ctx.pages().length;
    await automatic.click("#settings");
    await automatic.waitForFunction(() => {
      const [popup] = chrome.extension.getViews({ type: "popup" });
      return popup?.document.querySelector("#settings")?.hidden === false;
    });
    assert.equal(ctx.pages().length, before);
    await automatic.evaluate(() =>
      chrome.extension.getViews({ type: "popup" })[0].close(),
    );
    await automatic.close();
    await amazon.bringToFront();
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
    // Nothing to ask a server for once the label itself is showing.
    assert(await view.isHidden("#help"));
    if (process.env.SETUP_SHOTS)
      await view.screenshot({ path: process.env.SETUP_SHOTS + "/amazon.png" });
    await view.evaluate(
      (data) => show({ data, kind: "Local image" }),
      "data:image/png;base64," + png,
    );
    await view.locator("#help").waitFor();
    if (process.env.SETUP_SHOTS)
      await view.screenshot({ path: process.env.SETUP_SHOTS + "/help.png" });
    // The barcode check turns this upside-down sample upright first.
    await view
      .locator("#scan")
      .filter({ hasText: /readable/ })
      .waitFor();
    view.once("dialog", (d) => d.dismiss());
    await view.click("#send");
    assert.equal(
      await view.innerText("#kind").then((x) => x.toLowerCase()),
      "local image",
    );
    view.once("dialog", (d) => d.accept());
    await view.click("#send");
    await view.getByText(/agrees with this crop/).waitFor();
    assert(await view.isHidden("#help"));
    assert.deepEqual(
      await view.locator("canvas").evaluate((c) => [c.width, c.height]),
      [864, 1296],
    );
    // An upside-down label is a real change.
    await view.evaluate(() => {
      draw(copy(), 0, 0, canvas.width, canvas.height, 180);
      found = false;
      controls();
    });
    view.once("dialog", (d) => d.accept());
    await view.click("#send");
    await view.getByText(/server cropped the label/).waitFor();
    await view.getByText("Found by your server").waitFor();
    await view
      .locator("#scan")
      .filter({ hasText: /readable/ })
      .waitFor();
    if (process.env.STORE_SCREENSHOT) {
      await view.evaluate(() => {
        document.activeElement.blur();
      });
      await view.mouse.move(0, 0);
      await view.screenshot({ path: process.env.STORE_SCREENSHOT });
    }
    console.log("Amazon button and server parsing passed");
    // Saving is offered with any connection and explains what is missing.
    const setDays = (days) =>
      app.evaluate((days) => api("prefs", { days, learning: true }), days);
    await setDays(0);
    await view.getByText(/disappears when you close this tab/).waitFor();
    await view.click("#keep");
    await view.getByText(/first turn on history on your server/).waitFor();
    assert.equal(
      await view.getByText("Open LabelForge").getAttribute("href"),
      origin,
    );
    if (process.env.SETUP_SHOTS)
      await view.screenshot({
        path: process.env.SETUP_SHOTS + "/history-off.png",
      });
    await ctx.route(origin + "/api/v1/status", (route) =>
      route.fulfill({
        contentType: "application/json",
        body: '{"app":"LabelForge","api":1,"version":"0.7.1"}',
      }),
    );
    await view.click("#keep");
    await view.getByText(/update your LabelForge server to 0.7.2/).waitFor();
    await ctx.unroute(origin + "/api/v1/status");
    await setDays(30);
    await view.click("#keep");
    await view.getByText(/Find it under History.*30 days/).waitFor();
    await view.getByText(/Saved to LabelForge. You can close/).waitFor();
    assert(await view.isDisabled("#keep"));
    if (process.env.SETUP_SHOTS)
      await view.screenshot({ path: process.env.SETUP_SHOTS + "/saved.png" });
    const entry = await app.evaluate(async () => {
      const { history } = await api("settings");
      const label = await api("read", { id: history[0][1] });
      const image = new Image();
      image.src = "data:image/png;base64," + label.png;
      await image.decode();
      await api("remove", { id: "all" });
      return [history.length, label.w, label.h, image.width, image.height];
    });
    assert.deepEqual(entry, [1, 1200, 1800, 1200, 1800]);
    // A changed label can be saved again.
    await view.click("#rotate");
    assert(await view.isEnabled("#keep"));
    await view.click("#reset");
    await view.locator("body.ready").waitFor();
    console.log("Saving to history passed");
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
    await view.getByText(/PDF · Page 1 of 2/i).waitFor();
    await view.locator("#accept").waitFor();
    await view.click("#next");
    await view.getByText(/PDF · Page 2 of 2/i).waitFor();
    await view.click("#prev");
    await view.getByText(/PDF · Page 1 of 2/i).waitFor();
    view.once("dialog", (d) => d.accept());
    await view.click("#whole");
    await view.getByText("Found by your server").waitFor();
    await view.getByText(/server cropped the label/).waitFor();
    await view.click("#clear");
    assert.equal(await view.locator("canvas").evaluate((c) => c.width), 0);
    await view.clock.install();
    await view.evaluate(
      (data) => show({ data, select: true, kind: "Screen selection" }),
      "data:image/png;base64," + png,
    );
    assert(await view.isHidden("#send"));
    assert(await view.isDisabled("#print"));
    const box = await view.locator("canvas").boundingBox();
    await view.mouse.move(box.x + 10, box.y + 10);
    await view.mouse.down();
    await view.mouse.move(box.x + box.width - 10, box.y + box.height - 10);
    await view.mouse.up();
    assert(await view.isVisible("#send"));
    await view.click("#reset");
    assert(await view.isHidden("#send"));
    // The label stays until the tab closes or the preview is cleared.
    await view.clock.fastForward(3600000);
    assert.notEqual(await view.locator("canvas").evaluate((c) => c.width), 0);
    await view.click("#clear");
    assert.equal(await view.locator("canvas").evaluate((c) => c.width), 0);
    assert.equal(await view.innerText("#fate"), "");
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
    await settings.click("#edit");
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
  shop.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
