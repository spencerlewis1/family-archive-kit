#!/usr/bin/env python3
"""Turn a family archive into one self-contained web page.

Usage:  python3 tools/build.py [folder]        (folder defaults to my-family)

Reads   <folder>/archive.json  and photos in  <folder>/media/
Writes  <folder>/archive.html  : open it in any browser, offline. Share that one file.

Needs only Python 3. No installs.
"""
import base64, copy, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import photos  # noqa: E402
from common import read_json, setup_output, write_text  # noqa: E402
from validate import validate  # noqa: E402

TEMPLATE = os.path.join(HERE, "..", "docs", "index.html")
TAG = re.compile(r'(<script id="archive-data" type="application/json">)(.*?)(</script>)', re.S)
BIG_FILE = 24 * 1024 * 1024   # email services and free web hosts refuse files near this size


def strip_living(d):
    """Defence in depth: living people keep only their name and family links."""
    living = set()
    for p in d["people"]:
        if p.get("living"):
            living.add(p["id"])
            for k in list(p):
                if k not in ("id", "name", "sex", "living"):
                    del p[k]
    for u in d.get("unions") or []:
        if u.get("a") in living or u.get("b") in living:
            u.pop("date", None)
            u.pop("place", None)
            if re.search(r"\d", u.get("note") or ""):
                del u["note"]
    for x in d.get("parents") or []:
        # "Born 4 May 1961 by her birth certificate" must not reach the page through a link's note.
        if x.get("child") in living and re.search(r"\d", x.get("note") or ""):
            del x["note"]
    d["media"] = [m for m in d.get("media") or [] if not (set(m.get("people") or []) & living)]
    for k in ("stories", "questions"):
        keep = []
        for s in d.get(k) or []:
            who = s.get("people") or []
            rest = [i for i in who if i not in living]
            if who and not rest:
                continue
            if who:
                s["people"] = rest
            keep.append(s)
        d[k] = keep
    return d


def place_photos(d, folder, put):
    """Prepare each photograph and hand it to put(media entry, bytes, mime). Returns (count, list left out)."""
    n, left, cache = 0, [], os.path.join(folder, "media", ".small")
    before = set(os.listdir(cache)) if os.path.isdir(cache) else set()
    used = set()
    for m in d.get("media") or []:
        f = m.get("file")
        if m.get("data"):
            x = re.match(r"^data:image/[a-z+]+;base64,(.*)$", str(m["data"]), re.S)
            data = photos.clean(base64.b64decode(x.group(1))) if x else None
            kind = photos.sniff(data or b"")
            why = None if kind else "the picture inside the archive is damaged"
        elif f:
            path = os.path.join(folder, f)
            data, kind, why = photos.prepare(path, cache)
            with open(path, "rb") as fh:
                used.add(hashlib.sha256(fh.read()).hexdigest()[:24])
        else:
            continue
        m.pop("data", None)
        m.pop("file", None)
        if why:
            left.append("%s: %s" % (f or m.get("id"), why))
            continue
        put(m, data, kind)
        n += 1
    for name in before:
        if name.split("-")[0] not in used:      # a photograph the family removed must not linger here
            os.remove(os.path.join(cache, name))
    return n, left


def inline(m, data, kind):
    m["data"] = "data:%s;base64,%s" % (kind, base64.b64encode(data).decode())


def page(d):
    """The finished web page for this archive."""
    payload = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "").replace("\u2029", "")
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    if not TAG.search(html):
        raise SystemExit("The template docs/index.html is missing its data slot. Re-download the kit.")
    html = TAG.sub(lambda m: m.group(1) + payload + m.group(3), html, count=1)
    title = str((d.get("meta") or {}).get("title") or "Family Archive")
    return html.replace("<title>Family Archive</title>", "<title>%s</title>" % title.replace("&", "&amp;").replace("<", "&lt;"), 1)


def verified_percent(d):
    grades = {}
    for p in d["people"]:
        for f in p.get("facts") or []:
            grades[f["grade"]] = grades.get(f["grade"], 0) + 1
    for k in ("parents", "unions"):
        for x in d.get(k) or []:
            grades[x["grade"]] = grades.get(x["grade"], 0) + 1
    return int(100 * (grades.get("A", 0) + grades.get("B", 0)) / (sum(grades.values()) or 1) + 0.5)


def load_checked(folder):
    """The archive, checked and with living people's details removed, or None after printing what is wrong."""
    src = os.path.join(folder, "archive.json")
    if not os.path.isfile(src):
        print(f"ERROR: Cannot find {src}. Run this from the kit folder, or give the folder that holds archive.json.")
        return None
    try:
        d = read_json(src)
    except ValueError as e:
        print(f"ERROR: {src} cannot be read: {e}. Run tools/validate.py for the exact place.")
        return None
    errors, warnings = validate(d, folder)
    for w in warnings:
        print("warning:", w)
    if errors:
        for e in errors:
            print("ERROR:", e)
        print(f"Not built: fix the {len(errors)} error(s) above in {src} first. The previous archive.html, if any, is unchanged.")
        return None
    return strip_living(d)


def build(folder):
    d = load_checked(folder)
    if d is None:
        return None
    one = copy.deepcopy(d)
    n, left = place_photos(one, folder, inline)
    out = os.path.join(folder, "archive.html")
    write_text(out, page(one))
    for x in left:
        print("PHOTO LEFT OUT:", x)
    size = os.path.getsize(out)
    if size > BIG_FILE:
        print("note: archive.html is %d MB. That is too large for most email. Publishing with tools/publish.py still works; for email, keep fewer photographs." % (size // 1048576))
    print("Built %s: %d people, %d sources, %d photos folded in, %d%% of facts verified or strongly supported (%d KB)."
          % (out, len(d["people"]), len(d.get("sources") or []), n, verified_percent(d), size // 1024))
    return d


def main():
    setup_output()
    folder = sys.argv[1] if len(sys.argv) > 1 else "my-family"
    return 0 if build(folder) is not None else 1


if __name__ == "__main__":
    sys.exit(main())
