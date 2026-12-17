#!/usr/bin/env python3
"""Check a family archive for mistakes and privacy problems.

Usage:  python3 tools/validate.py my-family/archive.json
Exit code 0 = safe to build. Exit code 1 = errors that must be fixed first.
Needs only Python 3. No installs.
"""
import json, re, sys, datetime

GRADES = {"A", "B", "C", "D", "E"}
SEEN = {"image", "index", "compiled", "family", "book"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
DATE_RE = re.compile(r"^(\d{4})(-\d{2})?(-\d{2})?$")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
CAUSE_RE = re.compile(r"\b(cause of death|died of|died from|suicide|overdose)\b", re.I)


def year_of(ev):
    if isinstance(ev, str):
        ev = {"date": ev}
    m = re.search(r"\d{4}", str((ev or {}).get("date", "")))
    return int(m.group()) if m else None


def validate(d):
    errors, warnings = [], []
    E, W = errors.append, warnings.append
    if not isinstance(d, dict) or not isinstance(d.get("people"), list):
        return ['The file must be an object with a "people" list.'], []
    meta = d.get("meta") or {}
    people = d["people"]
    ids = {}
    for i, p in enumerate(people):
        pid = p.get("id") if isinstance(p, dict) else None
        if not pid or not ID_RE.match(str(pid)):
            E(f"people[{i}]: id must be lowercase letters, digits, _ or - (got {pid!r})")
            continue
        if pid in ids:
            E(f"Duplicate person id: {pid}")
        ids[pid] = p
        if not p.get("name"):
            E(f"{pid}: missing name")
        if p.get("sex") not in ("M", "F", "U", None):
            E(f"{pid}: sex must be M, F or U")
        if not isinstance(p.get("living"), bool):
            E(f'{pid}: "living" must be true or false')
    if meta.get("root") not in ids:
        E(f'meta.root must be the id of a person (got {meta.get("root")!r})')
    if not meta.get("title"):
        W("meta.title is empty")

    sources = d.get("sources") or []
    sids = {}
    for i, s in enumerate(sources):
        sid = s.get("id") if isinstance(s, dict) else None
        if not sid or not ID_RE.match(str(sid)):
            E(f"sources[{i}]: bad or missing id ({sid!r})")
            continue
        if sid in sids:
            E(f"Duplicate source id: {sid}")
        sids[sid] = s
        if not s.get("title"):
            E(f"source {sid}: missing title")
        if s.get("seen") not in SEEN:
            E(f'source {sid}: "seen" must be one of {sorted(SEEN)}')
        url = s.get("url")
        if url and not re.match(r"^https?://", str(url)):
            E(f"source {sid}: url must start with http:// or https://")
        if s.get("seen") in ("image", "index") and not (s.get("citation") or url):
            W(f"source {sid}: add a citation or url so someone else can find the record")

    def check_refs(where, grade, refs):
        if grade not in GRADES:
            E(f"{where}: grade must be one of A B C D E (got {grade!r})")
        refs = refs or []
        if not refs:
            E(f"{where}: needs at least one source")
        for r in refs:
            if r not in sids:
                E(f"{where}: unknown source {r!r}")
        kinds = {sids[r].get("seen") for r in refs if r in sids}
        if grade == "A" and "image" not in kinds:
            E(f"{where}: grade A needs a source whose original was read (seen: image)")
        if grade in ("A", "B") and kinds and kinds <= {"compiled", "family"}:
            E(f"{where}: grade {grade} cannot rest only on family memory or compiled trees")

    this_year = datetime.date.today().year
    for pid, p in ids.items():
        born, died = year_of(p.get("born")), year_of(p.get("died"))
        for key in ("born", "died"):
            ev = p.get(key)
            if isinstance(ev, dict) and ev.get("date") and not DATE_RE.match(str(ev["date"])) and not re.search(r"\d{4}", str(ev["date"])):
                W(f"{pid}: {key}.date {ev['date']!r} has no year")
        if p.get("living"):
            if p.get("born") or p.get("died") or p.get("facts") or p.get("bio"):
                E(f"{pid}: is marked living, so must have no dates, places, bio or facts")
        else:
            if not died and born and this_year - born < 100:
                E(f"{pid}: born {born} with no death recorded. Mark as living, or add the death with a source")
            if born and died and died < born:
                E(f"{pid}: died before born")
            if born and died and died - born > 115:
                W(f"{pid}: lifespan over 115 years; check the dates")
        for j, f in enumerate(p.get("facts") or []):
            if not f.get("label") or not f.get("text"):
                E(f"{pid}: fact {j} needs a label and text")
            check_refs(f"{pid} fact {f.get('label', j)!r}", f.get("grade"), f.get("sources"))
            if CAUSE_RE.search(str(f.get("text", ""))):
                W(f"{pid}: fact {f.get('label')!r} may state a cause of death; the kit's rules leave those out")

    seen_pairs = set()
    for i, x in enumerate(d.get("parents") or []):
        c, par = x.get("child"), x.get("parent")
        if c not in ids or par not in ids:
            E(f"parents[{i}]: unknown person ({c!r} -> {par!r})")
            continue
        if c == par:
            E(f"parents[{i}]: a person cannot be their own parent")
        if (c, par) in seen_pairs:
            E(f"parents[{i}]: duplicate link {c} -> {par}")
        seen_pairs.add((c, par))
        check_refs(f"parent link {c} -> {par}", x.get("grade"), x.get("sources"))
        cb, pb = year_of(ids[c].get("born")), year_of(ids[par].get("born"))
        if cb and pb and cb - pb < 12:
            E(f"parent link {c} -> {par}: parent born {pb}, child born {cb}")
        if cb and pb and cb - pb > 80:
            W(f"parent link {c} -> {par}: parent would be over 80 at the birth")
    counts = {}
    for c, _ in seen_pairs:
        counts[c] = counts.get(c, 0) + 1
    for c, n in counts.items():
        if n > 2:
            W(f"{c}: has {n} parents listed; keep only two unless adoption or step-parents are noted")

    # loops
    par_of = {}
    for c, par in seen_pairs:
        par_of.setdefault(c, []).append(par)
    def has_loop(start):
        stack, seen = list(par_of.get(start, [])), set()
        while stack:
            n = stack.pop()
            if n == start:
                return True
            if n in seen:
                continue
            seen.add(n)
            stack.extend(par_of.get(n, []))
        return False
    for c in par_of:
        if has_loop(c):
            E(f"{c}: is listed as their own ancestor")

    for i, u in enumerate(d.get("unions") or []):
        if u.get("a") not in ids or u.get("b") not in ids:
            E(f"unions[{i}]: unknown person")
            continue
        check_refs(f"union {u['a']} + {u['b']}", u.get("grade"), u.get("sources"))
        if (ids[u["a"]].get("living") or ids[u["b"]].get("living")) and (u.get("date") or u.get("place")):
            E(f"union {u['a']} + {u['b']}: involves a living person, so must have no date or place")

    for i, m in enumerate(d.get("media") or []):
        for pid in m.get("people") or []:
            if pid not in ids:
                E(f"media[{i}]: unknown person {pid!r}")
            elif ids[pid].get("living"):
                E(f"media[{i}]: shows a living person ({pid}); leave living people out of the album")
        if not (m.get("url") or m.get("file") or m.get("data")):
            E(f"media[{i}]: needs a url or a file")
        if m.get("file") and not m.get("credit"):
            W(f"media[{i}]: add a credit saying whose photograph it is")
    for key in ("stories", "questions"):
        for i, s in enumerate(d.get(key) or []):
            for pid in s.get("people") or []:
                if pid not in ids:
                    E(f"{key}[{i}]: unknown person {pid!r}")
            for r in s.get("sources") or []:
                if r not in sids:
                    E(f"{key}[{i}]: unknown source {r!r}")

    placed = set()
    for i, pl in enumerate(d.get("places") or []):
        if not isinstance(pl, dict) or not pl.get("name"):
            E(f"places[{i}]: needs a name")
            continue
        lat, lon = pl.get("lat"), pl.get("lon")
        ok = isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and not isinstance(lat, bool) and -90 <= lat <= 90 and -180 <= lon <= 180
        if not ok:
            E(f"places[{i}] {pl['name']!r}: lat must be -90..90 and lon -180..180 (numbers, west and south are negative)")
        placed.add(pl["name"])
    named = set()
    for p in people:
        if isinstance(p, dict) and not p.get("living"):
            for key in ("born", "died"):
                ev = p.get(key)
                if isinstance(ev, dict) and ev.get("place"):
                    named.add(ev["place"])
    for u in d.get("unions") or []:
        if u.get("place"):
            named.add(u["place"])
    missing = sorted(named - placed)
    if missing:
        W("not yet on the map (add them to \"places\" with lat and lon): " + "; ".join(missing[:12]) + (" ..." if len(missing) > 12 else ""))
    for name in sorted(placed - named):
        W(f"places: {name!r} is not used by any birth, death or marriage (the name must match exactly)")
    if meta.get("headline") and len(str(meta["headline"])) > 80:
        W("meta.headline is long; keep it under about 8 words")

    blob = json.dumps(d, ensure_ascii=False)
    if SSN_RE.search(blob):
        E("The file contains something shaped like a Social Security number. Remove it.")
    if PHONE_RE.search(blob):
        W("The file may contain a phone number. Contact details do not belong in the archive.")
    if EMAIL_RE.search(blob):
        W("The file may contain an email address. Contact details do not belong in the archive.")
    used = set()
    for p in people:
        for f in (p.get("facts") or []) if isinstance(p, dict) else []:
            used.update(f.get("sources") or [])
    for k in ("parents", "unions", "stories"):
        for x in d.get(k) or []:
            used.update(x.get("sources") or [])
    for sid in sids:
        if sid not in used:
            W(f"source {sid}: is not cited by anything")
    return errors, warnings


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "my-family/archive.json"
    try:
        d = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        print(f"Cannot find {path}")
        return 1
    except json.JSONDecodeError as e:
        print(f"{path} is not valid JSON: {e}")
        return 1
    errors, warnings = validate(d)
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("ERROR:", e)
    n = len(d.get("people", [])) if isinstance(d, dict) else 0
    print(f"{path}: {n} people, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
