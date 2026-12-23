// Automatic accessibility checks (axe) on every kind of page. These find many problems, not all of them.
const { test, before, after } = require("node:test"), assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const h = require("./helpers.cjs");
let browser, dir, docs;
before(async () => { browser = await h.chromium.launch(); dir = h.families(); docs = await h.serve(path.join(h.ROOT, "docs")); });
after(async () => { await browser.close(); docs.close(); fs.rmSync(dir, { recursive: true, force: true }); });

for (const [device, options] of [["laptop", h.LAPTOP], ["phone", h.PHONE]]) {
  test(`example archive on a ${device}`, async () => {
    const p = await h.open(browser, { ...options, reducedMotion: "reduce" }, docs.url);
    const bad = {}, look = async (name) => { const v = await h.axe(p); if (v.length) bad[name] = v; };
    await look("viewer front page");
    await p.click("#ex"); await p.waitForFunction(() => document.querySelector("#nav a"));
    for (const r of ["", "people", "person/nora_byrne", "person/alex_marlowe", "tree", "atlas", "timeline", "photos", "stories", "stories/nora-crossing", "sources", "source/harold-birth-1921", "questions", "about", "add", "nowhere"]) { await h.go(p, r); await look("/" + r); }
    await h.go(p, "photos"); await p.locator("[data-pic]").first().click(); await look("picture viewer"); await p.keyboard.press("Escape");
    if (device === "phone") { await p.click("#mbtn"); await look("open menu"); }
    assert.deepEqual(bad, {});
  });
  test(`copy page and unusual families on a ${device}`, async () => {
    const bad = {}, p = await h.open(browser, options, docs.url + "/start.html");
    const look = async (q, name) => { const v = await h.axe(q); if (v.length) bad[name] = v; };
    await look(p, "start.html");
    for (const s of ["tiny", "world", "tangled", "large"]) {
      const q = await h.open(browser, { ...options, reducedMotion: "reduce" }, h.page(dir, s));
      for (const r of ["", "people", "tree", "atlas", "timeline"]) { await h.go(q, r); await look(q, s + "/" + r); }
      await q.context().close();
    }
    assert.deepEqual(bad, {});
  });
}
test("text can be enlarged to 200% on a small laptop without anything going missing", async () => {
  const p = await h.open(browser, { viewport: { width: 640, height: 400 } }, h.page(dir, "small"));
  for (const r of ["", "people", "person/otto", "tree", "atlas", "about", "add"]) {
    await h.go(p, r);
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), r);
  }
});
