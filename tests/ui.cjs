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
      offline: true,
      viewport: { width: 1380, height: 920 },
    });
    page.setDefaultTimeout(3000);
    const errors = [];
    page.on("request", (req) => {
      if (/^https?:/.test(req.url())) errors.push("Unexpected network request " + req.url());
    });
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
      const heatmap = await page.locator("#matrix .tile").evaluateAll((tiles) =>
        tiles.length > 0 && tiles.every((tile) => tile.offsetWidth >= 4 && tile.offsetHeight >= 6 &&
          getComputedStyle(tile).backgroundColor.startsWith("rgb(")),
      );
      assert.ok(heatmap, "Matrix needs visible, colored cells");
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      // Full-height tabs and beveled controls have deliberately tight vertical
      // padding. Check the actual text against its enclosing panel on all sides.
      const clipped = await page.evaluate(() => {
        const violations = [];
        const panels = ".controls, .row.labels, .bar, .menuLine, #stats>div, .selection, .mapFoot";
        const range = document.createRange();
        for (const panel of document.querySelectorAll(panels)) {
          const bounds = panel.getBoundingClientRect();
          const walk = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT);
          while (walk.nextNode()) {
            const text = walk.currentNode;
            if (!text.textContent.trim() || text.parentElement.closest("option, svg, .srOnly")) continue;
            range.selectNodeContents(text);
            const rect = range.getBoundingClientRect();
            if (!rect.height) continue;
            const inset = Math.min(rect.top - bounds.top, bounds.bottom - rect.bottom,
              rect.left - bounds.left, bounds.right - rect.right);
            if (inset < 1.5) violations.push([text.textContent, inset]);
          }
        }
        return violations;
      });
      assert.deepEqual(clipped, []);
    }
    async function checkDesktop() {
      const box = (selector) => page.locator(selector).boundingBox();
      const [header, controls, main, field, matrix, chart, footer] = await Promise.all(
        ["header", ".controls", "main", ".field3d", ".matrix", ".correlation", "footer"].map(box),
      );
      const bottom = (rect) => rect.y + rect.height;
      const right = (rect) => rect.x + rect.width;
      assert.ok(bottom(header) <= controls.y + 1 && bottom(controls) <= main.y + 1);
      for (const panel of [field, matrix, chart, await box(".list"), await box(".distribution")]) {
        assert.ok(panel.y >= main.y - 1 && panel.height > 100);
        assert.ok(bottom(panel) <= page.viewportSize().height + 1, "Panel below the fold");
        assert.ok(bottom(panel) <= footer.y + 1, "Panel overlaps footer");
      }
      for (const panel of [matrix, chart]) {
        assert.ok(right(field) <= panel.x + 1, "3D view overlaps a right-hand panel");
        const fraction = field.width / (field.width + panel.width);
        assert.ok(fraction >= 0.55 && fraction <= 0.65, "Expected a 60/40 split");
      }
      assert.ok(bottom(matrix) <= chart.y + 1, "Matrix must sit above comparison");
      assert.ok(field.y < bottom(matrix) && bottom(field) > chart.y);
      const light = await page.locator("main").evaluate((el) => {
        for (let node = el; node; node = node.parentElement) {
          const color = getComputedStyle(node).backgroundColor;
          if (color === "rgba(0, 0, 0, 0)") continue;
          const [r, g, b] = color.match(/[0-9.]+/g).map(Number);
          return 0.2126 * r + 0.7152 * g + 0.0722 * b > 180;
        }
        return true; // Default white browser canvas.
      });
      assert.ok(light, "Expected a light workspace");
      assert.match(await page.locator("footer").innerText(), /forskning/i);
      assert.match(await page.locator("footer").innerText(), /diagnos/i);
    }
    async function readExport() {
      const [dl] = await Promise.all([page.waitForEvent("download"), page.click("#save")]);
      const file = require("node:fs").readFileSync(await dl.path(), "utf8");
      const [head, ...rows] = file.trim().split(/\r?\n/).map((line) =>
        line.slice(1, -1).split('";"').map((v) => v.replaceAll('""', '"')),
      );
      assert.deepEqual(head, [
        "Studie", "Urval", "Prov_A", "Typ_A", "Prov_B", "Typ_B", "Parat", "Gen",
        "A", "B", "A_minus_B", "Enhet", "Antal_A", "Celler_A", "Antal_B", "Celler_B",
      ]);
      const ordered = await page.locator("#rows button").evaluateAll((rows) =>
        rows.map((row) => row.dataset.gene),
      );
      assert.deepEqual(rows.map((row) => row[7]), ordered);
      const [a, b] = await Promise.all([val("a"), val("b")]);
      return rows.map((values) => {
        assert.equal(values.length, head.length);
        const row = Object.fromEntries(head.map((key, i) => [key, values[i]]));
        assert.equal(row.Prov_A, a);
        assert.equal(row.Prov_B, b);
        for (const name of ["A", "B", "A_minus_B"]) {
          assert.match(row[name], /^-?\d+,\d+$/);
          row[name] = Number(row[name].replace(",", "."));
        }
        assert.ok(Math.abs(row.A - row.B - row.A_minus_B) < 0.000002);
        return row;
      });
    }
    async function checkControlFirst(adjacent) {
      assert.equal(await pressed('#modes button[data-mode="NT"]'), "true");
      const control = adjacent ? /intill/i : /normal|frisk/i;
      assert.match(await page.locator("#a option:checked").innerText(), control);
      assert.match(await page.locator("#b option:checked").innerText(), /tumör|cancer/i);
    }
    assert.equal(await count(), 39);
    await checkControlFirst(false);
    const [normal, tumour, difference] = await page.locator("#stats strong").allInnerTexts();
    assert.match(normal, /^1,33\s*%$/);
    assert.match(tumour, /^5,92\s*%$/);
    assert.match(difference, /^[−-]4,59/);
    assert.match(await page.locator("#summary").innerText(), /[−-]5,51\s*pe.*B högre.*7 av 7/i);
    const p1 = (await readExport()).find((row) => row.Gen === "EPCAM + CDH3");
    assert.equal(p1.Prov_A, "P1");
    assert.equal(p1.Parat, "Ja");
    assert.match(p1.Typ_A, /normal|frisk/i);
    assert.match(p1.Typ_B, /tumör|cancer/i);
    assert.equal(p1.Enhet, "% / differens i pe");
    assert.deepEqual([p1.Antal_A, p1.Celler_A, p1.Antal_B, p1.Celler_B], ["10", "751", "63", "1064"]);
    assert.ok(Math.abs(p1.A - 100 * 10 / 751) < 1e-6);
    assert.ok(Math.abs(p1.B - 100 * 63 / 1064) < 1e-6);
    assert.ok(p1.A_minus_B < 0);
    require("node:fs").mkdirSync("rk_data", { recursive: true });
    assert.match(await page.locator("#fieldMeta").innerText(), /t-SNE/i);
    await checkComparison();
    await checkLayout();
    await checkDesktop();
    await page.screenshot({ path: "rk_data/desktop.png" });
    await page.click('#menus [data-menu="view"]');
    await page.locator("#popup button").filter({hasText:"Förstora matrisen"}).click();
    assert.equal(await pressed("#expand"), "true");
    await page.keyboard.press("Escape");
    await page.keyboard.press("Alt+a");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    assert.ok(await page.locator("#query:focus").count());
    await page.click("#method");
    assert.match(await page.locator("#methodTitle").innerText(), /GSE144236/);
    await page.keyboard.press("Escape");
    await page.keyboard.press("/");
    assert.ok(await page.locator("#query:focus").count());
    await page.keyboard.press("F1");
    assert.ok(await page.locator("dialog").isVisible());
    assert.ok(await page.locator("dialog p").first().evaluate((el) => parseFloat(getComputedStyle(el).fontSize) >= 14));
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
    await page.locator('#matrix .tile[data-y="3"][data-x="1"]').click();
    assert.equal(await val("a"), "P2");
    assert.equal(await val("b"), "P2");
    assert.match(await page.locator("#readout").innerText(), /P2 · B/);
    await page.locator("#chart .plot").first().click();
    assert.equal(await val("a"), "P1");
    assert.equal(await val("b"), "P1");
    await page.locator("#rows button").filter({hasText: target.replaceAll(" ", "")}).first().click();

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
    assert.equal(await pressed('#colorBy button[data-color="gene"]'), "true");
    assert.equal(await page.locator('#rows button[aria-pressed="true"]').getAttribute("data-gene"), pointGene);

    let modes = 0;
    for (const key of await page
      .locator("#study option")
      .evaluateAll((els) => els.map((el) => el.value))) {
      await page.selectOption("#study", key);
      const mapped = ["KC", "alla", "bcc"].includes(key);
      assert.equal(await page.locator("#colorBy").isVisible(), mapped);
      if (mapped) {
        await checkControlFirst(false);
        await page.click('#colorBy button[data-color="sample"]');
        const point = page.locator('#comparison circle[aria-pressed="false"]').first();
        const name = await point.getAttribute("data-gene");
        await point.press("Enter");
        assert.equal(await pressed('#colorBy button[data-color="gene"]'), "true");
        assert.equal(await selected(), name);
        assert.equal(await page.locator('#rows button[aria-pressed="true"]').getAttribute("data-gene"), name);
      }
      if (["BCC", "SCC", "GSE141526"].includes(key)) {
        await checkControlFirst(true);
        const bulk = key !== "GSE141526";
        const rows = await readExport();
        for (const row of rows) {
          assert.match(row.Typ_A, /intill/i);
          assert.match(row.Typ_B, /tumör|cancer/i);
          assert.equal(row.Parat, bulk ? "Ja" : "Nej");
          assert.equal(row.Enhet, bulk ? "log2(CPM+1)" : "% / differens i pe");
          if (bulk) assert.deepEqual([row.Antal_A, row.Celler_A, row.Antal_B, row.Celler_B], ["", "", "", ""]);
        }
        if (key === "BCC") {
          const alcam = rows.find((row) => row.Gen === "ALCAM");
          assert.equal(alcam.Prov_A, "V01");
          assert.ok(Math.abs(alcam.A - 5.546440578) < 1e-6);
          assert.ok(Math.abs(alcam.B - 9.491000955) < 1e-6);
        }
      }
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
        if ((await btn.getAttribute("data-mode")) !== "NT")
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
    const filtered = await readExport();
    assert.ok(filtered.every((row) => row.Gen.includes("EPCAM")));
    await page.selectOption("#study", "KC");
    await page.setViewportSize({ width: 1024, height: 768 });
    await checkLayout();
    await checkDesktop();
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
