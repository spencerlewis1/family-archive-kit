#!/usr/bin/env python3
"""Turn a family archive into one self-contained web page.

Usage:  python3 tools/build.py [folder]        (folder defaults to my-family)

Reads   <folder>/archive.json  and photos in  <folder>/media/
Writes  <folder>/archive.html  : open it in any browser, offline. Share that one file.

Needs only Python 3. No installs.
"""
import base64, json, mimetypes, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from validate import validate  # noqa: E402

TEMPLATE = os.path.join(HERE, "..", "docs", "index.html")
TAG = re.compile(r'(<script id="archive-data" type="application/json">)(.*?)(</script>)', re.S)
MAX_PHOTO = 1_500_000  # bytes; larger photos are left as links


def strip_living(d):
    """Defence in depth: living people keep only their name and family links."""
    living = set()
    for p in d["people"]:
        if p.get("living"):
            living.add(p["id"])
            for k in list(p):
                if k not in ("id", "name", "sex", "living"):
                    del p[k]
    for u in d.get("unions", []):
        if u.get("a") in living or u.get("b") in living:
            u.pop("date", None)
            u.pop("place", None)
    d["media"] = [m for m in d.get("media", []) if not (set(m.get("people") or []) & living)]
    return d


def inline_photos(d, folder):
    n = 0
    for m in d.get("media", []):
        f = m.get("file")
        if not f or m.get("data"):
            continue
        path = os.path.normpath(os.path.join(folder, f))
        if not path.startswith(os.path.normpath(folder)) or not os.path.isfile(path):
            print(f"note: photo file not found, left as is: {f}")
            continue
        if os.path.getsize(path) > MAX_PHOTO:
            print(f"note: {f} is over {MAX_PHOTO // 1000} KB and was not folded in; resize it to include it")
            continue
        mime = mimetypes.guess_type(path)[0] or ""
        if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
            continue
        m["data"] = "data:%s;base64,%s" % (mime, base64.b64encode(open(path, "rb").read()).decode())
        n += 1
    return n


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else "my-family"
    src = os.path.join(folder, "archive.json")
    if not os.path.isfile(src):
        print(f"Cannot find {src}. Run this from the kit folder, or give the folder that holds archive.json.")
        return 1
    d = json.load(open(src, encoding="utf-8"))
    errors, warnings = validate(d)
    for w in warnings:
        print("warning:", w)
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"Not built: fix the {len(errors)} error(s) above in {src} first.")
        return 1
    d = strip_living(d)
    photos = inline_photos(d, folder)
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "").replace("\u2029", "")
    html = open(TEMPLATE, encoding="utf-8").read()
    if not TAG.search(html):
        print("The template docs/index.html is missing its data slot. Re-download the kit.")
        return 1
    html = TAG.sub(lambda m: m.group(1) + payload + m.group(3), html, count=1)
    title = (d.get("meta") or {}).get("title") or "Family Archive"
    html = html.replace("<title>Family Archive</title>", "<title>%s</title>" % title.replace("&", "&amp;").replace("<", "&lt;"), 1)
    out = os.path.join(folder, "archive.html")
    open(out, "w", encoding="utf-8").write(html)
    grades = {}
    for p in d["people"]:
        for f in p.get("facts") or []:
            grades[f["grade"]] = grades.get(f["grade"], 0) + 1
    for k in ("parents", "unions"):
        for x in d.get(k) or []:
            grades[x["grade"]] = grades.get(x["grade"], 0) + 1
    total = sum(grades.values()) or 1
    pct = int(100 * (grades.get("A", 0) + grades.get("B", 0)) / total + 0.5)
    print("Built %s: %d people, %d sources, %d photos folded in, %d%% of facts verified or strongly supported (%d KB)."
          % (out, len(d["people"]), len(d.get("sources", [])), photos, pct, os.path.getsize(out) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
