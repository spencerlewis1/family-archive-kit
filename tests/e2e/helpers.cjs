// Shared by the browser tests. Every family used here is invented (see tests/families.py).
const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs"), os = require("node:os"), path = require("node:path"), http = require("node:http"), net = require("node:net");
const { pathToFileURL } = require("node:url");
const { chromium } = require("playwright");
if (process.platform === "linux" && !/utf-?8/i.test(process.env.LC_ALL || process.env.LANG || "")) process.env.LC_ALL = "C.UTF-8";   // or Chromium cannot save a file called "Łuczak"
const ROOT = path.join(__dirname, "..", ".."), PY = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const SHAPES = ["tiny", "small", "world", "tangled", "modern", "large"];
const PHONE = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, LAPTOP = { viewport: { width: 1280, height: 800 } };

const temp = () => fs.mkdtempSync(path.join(os.tmpdir(), "family-test-"));
function py(args, okCodes = [0]) {
  const r = spawnSync(PY, args, { cwd: ROOT, encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  if (!okCodes.includes(r.status)) throw new Error(args.join(" ") + "\n" + r.stdout + r.stderr);
  return r.stdout + r.stderr;
}
/** Writes all invented families and builds each one. Returns the folder. */
function families(build = true) {
  const dir = temp();
  py(["tests/families.py", dir]);
  if (build) for (const s of SHAPES) py(["tools/build.py", path.join(dir, s)]);
  return dir;
}
const page = (dir, shape) => pathToFileURL(path.join(dir, shape, "archive.html")).href;

/** A new browser page that fails the test on any script error or any request to another site. */
async function open(browser, options, url) {
  const ctx = await browser.newContext({ acceptDownloads: true, ...options }), p = await ctx.newPage(), problems = [];
  p.on("pageerror", (e) => problems.push("script error: " + e.message));
  p.on("console", (m) => { if (m.type() === "error" && /Content Security Policy/.test(m.text())) problems.push(m.text()); });
  p.on("request", (r) => { if (/^https?:/.test(r.url()) && !/^http:\/\/(localhost|127\.0\.0\.1)/.test(r.url())) problems.push("outside request: " + r.url()); });
  p.problems = problems; p.setDefaultTimeout(12000);
  if (url) await p.goto(url);
  return p;
}
async function go(p, route) {
  await p.evaluate((r) => { location.hash = "#/" + r; }, route);
  await p.waitForFunction((r) => decodeURIComponent(location.hash) === "#/" + r && document.querySelector("#main h1"), route);
}
/** Files on disk and invented ones together, for setInputFiles. */
const file = (f, type = "image/jpeg") => ({ name: path.basename(f), mimeType: type, buffer: fs.readFileSync(f) });
async function download(p, click) {
  const [d] = await Promise.all([p.waitForEvent("download"), click()]);
  const to = path.join(temp(), d.suggestedFilename());
  await d.saveAs(to);
  return to;
}
function freePort() { return new Promise((ok) => { const s = net.createServer().listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => ok(port)); }); }); }
/** A plain web server for a folder, like GitHub Pages or any free host. */
function serve(dir) {
  const types = { ".html": "text/html", ".json": "application/json", ".jpg": "image/jpeg", ".txt": "text/plain" };
  return new Promise((ok) => {
    const s = http.createServer((q, r) => {
      const f = path.join(dir, decodeURIComponent(new URL(q.url, "http://x").pathname).replace(/\/$/, "/index.html"));
      if (!f.startsWith(dir) || !fs.existsSync(f)) { r.writeHead(404).end(); return; }
      r.writeHead(200, { "Content-Type": types[path.extname(f)] || "application/octet-stream" }).end(fs.readFileSync(f));
    }).listen(0, "127.0.0.1", () => ok({ url: "http://localhost:" + s.address().port, close: () => { s.closeAllConnections(); s.close(); } }));
  });
}
/** Runs a prepared site folder in Cloudflare's local emulator. */
async function emulate(site, storage) {
  const port = await freePort(), url = "http://localhost:" + port, bin = path.join(path.dirname(require.resolve("wrangler/package.json")), "bin", "wrangler.js");
  const c = spawn(process.execPath, [bin, "dev", "--port", String(port), "--inspector-port", String(await freePort()), "--persist-to", storage, "--local", "--show-interactive-dev-session=false"],
    { cwd: site, env: { ...process.env, WRANGLER_SEND_METRICS: "false", CI: "1" }, detached: process.platform !== "win32" });
  let log = ""; c.stdout.on("data", (b) => { log += b; }); c.stderr.on("data", (b) => { log += b; });
  const stop = () => new Promise((ok) => { c.once("exit", ok); try { process.kill(process.platform === "win32" ? c.pid : -c.pid, "SIGTERM"); } catch (e) { ok(); } });
  for (let i = 0; i < 240; i++) {
    if (c.exitCode !== null) throw new Error("the emulator stopped:\n" + log);
    try { if ((await fetch(url + "/robots.txt")).ok) return { url, stop, log: () => log }; } catch (e) { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 250));
  }
  await stop(); throw new Error("the emulator did not start:\n" + log);
}
const AXE = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
/** Automatic accessibility check (WCAG 2.2 A and AA plus best practices). Returns the problems in words. */
async function axe(p) {
  if (!(await p.evaluate(() => !!window.axe))) await p.evaluate(AXE);
  return p.evaluate(async () => (await window.axe.run(document, { resultTypes: ["violations"] })).violations.map((v) => v.id + " (" + v.nodes.length + "): " + v.nodes.slice(0, 2).map((n) => n.html.slice(0, 160) + " " + (n.any[0] || n.all[0] || n.none[0] || {}).message).join(" | ")));
}
module.exports = { ROOT, SHAPES, PHONE, LAPTOP, chromium, temp, py, families, page, open, go, file, download, serve, emulate, axe };
