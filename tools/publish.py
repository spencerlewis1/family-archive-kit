#!/usr/bin/env python3
"""Put a family archive on its own private website, behind a family password.

Usage:
  python3 tools/publish.py my-family                 build the archive and publish it
  python3 tools/publish.py my-family --sign-in       connect this computer to the person's Cloudflare account (once)
  python3 tools/publish.py my-family --sign-in-code  the same, by typing a short code on a web page (if --sign-in cannot finish)
  python3 tools/publish.py my-family --new-password  publish with a fresh setup link, to change the password
  python3 tools/publish.py my-family --prepare       build and prepare the site folder, but do not publish
  python3 tools/publish.py my-family --account ID    choose the Cloudflare account, if the person has more than one

It uses a free Cloudflare account. Needs Python 3 and Node.js. Nothing is installed permanently.
See guide/HOSTING.md.
"""
import copy, hashlib, json, os, re, secrets, shutil, subprocess, sys, time, unicodedata, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as builder  # noqa: E402
from common import kit_command, parse_args, read_json, setup_output, ssl_context, write_json, write_text  # noqa: E402
from photos import EXT  # noqa: E402

WRANGLER = ["npx", "--yes", "wrangler@4"]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\]8;;.*?(?:\x1b\\|\x07)")


def slug(title):
    s = unicodedata.normalize("NFKD", str(title)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['’]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"^the-", "", s)
    return (s or "family-archive")[:50].strip("-")


def tool_env():
    return dict(os.environ, WRANGLER_SEND_METRICS="false", WRANGLER_HIDE_BANNER="true", NO_COLOR="1", FORCE_COLOR="0")


def prepare_site(folder, new_password=False, account=None):
    """Writes <folder>/site ready to publish. Returns its settings, or None if the archive has errors."""
    d = builder.build(folder)
    if d is None:
        return None
    title = str((d.get("meta") or {}).get("title") or "Family Archive")
    site = os.path.join(folder, "site")
    public = os.path.join(site, "public")
    if os.path.isdir(public):
        shutil.rmtree(public)       # so a photograph or page that was removed is really gone from the site
    os.makedirs(os.path.join(public, "media"))

    def put(m, data, kind):
        name = "media/%s%s" % (hashlib.sha256(data).hexdigest()[:20], EXT[kind])
        with open(os.path.join(public, name), "wb") as f:
            f.write(data)
        m["file"] = name

    web = copy.deepcopy(d)
    builder.place_photos(web, folder, put)
    write_text(os.path.join(public, "index.html"), builder.page(web))
    shutil.copyfile(os.path.join(HERE, "..", "hosting", "worker.js"), os.path.join(site, "worker.js"))

    cfg_path = os.path.join(site, "site.json")
    cfg = read_json(cfg_path) if os.path.isfile(cfg_path) else {}
    cfg.setdefault("name", slug(title))
    cfg.setdefault("inbox_key", secrets.token_urlsafe(32))
    if new_password or "setup_code" not in cfg:
        cfg["setup_code"] = secrets.token_urlsafe(18)
        cfg["password_chosen"] = False
    if account:
        cfg["account"] = account
    write_json(cfg_path, cfg)

    wr = {
        "name": cfg["name"],
        "main": "worker.js",
        "compatibility_date": "2025-06-01",
        "workers_dev": True,
        "preview_urls": False,
        "assets": {"directory": "./public", "binding": "ASSETS", "run_worker_first": True},
        "durable_objects": {"bindings": [{"name": "STORE", "class_name": "ArchiveStore"}]},
        "migrations": [{"tag": "v1", "new_sqlite_classes": ["ArchiveStore"]}],
        "vars": {"SITE_TITLE": title, "SETUP_CODE": cfg["setup_code"], "INBOX_KEY": cfg["inbox_key"]},
    }
    if cfg.get("account"):
        wr["account_id"] = cfg["account"]
    write_text(os.path.join(site, "wrangler.jsonc"),
               "// Written by tools/publish.py. Keep this folder private: it holds the keys to your family's inbox.\n" + json.dumps(wr, indent=2) + "\n")
    for name in ("site.json", "wrangler.jsonc"):        # both hold the inbox key
        try:
            os.chmod(os.path.join(site, name), 0o600)
        except OSError:
            pass
    print("Prepared %s" % site)
    return cfg


def explain(out, folder):
    """Turn a failed publish into one clear next step."""
    low, run = out.lower(), "%s tools/publish.py %s" % (kit_command(), folder)
    if "more than one account" in low or "cloudflare_account_id" in low and "api_token" not in low:
        return ("NEEDS AN ACCOUNT CHOICE: the person's sign-in can reach more than one Cloudflare account. The names and ids are listed above.\n"
                "Ask which one to use, then run:\n  %s --account THE-ID" % run)
    if any(x in low for x in ("not authenticated", "wrangler login", "api_token", "authentication error", "not logged in", "invalid access token")):
        return ("NEEDS SIGN-IN: Cloudflare does not know this computer yet. The person needs a free account first (https://dash.cloudflare.com/sign-up).\n"
                "Then run this, and have the person click Allow in the browser window that opens:\n  %s --sign-in\n"
                "If the window never opens, or it ends on a page that cannot be reached, run this instead:\n  %s --sign-in-code\n"
                "Then run this again:\n  %s" % (run, run, run))
    if "verify your account's email" in low or "email_verification_required" in low or "verify your email" in low:
        return ("NEEDS EMAIL CONFIRMED: Cloudflare sent the person an email with a confirmation link. Ask them to click it\n"
                "(it may be in the spam folder), then run this again:\n  %s" % run)
    if "subdomain" in low:
        return ("NEEDS ONE CLICK: a new Cloudflare account must pick its free address once. Have the person open\n"
                "  https://dash.cloudflare.com/?to=/:account/workers-and-pages\nchoose a short name if asked, then run this again:\n  %s" % run)
    if any(x in low for x in ("enotfound", "etimedout", "econnrefused", "econnreset", "eai_again", "fetch failed", "network")):
        return "NO CONNECTION: the internet connection dropped or something blocks it. Check it, then run this again:\n  %s" % run
    if "ebadengine" in low or "requires at least node" in low or "unsupported engine" in low:
        return "NEEDS A NEWER NODE.JS: ask the person to install the current LTS version from https://nodejs.org, then run this again:\n  %s" % run
    return "Publishing did not finish. Read the message above; guide/TROUBLESHOOTING.md lists the common causes. Nothing already online was changed."


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def visit(url):
    """(status, body) as a stranger with no password sees it. Status 0 if it could not be reached."""
    req = urllib.request.Request(url, headers={"User-Agent": "family-archive-kit"})
    op = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl_context()))
    try:
        r = op.open(req, timeout=20)
        return r.status, r.read(400000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(400000).decode("utf-8", "replace")
    except Exception:
        return 0, ""


def check_site(url, tries=6, wait=5):
    """Look at the new site from outside. Returns (locked, password_chosen); None means it could not tell."""
    for i in range(tries):
        code, body = visit(url + "/")
        if code == 200 or 'id="archive-data"' in body:
            return False, None
        if code in (401, 503) and "Private family archive" in body:
            s, page = visit(url + "/__setup")
            return True, True if s in (301, 302, 303) else False if s == 200 and "__setup" in page else None
        if i < tries - 1:
            time.sleep(wait)
    return None, None


def sign_in(site, by_code):
    if not shutil.which("npx"):
        print(NO_NODE)
        return 2
    os.makedirs(site, exist_ok=True)
    return subprocess.call(WRANGLER + ["login"] + (["--device"] if by_code else []), cwd=site, env=tool_env(), shell=(os.name == "nt"))


NO_NODE = ("\nNEEDS NODE.JS: publishing uses a free tool that runs on Node.js, and it is not installed on this computer.\n"
           "Ask the person to install the LTS version from https://nodejs.org (a normal installer, about two minutes),\n"
           "close and reopen this app so it notices, then run this command again.")


def main(argv=None):
    setup_output()
    pos, flags, vals = parse_args(sys.argv[1:] if argv is None else argv, ("--prepare", "--new-password", "--sign-in", "--sign-in-code"), ("--account",))
    folder = pos[0] if pos else "my-family"
    site = os.path.join(folder, "site")
    if "--sign-in" in flags or "--sign-in-code" in flags:
        return sign_in(site, "--sign-in-code" in flags)
    cfg = prepare_site(folder, "--new-password" in flags, vals.get("--account"))
    if cfg is None:
        return 1
    if "--prepare" in flags:
        return 0
    if not shutil.which("npx"):
        print(NO_NODE)
        return 2
    print("Publishing (this takes about a minute)...", flush=True)
    run = subprocess.run(WRANGLER + ["deploy"], cwd=site, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=(os.name == "nt"))
    out = ANSI.sub("", (run.stdout or b"").decode("utf-8", "replace"))
    for k in ("setup_code", "inbox_key"):
        out = out.replace(cfg[k], "(hidden)")
    if run.returncode != 0:
        # Cloudflare's own text also suggests temporary accounts and API tokens, which are wrong here,
        # so it is shown only when it holds something needed.
        step = explain(out, folder)
        if step.startswith(("NEEDS AN ACCOUNT", "Publishing did not")):
            print(out)
        print(step)
        return 1
    m = re.search(r"https://[\w.-]+\.workers\.dev", out)
    if m:
        cfg["url"] = m.group(0)
        write_json(os.path.join(site, "site.json"), cfg)
    url = cfg.get("url")
    if not url:
        print(out)
        print("Published, but the address was not shown. Find it in the Cloudflare dashboard under Workers & Pages.")
        return 0

    locked, chosen = check_site(url)
    if locked is False:
        print("STOP, NOT LOCKED: a visitor without the password can see %s. Do not share the address.\n"
              "Tell the person, and have them delete this Worker in the Cloudflare dashboard (Workers & Pages) until it is understood." % url)
        return 1
    if chosen is None:
        chosen = cfg.get("password_chosen", False)
    cfg["password_chosen"] = chosen
    write_json(os.path.join(site, "site.json"), cfg)
    print("PUBLISHED: %s" % url)
    print("Checked from outside: without the password a visitor sees only the sign-in page." if locked else
          "The new address did not answer yet. That is normal for the first minute or two; open it shortly to check.")
    if not chosen:
        print("\nSETUP LINK (give this to the person; they open it once and choose the family password themselves):\n  %s/__setup#%s\n"
              "Do not open it yourself and never ask what password they chose." % (url, cfg["setup_code"]))
    else:
        print("The family password is already set. The site is updated and live.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
