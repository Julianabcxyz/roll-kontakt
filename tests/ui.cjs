const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const path = require("node:path");
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || "msedge",
    headless: true,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1380, height: 920 },
    });
    page.setDefaultTimeout(3000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    await page.goto(pathToFileURL(path.resolve("index.html")).href);
    assert.deepEqual(errors, []);
    const val = (id) => page.locator("#" + id).inputValue();
    const count = () => page.locator("#rows button").count();
    assert.equal(await count(), 39);
    assert.equal(
      await page.locator("#stats strong").first().innerText(),
      "5,92 %",
    );
    assert.match(await page.locator("#summary").innerText(), /5,51 pe.*7 av 7/);
    require("node:fs").mkdirSync("rk_data", {recursive:true});
    await page.screenshot({ path: "rk_data/desktop.png" });
    await page.keyboard.press("F1");
    assert.ok(await page.locator("dialog").isVisible());
    await page.keyboard.press("Escape");
    await page.locator("#sources").click();
    assert.equal(await page.locator("dialog a").count(), 11);
    await page.keyboard.press("Escape");
    let modes = 0;
    for (const key of await page
      .locator("#study option")
      .evaluateAll((els) => els.map((el) => el.value))) {
      await page.selectOption("#study", key);
      for (const btn of await page.locator("#modes button:enabled").all()) {
        await btn.click();
        modes++;
        assert.ok((await count()) > 0);
        await page.selectOption(
          "#a",
          await page.locator("#a option").last().getAttribute("value"),
        );
        if (await page.isChecked("#lock")) {
          assert.equal(await val("a"), await val("b"));
          assert.ok(await page.isDisabled("#b"));
          await page.uncheck("#lock");
          assert.notEqual(await val("a"), await val("b"));
        }
        if ((await btn.getAttribute("data-mode")) !== "TN")
          assert.notEqual(await val("a"), await val("b"));
        await page.locator("#rows button").first().click();
        assert.ok((await page.locator(".plot").count()) >= 2);
      }
    }
    await page.selectOption("#study", "bcc");
    assert.equal(await count(), 41);
    await page.fill("#query", "no-results");
    assert.equal(await count(), 0);
    assert.ok(await page.isDisabled("#save"));
    await page.fill("#query", "epcam");
    assert.ok((await count()) > 0);
    const [dl] = await Promise.all([
      page.waitForEvent("download"),
      page.click("#save"),
    ]);
    const file = require("fs").readFileSync(await dl.path(), "utf8");
    assert.equal(file.trim().split("\n").length, (await count()) + 1);
    await page.selectOption("#study", "KC");
    await page.setViewportSize({ width: 375, height: 810 });
    await page.screenshot({ path: "rk_data/phone.png", fullPage: true });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    console.log(modes, "study/mode combinations passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
