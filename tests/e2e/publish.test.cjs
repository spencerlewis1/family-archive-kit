// The private website, run in Cloudflare's local emulator: password, lockout, inbox, updates, and older sites.
const { describe, test, before, after } = require("node:test"), assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const h = require("./helpers.cjs");
const PASSWORD = "copper lantern orchard";
let browser, dir;
before(async () => { browser = await h.chromium.launch(); dir = h.families(false); });
after(async () => { await browser.close(); fs.rmSync(dir, { recursive: true, force: true }); });
const cfgOf = (fam) => JSON.parse(fs.readFileSync(path.join(fam, "site/site.json"), "utf8"));
const save = (fam, url) => fs.writeFileSync(path.join(fam, "site/site.json"), JSON.stringify({ ...cfgOf(fam), url }));
const cookie = (r) => (r.headers.get("set-cookie") || "").split(";")[0];
// The emulator passes CF-Connecting-IP on, so each address below acts as a different home.
const login = (url, password, ip = "203.0.113.1") => fetch(url + "/__login", { method: "POST", redirect: "manual", headers: { "CF-Connecting-IP": ip, "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ password }) });

describe("website", { concurrency: 3 }, () => {
for (const shape of ["small", "large"])
  test(`${shape} family from Publish to Continue`, { timeout: 90000 }, async () => {
    const fam = path.join(dir, shape); h.py(["tools/publish.py", fam, "--prepare"]);
    const site = await h.emulate(path.join(fam, "site"), path.join(dir, shape + "-storage")), { url } = site;
    try {
      const cfg = cfgOf(fam), photo = "/media/" + fs.readdirSync(path.join(fam, "site/public/media"))[0], secret = /archive-data|class="pname"|Otto|x1/;
      // 1. Before a password exists nobody can read anything.
      for (const u of ["/", "/index.html", photo, "/__inbox", "/worker.js", "/site.json", "/wrangler.jsonc"]) { const r = await fetch(url + u); assert.equal(r.status, 503, u); assert.doesNotMatch(await r.text(), secret); }

      // 2. The keeper opens the setup link and chooses the password.
      const p = await h.open(browser, h.PHONE, url + "/__setup#wrong-code");
      await p.fill("#p", PASSWORD); await p.fill("#q", PASSWORD); await p.click("form button");
      await p.waitForFunction(() => /already been used or is not valid/.test(document.querySelector("#e").textContent));
      await p.goto("about:blank"); await p.goto(url + "/__setup#" + cfg.setup_code);
      assert.deepEqual(await h.axe(p), []);
      await p.fill("#p", PASSWORD); await p.fill("#q", "different words here"); await p.click("form button");
      assert.match(await p.innerText("#e"), /do not match/);
      await p.fill("#q", PASSWORD); await p.click("form button");
      await p.waitForSelector("#mbtn:visible");
      const again = await fetch(url + "/__setup", { redirect: "manual" }); assert.equal(again.status, 303);
      assert.equal((await fetch(url + "/__setup", { method: "POST", redirect: "manual", body: new URLSearchParams({ code: cfg.setup_code, password: "attacker password" }) })).status, 303);

      // 3. A stranger sees the sign-in page for every address, and nothing else.
      for (const u of ["/", "/index.html", photo, "/anything", "/__inbox", "/__inbox/file/abc/0", "/__setup/../index.html", "//index.html"]) { const r = await fetch(url + u, { headers: { cookie: "fa_session=9999999999999.abc" } }); assert.equal(r.status, 401, u); assert.doesNotMatch(await r.text(), secret); assert.match(r.headers.get("cache-control"), /no-store/); }
      assert.equal((await fetch(url + "/__inbox?all=1", { headers: { Authorization: "Bearer nope" } })).status, 401);

      // 4. Wrong guesses lock out only the guesser.
      let last; for (let i = 0; i < 6; i++) last = await login(url, "guess " + i, "198.51.100.7");
      assert.equal(last.status, 429);
      assert.equal((await login(url, PASSWORD, "198.51.100.7")).status, 429);
      const ok = await login(url, "  " + PASSWORD + " ", "203.0.113.9"); assert.equal(ok.status, 303);
      const c = cookie(ok); assert.match(ok.headers.get("set-cookie"), /HttpOnly; Secure; SameSite=Lax/);
      const home = await fetch(url + "/", { headers: { cookie: c } }); assert.equal(home.status, 200); assert.match(home.headers.get("content-security-policy"), /connect-src 'self'/); assert.match(await home.text(), /archive-data/);
      const pic = await fetch(url + photo, { headers: { cookie: c } }); assert.equal(pic.headers.get("content-type"), "image/jpeg");
      assert.equal((await fetch(url + "/nothing-here", { headers: { cookie: c } })).status, 404);

      // 5. A relative follows a link to one person on a laptop, types a wrong password, then the right one, and lands there.
      const who = shape === "small" ? "otto" : "x1", q = await h.open(browser, h.LAPTOP, url + "/#/person/" + who);
      assert.deepEqual(await h.axe(q), []);
      await q.fill("#p", "nope"); await q.click("form button"); await q.waitForFunction(() => /not right/.test(document.querySelector("#e").textContent));
      assert.deepEqual(await h.axe(q), []);
      await q.check("#s"); assert.equal(await q.getAttribute("#p", "type"), "text");
      await q.fill("#p", PASSWORD); await q.click("form button"); await q.waitForSelector("#nav a"); assert.match(q.url(), new RegExp("person/" + who));
      await h.go(q, "photos"); await q.waitForFunction(() => document.querySelector("#main figure img").naturalWidth > 100);

      // 6. They send two files and a memory; the connection drops once in the middle.
      await h.go(q, "add"); await q.waitForFunction(() => /Send to the family/.test(document.querySelector("#ago").textContent));
      await q.setInputFiles("#afile", [h.file(path.join(h.ROOT, "docs/media/ship-1914.jpg")), { name: "Brief über Łódź.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 letter") }]);
      await q.waitForFunction(() => document.querySelectorAll("#athumbs li").length === 2);
      await q.fill("#anote", "A memory <b>with</b> \"marks\" & ümlauts"); await q.fill("#afrom", "Cousin Zoë");
      let cut = 0; await q.route("**/__inbox/file/*/1?*", (r) => (cut++ ? r.continue() : r.abort()));
      await q.click("#ago"); await q.waitForFunction(() => /connection dropped/i.test(document.querySelector("#amsg").textContent));
      save(fam, url); assert.match(h.py(["tools/inbox.py", fam]), /0 new, 0 waiting/);            // half-sent: not handed over yet
      await q.click("#ago"); await q.waitForSelector("#thanks");
      await q.waitForFunction(() => /Cousin Zoë/.test(document.querySelector("#ainbox").textContent));

      // 7. Continue collects it once, sorts it, and the website hears about it.
      let out = h.py(["tools/inbox.py", fam]); assert.match(out, /1 new, 1 waiting/); assert.match(out, /Cousin Zoë/); assert.doesNotMatch(out, /INCOMPLETE/);
      const id = fs.readdirSync(path.join(fam, "inbox")).find((x) => x !== "done"), files = fs.readdirSync(path.join(fam, "inbox", id));
      assert.equal(files.length, 3); assert.equal(fs.readFileSync(path.join(fam, "inbox", id, files.find((f) => /pdf$/.test(f))), "utf8"), "%PDF-1.4 letter");
      h.py(["tools/inbox.py", fam, "--done", id]);
      assert.deepEqual((await (await fetch(url + "/__inbox", { headers: { cookie: c } })).json()).items, []);
      assert.match(h.py(["tools/inbox.py", fam]), /0 new, 0 waiting/);

      // 8. Limits: files that are empty or too large, someone signed in who is not the keeper, another website.
      const j = (o) => ({ method: "POST", headers: { cookie: c, "Content-Type": "application/json", ...o }, body: JSON.stringify({ from: "x", note: "y" }) });
      assert.equal((await fetch(url + "/__inbox", j({ Origin: "https://evil.example" }))).status, 403);
      const it = await (await fetch(url + "/__inbox", j({}))).json(), put = (b) => fetch(url + "/__inbox/file/" + it.id + "/0?name=a", { method: "PUT", headers: { cookie: c }, body: b });
      assert.equal((await put(Buffer.alloc(0))).status, 400); assert.equal((await put(Buffer.alloc(8 * 1024 * 1024 + 1))).status, 413); assert.equal((await put(Buffer.alloc(8 * 1024 * 1024, 7))).status, 200);
      assert.equal((await fetch(url + "/__inbox/done/" + it.id, { method: "POST", headers: { cookie: c } })).status, 404);
      const back = Buffer.from(await (await fetch(url + "/__inbox/file/" + it.id + "/0", { headers: { cookie: c } })).arrayBuffer()); assert.ok(back.length === 8 * 1024 * 1024 && back.every((b) => b === 7));

      // 9. A saved copy made from the website holds its photographs, and signing out signs out.
      await h.go(q, "about"); const copy = await h.download(q, () => q.click("#dl")); assert.match(fs.readFileSync(copy, "utf8"), /data:image\/jpeg;base64/);
      await q.click('a[href="/__logout"]'); await q.waitForSelector("#p");
      assert.deepEqual(q.problems.filter((x) => !/ERR_FAILED/.test(x)), []); assert.deepEqual(p.problems, []);
    } finally { await site.stop(); }

    // 10. A new password: the old one stops working, and every device is signed out.
    h.py(["tools/publish.py", fam, "--prepare", "--new-password"]);
    const two = await h.emulate(path.join(fam, "site"), path.join(dir, shape + "-storage"));
    try {
      assert.equal((await login(two.url, PASSWORD)).status, 303);             // still works until the new one is chosen
      const old = cookie(await login(two.url, PASSWORD));
      const s = await fetch(two.url + "/__setup", { method: "POST", redirect: "manual", body: new URLSearchParams({ code: cfgOf(fam).setup_code, password: "brand new password" }) });
      assert.equal(s.status, 303);
      assert.equal((await login(two.url, PASSWORD)).status, 401); assert.equal((await login(two.url, "brand new password")).status, 303);
      assert.equal((await fetch(two.url + "/", { headers: { cookie: old } })).status, 401);
    } finally { await two.stop(); }
  });

test("a site published with the first version of the kit keeps its password and its inbox", { timeout: 60000 }, async () => {
  const fam = path.join(dir, "tangled"), store = path.join(dir, "old-storage"), site = path.join(fam, "site");
  h.py(["tools/publish.py", fam, "--prepare"]);
  const now = fs.readFileSync(path.join(site, "worker.js")); fs.copyFileSync(path.join(h.ROOT, "tests/fixtures/worker-first-version.js"), path.join(site, "worker.js"));
  const was = await h.emulate(site, store); let c;
  try {
    c = cookie(await fetch(was.url + "/__setup", { method: "POST", redirect: "manual", body: new URLSearchParams({ code: cfgOf(fam).setup_code, password: PASSWORD }) }));
    const it = await (await fetch(was.url + "/__inbox", { method: "POST", headers: { cookie: c, "Content-Type": "application/json" }, body: JSON.stringify({ from: "Old friend", note: "hello" }) })).json();
    assert.equal((await fetch(was.url + "/__inbox/file/" + it.id + "?name=a.txt", { method: "PUT", headers: { cookie: c }, body: "text" })).status, 200);
  } finally { await was.stop(); }
  fs.writeFileSync(path.join(site, "worker.js"), now);
  const is = await h.emulate(site, store);
  try {
    assert.equal((await fetch(is.url + "/", { headers: { cookie: c } })).status, 200);       // relatives stay signed in
    assert.equal((await login(is.url, PASSWORD)).status, 303);
    save(fam, is.url); assert.match(h.py(["tools/inbox.py", fam]), /1 new, 1 waiting[\s\S]*Old friend/);
  } finally { await is.stop(); }
});
});
