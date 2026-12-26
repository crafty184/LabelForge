// Run against a disposable local instance with a synthetic return sheet.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || undefined,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1100, height: 900 },
    });
    page.setDefaultTimeout(7000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const url = process.env.TEST_URL;
    assert.equal(new URL(url).hostname, "127.0.0.1");
    const external = [];
    page.on("request", (request) => {
      if (
        /^https?:/.test(request.url()) &&
        new URL(request.url()).origin !== url
      )
        external.push(request.url());
    });
    await page.goto(url);
    await page.evaluate(async () => {
      const img = new Image();
      img.src = document.querySelector("link[rel=icon]").href;
      await img.decode();
    });
    await page.setInputFiles("#files", process.env.TEST_SHEET);
    await page.waitForSelector(".region");
    await page.evaluate(() =>
      Promise.all(
        [...document.querySelectorAll(".comparison img")].map((i) =>
          i.decode(),
        ),
      ),
    );
    assert.equal(await page.locator(".comparison img").count(), 2);
    for (const width of [1100, 360]) {
      await page.setViewportSize({ width, height: 1020 });
      const source = await page.locator(".pagePreview img").boundingBox();
      const crop = await page.locator(".region").boundingBox();
      const output = await page.locator(".paper").boundingBox();
      assert(
        source.x + source.width < output.x &&
          crop.x >= source.x &&
          crop.y > source.y &&
          crop.width < source.width,
      );
      assert(Math.abs(output.width * 1.5 - output.height) < 1);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      if (process.env.TEST_SHOTS)
        await page.screenshot({
          path: process.env.TEST_SHOTS + "/preview" + width + ".png",
        });
      await page.click("#settingsBtn");
      await page.click("#tabGeneral");
      for (const name of [
        "General",
        "Printing",
        "Learning",
        "Security",
        "About",
      ]) {
        assert(await page.isVisible("#panel" + name));
        assert.equal(await page.locator("[role=tabpanel]:visible").count(), 1);
        assert(
          await page
            .locator("#options")
            .evaluate((e) => e.scrollWidth <= e.clientWidth),
        );
        if (name === "About") {
          assert.equal(
            await page.locator("#panelAbout a[rel~=noreferrer]").count(),
            3,
          );
          assert.equal(
            await page.locator("#sourceCode").getAttribute("href"),
            "https://github.com/crafty184/LabelForge/tree/" +
              (await page.innerText("#installedVersion")),
          );
          if (process.env.TEST_SHOTS)
            await page
              .locator("#options")
              .screenshot({
                path: process.env.TEST_SHOTS + "/about" + width + ".png",
              });
        }
        if (name === "Printing") {
          await page.click("#showHint");
          assert(await page.isHidden("#printHint"));
          await page.click("#showHint");
        }
        if (name === "Security" && process.env.TEST_SHOTS)
          await page.locator("#options").screenshot({
            path: process.env.TEST_SHOTS + "/settings" + width + ".png",
          });
        await page.focus("#tab" + name);
        await page.keyboard.press("ArrowRight");
      }
      await page.click("#options .close");
    }
    await page.evaluate(() => {
      window.print = () => (document.body.dataset.printed = "yes");
    });
    await page.click("#print");
    await page.waitForSelector("body[data-printed=yes]");
    await page.emulateMedia({ media: "print" });
    assert(await page.isHidden(".comparison"));
    assert.equal(await page.locator("#printPages img").count(), 1);
    assert.equal(
      await page.locator("#printPages img").getAttribute("src"),
      await page.locator(".paper img").getAttribute("src"),
    );
    await page.emulateMedia({ media: "screen" });
    await page.setViewportSize({ width: 1100, height: 1020 });
    await page.setInputFiles("#files", process.env.TEST_SHEET);
    await page.waitForSelector("article:nth-child(2) .region");
    await page.getByRole("button", { name: "Move up" }).click();
    assert.equal(await page.locator(".region").count(), 2);
    await page
      .locator("article")
      .first()
      .getByRole("button", { name: "Edit" })
      .click();
    await page.selectOption("#page", { index: 1 });
    await page.click("#apply");
    await page.waitForSelector("#edit", { state: "hidden" });
    assert.equal(
      await page
        .locator("article:first-child figcaption")
        .first()
        .textContent(),
      "Original · Page 2",
    );
    assert.equal(
      await page
        .locator("article:nth-child(2) figcaption")
        .first()
        .textContent(),
      "Original · Page 1",
    );
    await page.click("#clear");
    assert.equal(await page.locator(".comparison").count(), 0);
    assert.deepEqual(external, []);
    assert.deepEqual(errors, []);
    console.log("Preview, favicon, settings and print isolation passed.");
  } finally {
    await browser.close();
  }
})();
