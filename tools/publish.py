#!/usr/bin/env python3
"""Put a family archive on its own private website, behind a family password.

Usage:
  python3 tools/publish.py my-family                 build the archive and publish it
  python3 tools/publish.py my-family --prepare       build and prepare the site folder, but do not publish
  python3 tools/publish.py my-family --new-password  publish with a fresh setup link, to change the password

It uses a free Cloudflare account. Before the first publish, sign in once with:
  npx --yes wrangler@4 login        (run inside my-family/site, or anywhere)

Needs Python 3 and Node.js. Nothing is installed permanently. See guide/HOSTING.md.
"""
import json, os, re, secrets, shutil, subprocess, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
WRANGLER = ["npx", "--yes", "wrangler@4"]


def slug(title):
    s = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")
    s = re.sub(r"^the-", "", s)
    return (s or "family-archive")[:50].strip("-")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    folder = args[0] if args else "my-family"
    if subprocess.call([sys.executable, os.path.join(HERE, "build.py"), folder]) != 0:
        return 1
    meta = (json.load(open(os.path.join(folder, "archive.json"), encoding="utf-8")).get("meta") or {})
    title = meta.get("title") or "Family Archive"

    site = os.path.join(folder, "site")
    os.makedirs(os.path.join(site, "public"), exist_ok=True)
    shutil.copyfile(os.path.join(folder, "archive.html"), os.path.join(site, "public", "index.html"))
    shutil.copyfile(os.path.join(HERE, "..", "hosting", "worker.js"), os.path.join(site, "worker.js"))

    cfg_path = os.path.join(site, "site.json")
    cfg = json.load(open(cfg_path)) if os.path.isfile(cfg_path) else {}
    cfg.setdefault("name", slug(title))
    cfg.setdefault("inbox_key", secrets.token_urlsafe(32))
    if "--new-password" in flags or "setup_code" not in cfg:
        cfg["setup_code"] = secrets.token_urlsafe(18)
    json.dump(cfg, open(cfg_path, "w"), indent=2)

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
    open(os.path.join(site, "wrangler.jsonc"), "w", encoding="utf-8").write(
        "// Written by tools/publish.py. Keep this folder private: it holds the keys to your family's inbox.\n" + json.dumps(wr, indent=2) + "\n")
    print("Prepared %s" % site)
    if "--prepare" in flags:
        return 0

    if not shutil.which("npx"):
        print("\nNEEDS NODE.JS: publishing uses a free tool that runs on Node.js, and it is not installed on this computer.\n"
              "Ask the person to install the LTS version from https://nodejs.org (a normal installer, about two minutes),\n"
              "then run this command again.")
        return 2
    print("Publishing (this takes about a minute)...")
    run = subprocess.run(WRANGLER + ["deploy"], cwd=site, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, shell=(os.name == "nt"))
    out = run.stdout or ""
    print(out)
    if run.returncode != 0:
        low = out.lower()
        if "not authenticated" in low or "wrangler login" in low or "api_token" in low:
            print("NEEDS SIGN-IN: Cloudflare does not know this computer yet. Run this, and have the person click Allow in the browser window that opens:\n"
                  "  cd %s && npx --yes wrangler@4 login\nThen run tools/publish.py again." % site)
        elif "workers.dev subdomain" in low or "subdomain" in low:
            print("NEEDS ONE CLICK: a new Cloudflare account must pick its free address once. Have the person open\n"
                  "  https://dash.cloudflare.com/?to=/:account/workers-and-pages\nchoose a subdomain name if asked, then run tools/publish.py again.")
        else:
            print("Publishing did not finish. Read the message above; guide/TROUBLESHOOTING.md lists the common causes.")
        return 1
    m = re.search(r"https://[\w.-]+\.workers\.dev", out)
    if m:
        cfg["url"] = m.group(0)
        json.dump(cfg, open(cfg_path, "w"), indent=2)
    url = cfg.get("url")
    if not url:
        print("Published, but the address was not shown. Find it in the Cloudflare dashboard under Workers & Pages.")
        return 0
    print("PUBLISHED: %s" % url)
    # Is a password still to be chosen (first publish, or --new-password)?
    need_setup = True
    try:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        req = urllib.request.Request(url + "/__setup", headers={"User-Agent": "family-archive-kit"})
        urllib.request.build_opener(NoRedirect).open(req, timeout=20)
    except urllib.error.HTTPError as e:
        need_setup = e.code not in (301, 302, 303)
    except Exception:
        pass
    if need_setup:
        print("\nSETUP LINK (give this to the person, they open it once and choose the family password themselves):\n  %s/__setup#%s\n"
              "Do not open it yourself and never ask what password they chose." % (url, cfg["setup_code"]))
    else:
        print("The family password is already set. The site is updated and live.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
