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
    const pressed = (selector) => page.locator(selector).getAttribute("aria-pressed");
    const selected = () => page.locator("#focus").innerText();
    const canvas = page.locator("#scatter3d");
    const points = page.locator("#comparison circle[data-gene]");
    async function checkComparison() {
      const expected = await count();
      await page.waitForFunction(
        (n) => document.querySelectorAll("#comparison circle[data-gene]").length === n,
        expected,
      );
      const genes = await points.evaluateAll((els) => els.map((p) => p.dataset.gene));
      const listed = await page.locator("#rows button").evaluateAll((els) =>
        els.map((el) => el.dataset.gene),
      );
      assert.deepEqual(genes.sort(), listed.sort());
      assert.equal(
        await page.locator('#comparison circle[aria-pressed="true"]').getAttribute("data-gene"),
        await selected(),
      );
      assert.ok(await points.evaluateAll((els) => els.every((p) =>
        ["cx", "cy", "r"].every((name) => p.hasAttribute(name) &&
          Number.isFinite(Number(p.getAttribute(name)))) && p.r.baseVal.value > 0,
      )));
    }
    async function checkLayout() {
      const overflow = await page.evaluate(() => {
        const width = document.documentElement.clientWidth;
        return [...document.querySelectorAll("#scatter3d, #comparison, #matrixScroll, #modes, .fieldTools button")]
          .filter((el) => {
            const rect = el.getBoundingClientRect();
            return rect.width < 1 || rect.height < 1 || rect.left < -1 || rect.right > width + 1;
          })
          .map((el) => el.id);
      });
      assert.deepEqual(overflow, []);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      // The controls take the full row for hit testing. Measure the text itself.
      const cramped = await page.evaluate(() => {
        const violations = [];
        for (const bar of document.querySelectorAll('.controls, .row.labels, .detail > section > .bar')) {
          const bounds = bar.getBoundingClientRect();
          const walker = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT);
          const range = document.createRange();
          while (walker.nextNode()) {
            const text = walker.currentNode;
            if (!text.textContent.trim() || text.parentElement.closest('option, svg')) continue;
            range.selectNodeContents(text);
            const box = range.getBoundingClientRect();
            if (!box.height) continue;
            const inset = Math.min(box.top - bounds.top, bounds.bottom - box.bottom,
              box.left - bounds.left, bounds.right - box.right);
            if (inset < 7.5) violations.push([text.textContent, inset]);
          }
        }
        return violations;
      });
      assert.deepEqual(cramped, []);
    }
    assert.equal(await count(), 39);
    assert.equal(
      await page.locator("#stats strong").first().innerText(),
      "5,92 %",
    );
    assert.match(await page.locator("#summary").innerText(), /5,51 pe.*7 av 7/);
    require("node:fs").mkdirSync("rk_data", { recursive: true });
    assert.match(await page.locator("#fieldMeta").innerText(), /t-SNE/i);
    await checkComparison();
    await checkLayout();
    await page.screenshot({ path: "rk_data/desktop.png" });
    await page.keyboard.press("F1");
    assert.ok(await page.locator("dialog").isVisible());
    await page.keyboard.press("Escape");
    await page.locator("#sources").click();
    assert.equal(await page.locator("dialog a").count(), 11);
    await page.keyboard.press("Escape");

    // Keyboard exploration in the heatmap previews cells before Enter selects one.
    await page.mouse.move(1, 1);
    await page.locator("#matrix").focus();
    const initial = await selected();
    const column = Number(await page.locator("#matrix .cursor").getAttribute("data-x"));
    const dx = column > 0 ? -1 : 1;
    const target = await page.locator("#rows button").nth(column + dx).getAttribute("data-gene");
    await page.keyboard.press(dx < 0 ? "ArrowLeft" : "ArrowRight");
    assert.equal(await selected(), initial);
    assert.equal(await page.locator("#readout b").innerText(), target);
    await page.keyboard.press("Enter");
    assert.equal(await selected(), target);
    await page.click("#expand");
    assert.equal(await pressed("#expand"), "true");
    await page.keyboard.press("Escape");
    assert.equal(await pressed("#expand"), "false");

    // Exercise the actual rendered canvas, not just the state of its toolbar.
    await page.click("#fieldExpand");
    assert.equal(await pressed("#fieldExpand"), "true");
    assert.equal(await pressed("#expand"), "false");
    await page.mouse.move(1, 1);
    await canvas.focus();
    const originalFrame = await canvas.screenshot();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowRight");
    assert.equal(await selected(), target);
    assert.ok(!originalFrame.equals(await canvas.screenshot()), "Camera did not move");
    await page.click("#fieldReset");
    for (const mode of ["sample", "gene", "cluster"]) {
      const button = '#colorBy button[data-color="' + mode + '"]';
      await page.click(button);
      assert.equal(await pressed(button), "true");
      assert.equal(await page.locator('#colorBy [aria-pressed="true"]').count(), 1);
    }
    const clusters = page.locator("#fieldLegend button");
    assert.ok(await clusters.count() > 1);
    await clusters.first().click();
    assert.equal(await clusters.first().getAttribute("aria-pressed"), "true");
    await clusters.first().click();
    assert.equal(await clusters.first().getAttribute("aria-pressed"), "false");
    await page.click("#fieldAuto");
    assert.equal(await pressed("#fieldAuto"), "true");
    await page.click("#fieldAuto");
    assert.equal(await pressed("#fieldAuto"), "false");
    await page.keyboard.press("Escape");
    assert.equal(await pressed("#fieldExpand"), "false");
    assert.equal(await selected(), target);
    const other = page.locator('#comparison circle[aria-pressed="false"]').first();
    const pointGene = await other.getAttribute("data-gene");
    await other.press("Enter");
    assert.equal(await selected(), pointGene);
    assert.equal(await page.locator('#rows button[aria-pressed="true"]').getAttribute("data-gene"), pointGene);

    let modes = 0;
    for (const key of await page
      .locator("#study option")
      .evaluateAll((els) => els.map((el) => el.value))) {
      await page.selectOption("#study", key);
      assert.equal(await page.locator("#colorBy").isVisible(), ["KC", "alla", "bcc"].includes(key));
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
        await checkComparison();
      }
    }
    assert.equal(modes, 25);
    await page.selectOption("#study", "bcc");
    assert.equal(await count(), 41);
    await page.fill("#query", "no-results");
    assert.equal(await count(), 0);
    assert.ok(await page.isDisabled("#save"));
    await page.fill("#query", "epcam");
    assert.ok((await count()) > 0);
    await checkComparison();
    const [dl] = await Promise.all([
      page.waitForEvent("download"),
      page.click("#save"),
    ]);
    const file = require("fs").readFileSync(await dl.path(), "utf8");
    assert.equal(file.trim().split("\n").length, (await count()) + 1);
    await page.selectOption("#study", "KC");
    await page.setViewportSize({ width: 1024, height: 768 });
    await checkLayout();
    await page.setViewportSize({ width: 375, height: 810 });
    await page.screenshot({ path: "rk_data/phone.png", fullPage: true });
    await checkLayout();
    await page.setViewportSize({ width: 320, height: 750 });
    await checkLayout();
    await page.setViewportSize({ width: 375, height: 810 });
    await page.selectOption("#study", "GSE141526");
    await checkLayout();
    assert.deepEqual(errors, []);
    console.log(modes, "study/mode combinations passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
