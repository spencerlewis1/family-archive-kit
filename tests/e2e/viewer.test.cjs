// Every page of the finished archive, for every invented family, on a laptop and a phone.
const { describe, test, before, after } = require("node:test"), assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const h = require("./helpers.cjs");
const PAGES = ["", "people", "tree", "atlas", "timeline", "photos", "stories", "sources", "questions", "about", "add", "nowhere", "person/nobody", "story/none", "source/none"];
let browser, dir, docs;
before(async () => { browser = await h.chromium.launch(); dir = h.families(); docs = await h.serve(path.join(h.ROOT, "docs")); });
after(async () => { await browser.close(); docs.close(); fs.rmSync(dir, { recursive: true, force: true }); });

describe("viewer", { concurrency: 3 }, () => {
for (const shape of h.SHAPES) for (const [device, options] of [["laptop", h.LAPTOP], ["phone", h.PHONE]])
  test(`${shape} family on a ${device}: no errors, nothing off the edge`, async () => {
    const p = await h.open(browser, options, h.page(dir, shape));
    const data = JSON.parse(fs.readFileSync(path.join(dir, shape, "archive.json"), "utf8"));
    const some = data.people.filter((x, i) => i < 12 || i % 40 === 0).map((x) => "person/" + x.id);
    for (const r of [...PAGES, ...some, ...data.people.slice(0, 6).map((x) => "tree/" + x.id), ...data.stories.map((s) => "stories/" + s.id), "source/family"]) {
      await h.go(p, r);
      const s = await p.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, h1: document.querySelectorAll("#main h1").length, bad: /undefined|NaN|\[object/.test(document.querySelector("#main").innerHTML.replace(/data:[^"]+/g, "")) }));
      assert.ok(s.over <= 0, `${r} is ${s.over}px too wide`);
      assert.equal(s.h1, 1, `${r} needs exactly one main heading`);
      assert.ok(!s.bad, `${r} shows undefined, NaN or [object]`);
    }
    assert.deepEqual(p.problems, []);
    await p.context().close();
  });

test("living people show only a name", async () => {
  const p = await h.open(browser, h.LAPTOP, h.page(dir, "small"));
  await h.go(p, "person/sam");
  const t = await p.innerText("#main");
  assert.match(t, /Living/); assert.doesNotMatch(t, /\b(19|20)\d\d\b(?!–)/m.test(t.replace(/Lee Ashdown.*|Vera.*|Otto.*/g, "")) ? /./ : /$^/);
});

test("the Viewer hides living people's details even in a file nobody checked", async () => {
  const d = JSON.parse(fs.readFileSync(path.join(dir, "small", "archive.json"), "utf8"));
  Object.assign(d.people[0], { born: { date: "1961-07-31", place: "SECRETTOWN" }, bio: "SECRET life", facts: [{ label: "x", text: "SECRET", grade: "D", sources: ["family"] }] });
  d.people.push({ id: "young", name: "Young Ashdown", sex: "U", living: false, born: { date: "1990" }, bio: "SECRET too" });
  d.media.push({ id: "s", title: "SECRET photo", people: ["sam"], url: "https://example.com" });
  const p = await h.open(browser, h.LAPTOP, docs.url);
  await p.setInputFiles("#file", { name: "archive.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(d)) });
  await p.waitForSelector("#nav a");
  for (const r of ["person/sam", "person/young", "photos", "timeline", "atlas", "people"]) { await h.go(p, r); assert.doesNotMatch(await p.content(), /SECRET/); }
  await h.go(p, "about");
  for (const b of ["#dl", "#dj"]) assert.doesNotMatch(fs.readFileSync(await h.download(p, () => p.click(b)), "utf8"), /SECRET|1961-07/);
});

test("the Viewer opens an archive with its photographs, and explains files it cannot open", async () => {
  const p = await h.open(browser, h.PHONE, docs.url), text = fs.readFileSync(path.join(dir, "small", "archive.json"), "utf8");
  assert.equal(await p.isVisible("#mbtn"), false, "a menu with nothing in it");
  const pick = (name, body) => p.setInputFiles("#file", { name, mimeType: "text/plain", buffer: Buffer.from(body) });
  for (const [body, words] of [["{\"people\": [", /missing or was changed/], ["hello", /does not look like/], ["{\\rtf1 x}", /plain text/], ["{\"a\":1}", /not a family archive/]]) {
    await pick("archive.json", body);
    await p.waitForFunction((w) => new RegExp(w).test(document.querySelector("#wmsg").textContent), words.source);
  }
  await p.setInputFiles("#file", [path.join(dir, "small", "archive.json"), path.join(dir, "small", "media", "street.jpg")]);
  await p.waitForSelector("#mbtn:visible");
  await h.go(p, "photos");
  await p.waitForFunction(() => { const i = document.querySelector("#main figure img"); return i && i.naturalWidth > 100; });
  await p.click("#other");
  await pick("archive (1).json.txt", "\ufeff```json\n" + text + "\n```");          // saved from a chat by Notepad
  await p.waitForSelector("#mbtn:visible");
  assert.deepEqual(p.problems, []);
});

test("the link to the example opens the example", async () => {
  const p = await h.open(browser, h.LAPTOP, docs.url + "/#example");
  await p.waitForSelector("#nav a");
  assert.match(await p.title(), /Marlowe/);
  await h.go(p, "photos");
  await p.waitForFunction(() => [...document.querySelectorAll("#main figure img")].slice(0, 3).every((i) => i.naturalWidth > 100));
  assert.deepEqual(p.problems, []);
});

test("links inside a page stay on the page", async () => {
  const p = await h.open(browser, h.LAPTOP, h.page(dir, "small"));
  await h.go(p, "person/otto");
  await p.locator("a,button", { hasText: /^Records \(/ }).click();
  assert.match(p.url(), /person\/otto$/);
  await h.go(p, "atlas");
  await p.locator("svg.map [data-go]").first().focus();
  await p.keyboard.press("Enter");
  assert.match(p.url(), /atlas$/);
  assert.equal(await p.evaluate(() => document.activeElement.id), "pl0");
  await p.reload();
  await p.keyboard.press("Tab");
  await p.keyboard.press("Enter");                       // "Skip to the content"
  assert.match(p.url(), /atlas$/);
  assert.equal(await p.evaluate(() => document.activeElement.id), "main");
});

test("phone menu and picture viewer work with a keyboard and give the place back", async () => {
  const p = await h.open(browser, h.PHONE, h.page(dir, "large"));
  await p.click("#mbtn");
  assert.equal(await p.getAttribute("#mbtn", "aria-expanded"), "true");
  await p.keyboard.press("Escape");
  assert.equal(await p.evaluate(() => document.activeElement.id), "mbtn");
  await h.go(p, "photos");
  const pic = p.locator("[data-pic]").nth(1);
  await pic.focus(); await p.keyboard.press("Enter");
  assert.match(await p.innerText("dialog"), /2 of 60/);
  await p.keyboard.press("ArrowRight");
  assert.match(await p.innerText("dialog"), /3 of 60/);
  await p.keyboard.press("Escape");
  await p.waitForFunction(() => !document.querySelector("dialog") && document.activeElement.dataset.pic === "1");
});

test("searching finds names in any alphabet; the large family opens quickly", async () => {
  const p = await h.open(browser, h.LAPTOP, h.page(dir, "world"));
  for (const [q, name] of [["łukasz", "Łukasz"], ["山田", "山田"], ["polly", "Polly"]]) {
    await p.fill("#gs", q);
    await p.waitForFunction((n) => { const l = document.querySelectorAll("#plist a"); return l.length > 0 && [...l].every((a) => a.textContent.includes(n)) && l.length < 4; }, name);
  }
  const t = Date.now(), b = await h.open(browser, h.LAPTOP, h.page(dir, "large"));
  for (const r of ["people", "tree", "timeline", "sources"]) await h.go(b, r);
  assert.ok(Date.now() - t < 8000, "took " + (Date.now() - t) + " ms");
});
});
