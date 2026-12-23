// Family Archive Kit: private website for one family archive.
// A Cloudflare Worker (free plan) that
//   1. keeps the whole site behind one family password,
//   2. lets the family choose that password in the browser (nobody types it into a terminal or a chat),
//   3. receives photographs, documents and memories from relatives into a private inbox.
// Storage is one SQLite-backed Durable Object. No other services, no build step, no dependencies.
import { DurableObject } from "cloudflare:workers";

const COOKIE = "fa_session";
const DAYS = 30;
const MAX_FILE = 8 * 1024 * 1024;   // bytes per uploaded file
const MAX_FILES = 12;               // files per contribution
const MAX_WAITING = 400;            // contributions waiting to be sorted
const CHUNK = 1024 * 1024;
const SENDING = 60 * 60 * 1000;     // a contribution still uploading is held back this long before it counts as cut off
const FREE_TRIES = 5;               // wrong passwords one connection may try before it has to wait
const SITE_TRIES = 300;             // wrong passwords per ten minutes, from everywhere together, before a short pause
const enc = new TextEncoder();

const b64 = (buf) => { const u = new Uint8Array(buf); let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function same(a, b) { a = String(a); b = String(b); let d = a.length ^ b.length; for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0); return d === 0; }
async function hmac(secretB64, msg) { const k = await crypto.subtle.importKey("raw", unb64(secretB64), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return hex(await crypto.subtle.sign("HMAC", k, enc.encode(msg))); }
async function hashPw(pw, saltB64) { const k = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveBits"]); return b64(await crypto.subtle.deriveBits({ name: "PBKDF2", salt: unb64(saltB64), iterations: 10000, hash: "SHA-256" }, k, 256)); }
// One home or phone line = one visitor: IPv6 addresses are grouped by their network half.
function lineOf(ip) { ip = String(ip || "unknown"); if (!ip.includes(":")) return ip; const [a, b] = ip.split("::"); const h = a.split(":").filter(Boolean), t = (b || "").split(":").filter(Boolean); while (b !== undefined && h.length + t.length < 8) h.push("0"); return h.concat(t).slice(0, 4).join(":"); }
const tidy = (pw) => String(pw).normalize("NFC").trim();
const rand = (n) => b64(crypto.getRandomValues(new Uint8Array(n)));

export class ArchiveStore extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)");
    this.sql.exec("CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, received TEXT, sender TEXT, about TEXT, note TEXT, status TEXT, files TEXT)");
    this.sql.exec("CREATE TABLE IF NOT EXISTS chunks(item TEXT, n INTEGER, seq INTEGER, data BLOB, PRIMARY KEY(item, n, seq))");
    this.sql.exec("CREATE TABLE IF NOT EXISTS tries(line TEXT PRIMARY KEY, fails INTEGER, until INTEGER, last INTEGER)");
    // Sites published with an earlier version of the kit have no "expect" column yet.
    if (!this.sql.exec("SELECT 1 FROM pragma_table_info('items') WHERE name='expect'").toArray().length) this.sql.exec("ALTER TABLE items ADD COLUMN expect INTEGER DEFAULT 0");
  }
  get(k) { const r = this.sql.exec("SELECT v FROM meta WHERE k=?", k).toArray(); return r.length ? r[0].v : null; }
  set(k, v) { this.sql.exec("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, String(v)); }

  // What the Worker needs to check a visitor: is a password set, can one be set now, and the signing secret.
  async secret() { let s = this.get("secret"); if (!s) { s = rand(32); this.set("secret", s); } return s; }
  async state() {
    const secret = await this.secret();
    const code = this.env.SETUP_CODE || "";
    return { secret, configured: !!this.get("hash"), canSetup: !!code && code !== this.get("setupUsed") };
  }
  async setup(code, password) {
    const want = this.env.SETUP_CODE || "";
    if (!want || want === this.get("setupUsed") || !same(code, want)) return { ok: false, error: "This setup link has already been used or is not valid. Ask your AI assistant for a new one." };
    password = tidy(password);
    if (password.length < 8 || password.length > 200) return { ok: false, error: "Please choose a password of at least 8 characters." };
    const salt = rand(16);
    this.set("salt", salt); this.set("hash", await hashPw(password, salt));
    this.set("secret", rand(32));          // signs everyone out when the password changes
    this.set("setupUsed", want);
    this.sql.exec("DELETE FROM tries");
    return { ok: true };
  }
  // Wrong guesses slow down only the connection they come from, so a stranger cannot lock the family out.
  // Each try is counted before the password is checked, so many tries sent at once are all counted.
  async login(password, ip) {
    const now = Date.now(), line = (await hmac(await this.secret(), "line." + lineOf(ip))).slice(0, 24);
    this.sql.exec("DELETE FROM tries WHERE last<?", now - 864e5);
    const row = this.sql.exec("SELECT fails,until FROM tries WHERE line=?", line).toArray()[0] || { fails: 0, until: 0 };
    if (now < row.until) return { ok: false, wait: Math.ceil((row.until - now) / 1000) };
    const [start, count] = String(this.get("siteTries") || "0,0").split(",").map(Number), fresh = now - start > 6e5;
    if (!fresh && count >= SITE_TRIES && now - Number(this.get("lastTry") || 0) < 2000) return { ok: false, wait: 5 };
    const fails = row.fails + 1, until = fails % FREE_TRIES === 0 ? now + 30000 * Math.min(20, fails / FREE_TRIES) : 0;
    this.sql.exec("INSERT INTO tries(line,fails,until,last) VALUES(?,?,?,?) ON CONFLICT(line) DO UPDATE SET fails=excluded.fails, until=excluded.until, last=excluded.last", line, fails, until, now);
    this.set("siteTries", fresh ? now + ",1" : start + "," + (count + 1)); this.set("lastTry", now);
    const hash = this.get("hash"), salt = this.get("salt");
    if (hash && typeof password === "string" && password.length <= 200) {
      for (const pw of new Set([password, tidy(password)])) if (same(await hashPw(pw, salt), hash)) { this.sql.exec("DELETE FROM tries WHERE line=?", line); return { ok: true }; }
    }
    return { ok: false, wait: until ? Math.ceil((until - now) / 1000) : 0 };
  }

  // ----- the family inbox -----
  async addItem(it) {
    const waiting = this.sql.exec("SELECT COUNT(*) AS c FROM items WHERE status='waiting'").one().c;
    if (waiting >= MAX_WAITING) return { ok: false, error: "The inbox is full for now. Please tell the person who keeps the archive." };
    this.sql.exec("INSERT INTO items(id,received,sender,about,note,status,files,expect) VALUES(?,?,?,?,?,'waiting','[]',?)", it.id, new Date().toISOString(), it.from, it.about, it.note, it.expect);
    return { ok: true, id: it.id };
  }
  // at: which file of the contribution this is. Sending the same one twice (after a dropped connection) is harmless.
  async putFile(id, name, type, buf, at) {
    const row = this.sql.exec("SELECT files,status FROM items WHERE id=?", id).toArray()[0];
    if (!row || row.status !== "waiting") return { ok: false, error: "Unknown contribution." };
    const files = JSON.parse(row.files);
    if (at != null && at < files.length) return { ok: true, n: at };
    if (files.length >= MAX_FILES) return { ok: false, error: "Too many files." };
    if (buf.byteLength > MAX_FILE) return { ok: false, error: "That file is too large." };
    if (!buf.byteLength) return { ok: false, error: "That file is empty." };
    const n = files.length, u = new Uint8Array(buf);
    for (let s = 0, q = 0; s < u.length; s += CHUNK, q++) this.sql.exec("INSERT INTO chunks(item,n,seq,data) VALUES(?,?,?,?)", id, n, q, u.slice(s, s + CHUNK).buffer);
    files.push({ name, type, size: u.length });
    this.sql.exec("UPDATE items SET files=? WHERE id=?", JSON.stringify(files), id);
    return { ok: true, n };
  }
  async list(all) {
    const rows = this.sql.exec("SELECT id,received,sender,about,note,status,files,expect FROM items" + (all ? "" : " WHERE status='waiting'") + " ORDER BY received").toArray();
    return rows.map((r) => ({ id: r.id, received: r.received, from: r.sender, about: r.about, note: r.note, status: r.status, files: JSON.parse(r.files), expect: r.expect || 0 }))
      .filter((r) => all || r.files.length >= r.expect || Date.now() - Date.parse(r.received) > SENDING);
  }
  async getFile(id, n) {
    const row = this.sql.exec("SELECT files FROM items WHERE id=?", id).toArray()[0];
    const f = row && JSON.parse(row.files)[n];
    if (!f) return null;
    const out = new Uint8Array(f.size); let o = 0;
    for (const c of this.sql.exec("SELECT data FROM chunks WHERE item=? AND n=? ORDER BY seq", id, n)) { out.set(new Uint8Array(c.data), o); o += c.data.byteLength; }
    return { name: f.name, type: f.type, data: out.buffer };
  }
  // Marks a contribution as sorted into the archive and frees its storage.
  async done(id) {
    this.sql.exec("DELETE FROM chunks WHERE item=?", id);
    this.sql.exec("UPDATE items SET status='done', files='[]', note='' WHERE id=?", id);
    return { ok: true };
  }
}

// ---------- pages shown before sign-in ----------
const GATE_CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'";
// The archive is one page with its script inside it. It may talk only to its own address, so nothing in it can send the family's history elsewhere.
const SITE_CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src 'self' data: blob:; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'";
const SHOW = `<label class="k"><input type="checkbox" id="s"> Show what I type</label>`;
const SHOWJS = `document.getElementById("s").onchange=function(){var a=document.querySelectorAll(".pw"),i;for(i=0;i<a.length;i++)a[i].type=this.checked?"text":"password"};`;
function page(title, body, status) {
  const m = String(title).match(/^The\s+(.+?)\s+((?:Family|Archive|History|Families)\b.*)$/i);
  const brand = m ? "<em>" + esc(m[1]) + "</em> " + esc(m[2]) : esc(title);
  return new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>${esc(title)}</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(900px 500px at 70% 30%,rgba(31,59,45,.6),transparent 70%),#0d1210;color:#f5f1e6;font:17px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;padding:24px}
main{width:100%;max-width:460px}.e{font:600 .74rem sans-serif;letter-spacing:.22em;text-transform:uppercase;color:#b99a5b}
h1{font:500 clamp(2rem,7vw,3rem)/1.1 "Iowan Old Style","Palatino Linotype",Georgia,serif;margin:.3em 0 .5em}h1 em{color:#dcc592}
p{color:#cfd3cb}label{display:block;font-weight:600;margin:16px 0 6px}
input{width:100%;font:inherit;padding:12px 14px;border-radius:10px;border:1px solid #76857b;background:#1c2620;color:#f5f1e6}
.k{display:flex;gap:10px;align-items:center;font-weight:400;min-height:44px;margin:6px 0 0}.k input{width:22px;height:22px;accent-color:#dcc592}
button{margin-top:14px;width:100%;font:600 1rem sans-serif;padding:13px;border-radius:999px;border:0;background:#dcc592;color:#1a1710;cursor:pointer}
.err{color:#f0b3a8;min-height:1.5em;margin:10px 0 0}.s{font-size:.86rem;color:#a9b0a6}:focus-visible{outline:3px solid #dcc592;outline-offset:2px}
</style></head><body><main><div class="e">Private family archive</div><h1>${brand}</h1>${body}</main></body></html>`,
    { status: status || 200, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "same-origin", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": GATE_CSP } });
}
const loginPage = (title, err, status) => page(title, `<p>Enter the family password to come in.</p><form method="post" action="/__login" id="f"><label for="p">Family password</label><input id="p" class="pw" name="password" type="password" autocomplete="current-password" autocapitalize="none" spellcheck="false" required autofocus${err ? ' aria-invalid="true" aria-describedby="e"' : ""}>${SHOW}<p class="err" role="alert" id="e">${esc(err || "")}</p><button>Open the archive</button></form><p class="s">Capital letters matter. If you do not have the password, ask the person who sent you this address.</p><script>${SHOWJS}document.getElementById("f").action="/__login"+location.hash</script>`, status || 401);
const setupPage = (title, err) => page(title, `<p>Welcome. Choose the password your family will use to open this archive. Only you will see it: it is not sent to your AI assistant.</p><form method="post" action="/__setup" id="f"><input type="hidden" name="code" id="c"><label for="p">Choose a family password</label><input id="p" class="pw" name="password" type="password" autocomplete="new-password" autocapitalize="none" spellcheck="false" aria-describedby="h" minlength="8" required autofocus><label for="q">Type it again</label><input id="q" class="pw" type="password" autocomplete="new-password" autocapitalize="none" spellcheck="false" minlength="8" required>${SHOW}<p class="s" id="h">At least 8 characters. Three or four unrelated words are easy to remember and hard to guess. Avoid the family name. Write it down: nobody can look it up for you, but a new one can always be set.</p><p class="err" role="alert" id="e">${esc(err || "")}</p><button>Save the password and open the archive</button></form><script>${SHOWJS}var c=document.getElementById("c");try{c.value=decodeURIComponent(location.hash.slice(1))}catch(x){}document.getElementById("f").action="/__setup"+location.hash;document.getElementById("f").onsubmit=function(ev){var e=document.getElementById("e");if(!c.value){ev.preventDefault();e.textContent="Please open the full setup link your AI assistant gave you."}else if(document.getElementById("p").value!==document.getElementById("q").value){ev.preventDefault();e.textContent="The two passwords do not match."}}</script>`, 200);
const closedPage = (title) => page(title, `<p>This archive is almost ready. The person setting it up needs to open their setup link and choose the family password.</p>`, 503);

function json(obj, status) { return new Response(JSON.stringify(obj), { status: status || 200, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow" } }); }
function cookieOf(request) { const m = (request.headers.get("Cookie") || "").match(new RegExp("(?:^|;\\s*)" + COOKIE + "=([^;]+)")); return m ? m[1] : ""; }
function sameSite(request) { const o = request.headers.get("Origin"); return !o || o === "null" || o === new URL(request.url).origin; }
async function signedIn(request, secret) {
  const [exp, sig] = cookieOf(request).split(".");
  return !!exp && !!sig && Number(exp) > Date.now() && same(sig, await hmac(secret, "v1." + exp));
}
async function sessionCookie(secret) {
  const exp = Date.now() + DAYS * 864e5;
  return `${COOKIE}=${exp}.${await hmac(secret, "v1." + exp)}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax`;
}

let cached = null, cachedAt = 0;
export default {
  async fetch(request, env) {
    try { return await answer(request, env); } catch (e) {
      console.error(e && e.stack || e);
      const msg = "Something went wrong on the website. Please wait a minute and try again.";
      return new URL(request.url).pathname.startsWith("/__inbox") ? json({ error: msg }, 500) : page(env.SITE_TITLE || "Family Archive", `<p>${msg}</p><p><a style="color:#dcc592" href="/">Try again</a></p>`, 500);
    }
  },
};
const form = async (request) => { try { return await request.formData(); } catch (e) { return new FormData(); } };
const waitText = (s) => s > 90 ? `Too many wrong tries. Please wait ${Math.ceil(s / 60)} minutes and try again.` : "Too many wrong tries. Please wait a minute and try again.";
async function answer(request, env) {
    const url = new URL(request.url), path = url.pathname, title = env.SITE_TITLE || "Family Archive";
    if (path === "/robots.txt") return new Response("User-agent: *\nDisallow: /\n", { headers: { "Content-Type": "text/plain" } });
    const store = env.STORE.get(env.STORE.idFromName("archive"));
    if (!cached || Date.now() - cachedAt > 20000) { cached = await store.state(); cachedAt = Date.now(); }
    let st = cached;
    const post = request.method === "POST";

    if (path === "/__setup") {
      st = cached = await store.state(); cachedAt = Date.now();
      if (!st.canSetup) return Response.redirect(url.origin + "/", 303);
      if (!post) return setupPage(title);
      if (!sameSite(request)) return json({ error: "Please try again." }, 403);
      const f = await form(request);
      const r = await store.setup(String(f.get("code") || ""), String(f.get("password") || ""));
      if (!r.ok) return setupPage(title, r.error);
      st = cached = await store.state(); cachedAt = Date.now();
      return new Response(null, { status: 303, headers: { Location: "/", "Set-Cookie": await sessionCookie(st.secret) } });
    }
    if (path === "/__logout") return new Response(null, { status: 303, headers: { Location: "/", "Set-Cookie": `${COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` } });
    if (path === "/__login" && post) {
      if (!sameSite(request)) return json({ error: "Please try again." }, 403);
      const f = await form(request);
      const r = await store.login(String(f.get("password") || ""), request.headers.get("CF-Connecting-IP"));
      if (!r.ok) { await sleep(1200); return loginPage(title, r.wait ? waitText(r.wait) : "That password is not right. Please try again.", r.wait ? 429 : 401); }
      st = cached = await store.state(); cachedAt = Date.now();
      return new Response(null, { status: 303, headers: { Location: "/", "Set-Cookie": await sessionCookie(st.secret) } });
    }

    if (path === "/__login") return Response.redirect(url.origin + "/", 303);

    // The keeper's AI assistant collects the inbox with a key kept in the keeper's own project folder.
    const bearer = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
    const keeper = !!env.INBOX_KEY && !!bearer && same(bearer, env.INBOX_KEY);
    if (!keeper) {
      if (!st.configured) { st = cached = await store.state(); cachedAt = Date.now(); if (!st.configured) return closedPage(title); }
      if (!(await signedIn(request, st.secret))) {
        st = cached = await store.state(); cachedAt = Date.now();     // the password may just have changed
        if (!(await signedIn(request, st.secret))) return path.startsWith("/__inbox") ? json({ error: "Please sign in again." }, 401) : loginPage(title);
      }
    }

    if (path.startsWith("/__inbox")) {
      if (path === "/__inbox/ping") return json({ kit: "family-archive" });
      if (request.method !== "GET" && !keeper && !sameSite(request)) return json({ error: "Please try again." }, 403);
      if (path === "/__inbox" && request.method === "GET") return json({ items: await store.list(keeper && url.searchParams.get("all") === "1") });
      if (path === "/__inbox" && post) {
        let it; try { it = await request.json(); if (!it || typeof it !== "object") throw 0; } catch (e) { return json({ error: "That could not be read." }, 400); }
        const clean = (v, n) => String(v == null ? "" : v).slice(0, n);
        const item = { id: crypto.randomUUID().slice(0, 13).replace("-", ""), from: clean(it.from, 80).trim(), about: clean(it.about, 80), note: clean(it.note, 8000), expect: Math.min(MAX_FILES, Math.max(0, Math.floor(Number(it.expect)) || 0)) };
        if (!item.from) return json({ error: "Please add your name." }, 400);
        const r = await store.addItem(item);
        return json(r, r.ok ? 200 : 429);
      }
      let m = path.match(/^\/__inbox\/file\/([a-z0-9]{1,40})(?:\/(\d{1,2}))?$/);
      if (m && request.method === "PUT") {
        const len = Number(request.headers.get("Content-Length") || 0);
        if (len > MAX_FILE) return json({ error: "That file is larger than 8 MB." }, 413);
        const buf = await request.arrayBuffer();
        const name = String(url.searchParams.get("name") || "file").replace(/[^\w.\- ()]+/g, "_").slice(-120);
        const type = String(request.headers.get("Content-Type") || "application/octet-stream").slice(0, 100);
        const r = await store.putFile(m[1], name, type, buf, m[2] == null ? null : Number(m[2]));
        return json(r, r.ok ? 200 : 400);
      }
      if (m && m[2] != null && request.method === "GET") {
        const f = await store.getFile(m[1], Number(m[2]));
        if (!f) return json({ error: "Not found." }, 404);
        const safe = /^image\/(jpeg|png|webp|gif)$/.test(f.type);
        return new Response(f.data, { headers: { "Content-Type": safe ? f.type : "application/octet-stream", "Content-Disposition": (safe ? "inline" : "attachment") + '; filename="' + f.name.replace(/"/g, "") + '"', "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox" } });
      }
      m = path.match(/^\/__inbox\/done\/([a-z0-9]{1,40})$/);
      if (m && post && keeper) return json(await store.done(m[1]));
      return json({ error: "Not found." }, 404);
    }

    const res = await env.ASSETS.fetch(request);
    if (res.status === 404) return page(title, `<p>There is no page at this address.</p><p><a style="color:#dcc592" href="/">Go to the archive</a></p>`, 404);
    const h = new Headers(res.headers);
    h.set("Cache-Control", "private, no-store"); h.set("X-Robots-Tag", "noindex, nofollow"); h.set("Referrer-Policy", "same-origin"); h.set("X-Content-Type-Options", "nosniff"); h.set("X-Frame-Options", "DENY"); h.set("Content-Security-Policy", SITE_CSP);
    return new Response(res.body, { status: res.status, headers: h });
}
