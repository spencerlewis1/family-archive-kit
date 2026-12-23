#!/usr/bin/env python3
"""Check a family archive for mistakes and privacy problems.

Usage:  python3 tools/validate.py my-family/archive.json
Exit code 0 = safe to build. Exit code 1 = errors that must be fixed first.
Needs only Python 3. No installs.
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_json, setup_output  # noqa: E402

GRADES = {"A", "B", "C", "D", "E"}
SEEN = {"image", "index", "compiled", "family", "book"}
LIVING_MAY_HAVE = {"id", "name", "sex", "living"}
LISTS = ("people", "parents", "unions", "sources", "places", "media", "stories", "questions", "changelog")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
DATE_RE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")
SSN_RE = re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{4}(?![\d-])")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,2}[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")
CAUSE_RE = re.compile(r"\b(cause of death|died of|died from|suicide|overdose|cancer|tuberculosis|heart attack)\b", re.I)
STREET_RE = re.compile(r"\b\d{1,5}\s+(?:[NSEW]\.?\s+)?(?:[A-Z][\w'’]+\s+){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd|Court|Terrace)\b\.?")
LIFE_RE = re.compile(r"\b(born|birth|birthday|married|marries|wedding|divorced|lives|living in|resides|works|working at|aged|adopted)\b", re.I)


def year_of(ev):
    if isinstance(ev, str):
        ev = {"date": ev}
    m = re.search(r"\d{4}", str((ev if isinstance(ev, dict) else {}).get("date") or ""))
    return int(m.group()) if m else None


def date_problem(s, today=None):
    """None if the date is fine, else ('E' or 'W', what is wrong)."""
    m = DATE_RE.match(str(s))
    if not m:
        return "W", 'write dates as YYYY, YYYY-MM or YYYY-MM-DD, and put words such as "about" in the fact text'
    y, mo, d = (int(x) if x else None for x in m.groups())
    try:
        if datetime.date(y, mo or 1, d or 1) > (today or datetime.date.today()):
            return "E", "is in the future"
    except ValueError:
        return "E", "is not a real calendar date"
    return None


def _before(a, b):
    """True only if date a is certainly earlier than date b, at the precision both have."""
    a, b = str(a or ""), str(b or "")
    if not DATE_RE.match(a) or not DATE_RE.match(b):
        return False
    n = min(len(a), len(b))
    return a[:n] < b[:n]


def _date(ev):
    return ev.get("date") if isinstance(ev, dict) else ev


def check_shape(d):
    """Catch wrongly-shaped data first, so every later check can trust what it reads."""
    bad = []
    if not isinstance(d, dict) or not isinstance(d.get("people"), list):
        return ['The file must be an object with a "people" list.']
    if d.get("meta") is not None and not isinstance(d["meta"], dict):
        bad.append('"meta" must be an object')
    for key in ("title", "headline", "subtitle", "intro", "root", "updated"):
        if isinstance(d.get("meta"), dict) and d["meta"].get(key) is not None and not isinstance(d["meta"][key], str):
            bad.append('meta.%s must be text in quotation marks' % key)
    ev = (d.get("meta") or {}).get("events") if isinstance(d.get("meta"), dict) else None
    if ev is not None and not (isinstance(ev, list) and all(isinstance(x, dict) for x in ev)):
        bad.append('meta.events must be a list like [{"date": "1918-11-11", "text": "..."}]')
    for k in LISTS:
        v = d.get(k)
        if v is None:
            continue
        if not isinstance(v, list):
            bad.append('"%s" must be a list' % k)
            continue
        for i, x in enumerate(v):
            if not isinstance(x, dict):
                bad.append("%s[%d]: must be an object in curly brackets" % (k, i))
                continue
            for key in ("sources", "people", "alt"):
                if x.get(key) is not None and not (isinstance(x[key], list) and all(isinstance(s, str) for s in x[key])):
                    bad.append('%s[%d]: "%s" must be a list of text values in square brackets' % (k, i, key))
            for key in ("id", "name", "title", "text", "note", "notes", "bio", "caption", "credit", "file", "url", "date", "place",
                        "child", "parent", "a", "b", "citation", "repository", "kind", "next", "describe", "image", "source",
                        "sex", "grade", "seen", "status", "data"):
                if x.get(key) is not None and not isinstance(x[key], str):
                    bad.append('%s[%d]: "%s" must be text in quotation marks' % (k, i, key))
            if k == "people":
                for key in ("born", "died"):
                    e = x.get(key)
                    if e is not None and not isinstance(e, (dict, str)):
                        bad.append('people[%d]: "%s" must look like {"date": "1921", "place": "..."}' % (i, key))
                    elif isinstance(e, dict) and any(isinstance(e.get(q), (list, dict)) for q in ("date", "place")):
                        bad.append('people[%d]: the date and place in "%s" must be text' % (i, key))
                fs = x.get("facts")
                if fs is not None and not (isinstance(fs, list) and all(isinstance(f, dict) for f in fs)):
                    bad.append('people[%d]: "facts" must be a list of objects' % i)
                else:
                    for j, f in enumerate(fs or []):
                        for key in ("label", "text", "grade"):
                            if f.get(key) is not None and not isinstance(f[key], str):
                                bad.append('people[%d] fact %d: "%s" must be text in quotation marks' % (i, j, key))
                        s = f.get("sources")
                        if s is not None and not (isinstance(s, list) and all(isinstance(r, str) for r in s)):
                            bad.append('people[%d] fact %d: "sources" must be a list of source ids in square brackets' % (i, j))
    return bad


def free_text(d):
    """Every (where, text) a relative could read, except links."""
    m = d.get("meta") or {}
    for k in ("title", "headline", "subtitle", "intro", "note"):
        if m.get(k):
            yield "meta." + k, str(m[k])
    for p in d.get("people") or []:
        if p.get("bio"):
            yield "%s bio" % p.get("id"), p["bio"]
        for f in p.get("facts") or []:
            yield "%s fact %r" % (p.get("id"), f.get("label")), "%s. %s" % (f.get("label") or "", f.get("text") or "")
    for x in d.get("parents") or []:
        if x.get("note"):
            yield "parent link %s -> %s note" % (x.get("child"), x.get("parent")), x["note"]
    for u in d.get("unions") or []:
        if u.get("note"):
            yield "union %s + %s note" % (u.get("a"), u.get("b")), u["note"]
    for k, keys in (("sources", ("title", "citation", "notes")), ("media", ("title", "caption", "credit", "describe")), ("stories", ("title", "text")),
                    ("questions", ("text", "next")), ("changelog", ("text",))):
        for i, x in enumerate(d.get(k) or []):
            for key in keys:
                if x.get(key):
                    yield "%s %s %s" % (k, x.get("id") or i, key), x[key]


def validate(d, folder=None):
    """Returns (errors, warnings). With a folder, also checks that photograph files are really there."""
    errors = check_shape(d)
    warnings = []
    if errors:
        return errors, warnings
    E, W = errors.append, warnings.append
    meta = d.get("meta") or {}
    people = d["people"]

    def check_date(where, value, required=False):
        if value in (None, ""):
            if required:
                W(f"{where}: is missing")
            return
        bad = date_problem(value)
        if bad:
            (E if bad[0] == "E" else W)(f"{where}: {value!r} {bad[1]}" if bad[0] == "E" else f"{where}: {value!r}: {bad[1]}")

    ids = {}
    for i, p in enumerate(people):
        pid = p.get("id")
        if not pid or not ID_RE.match(pid):
            E(f"people[{i}]: id must be lowercase letters, digits, _ or - (got {pid!r})")
            continue
        if pid in ids:
            E(f"Duplicate person id: {pid}")
        ids[pid] = p
        if not (p.get("name") or "").strip():
            E(f"{pid}: missing name")
        elif p["name"].lower().startswith("replace with"):
            E(f"{pid}: still has the starter's placeholder name. Write the real name")
        if p.get("sex") not in ("M", "F", "U"):
            E(f"{pid}: sex must be M, F or U")
        if not isinstance(p.get("living"), bool):
            E(f'{pid}: "living" must be true or false')
    if meta.get("schema") != 1:
        W("meta.schema should be 1")
    if meta.get("root") not in ids:
        E(f'meta.root must be the id of a person (got {meta.get("root")!r})')
    if not meta.get("title"):
        W("meta.title is empty")
    check_date("meta.updated", meta.get("updated"), True)
    if meta.get("updated") == "2000-01-01":
        W("meta.updated is still the starter's date. Set it to today")
    for i, x in enumerate(meta.get("events") or []):
        check_date(f"meta.events[{i}]", x.get("date"), True)

    sids = {}
    for i, s in enumerate(d.get("sources") or []):
        sid = s.get("id")
        if not sid or not ID_RE.match(sid):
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
        if url and not re.match(r"^https?://", url):
            E(f"source {sid}: url must start with http:// or https://")
        if s.get("seen") in ("image", "index") and not (s.get("citation") or url):
            W(f"source {sid}: add a citation or url so someone else can find the record")
        check_date(f"source {sid} date", s.get("date"))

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
        if grade == "B" and kinds and kinds <= {"compiled", "family"}:
            E(f"{where}: grade {grade} cannot rest only on family memory or compiled trees")

    this_year = datetime.date.today().year
    undated, no_bio, unsupported = [], [], []
    for pid, p in ids.items():
        if p.get("living"):
            extra = sorted(k for k in p if k not in LIVING_MAY_HAVE and p[k] not in (None, "", [], {}))
            if extra:
                E(f"{pid}: is marked living, so must have no other details. Remove: {', '.join(extra)}")
            continue
        born, died = year_of(p.get("born")), year_of(p.get("died"))
        for key in ("born", "died"):
            check_date(f"{pid} {key}.date", _date(p.get(key)))
        if not died and born and this_year - born < 100:
            E(f"{pid}: born {born} with no death recorded. Mark as living, or add the death with a source")
        if _before(_date(p.get("died")), _date(p.get("born"))):
            E(f"{pid}: died before born")
        if born and died and died - born > 115:
            W(f"{pid}: lifespan over 115 years; check the dates")
        if not born and not died:
            undated.append(pid)
        if not p.get("bio"):
            no_bio.append(pid)
        labels = " ".join("%s %s" % (f.get("label"), f.get("text")) for f in p.get("facts") or []).lower()
        for key, words in (("born", ("born", "birth", "baptis", "baptiz", "christen", "aged")), ("died", ("died", "death", "burial", "buried", "grave", "obituary", "probate"))):
            if year_of(p.get(key)) and not any(w in labels for w in words):
                unsupported.append(f"{pid} ({key})")
        for j, f in enumerate(p.get("facts") or []):
            if not f.get("label") or not f.get("text"):
                E(f"{pid}: fact {j} needs a label and text")
            check_refs(f"{pid} fact {f.get('label', j)!r}", f.get("grade"), f.get("sources"))

    def short(xs):
        return "; ".join(xs[:12]) + (" ... and %d more" % (len(xs) - 12) if len(xs) > 12 else "")

    if undated:
        W("marked as having died, but with no dates at all. Make sure the family said so; if unsure, mark them living: " + short(undated))
    if unsupported:
        W("a birth or death date with no fact behind it (add one, with its grade and source): " + short(unsupported))
    if no_bio:
        W("no short life summary (bio) yet: " + short(no_bio))

    seen_pairs = set()
    for i, x in enumerate(d.get("parents") or []):
        c, par = x.get("child"), x.get("parent")
        if c not in ids or par not in ids:
            E(f"parents[{i}]: unknown person ({c!r} -> {par!r})")
            continue
        if c == par:
            E(f"parents[{i}]: a person cannot be their own parent")
            continue
        if (c, par) in seen_pairs:
            E(f"parents[{i}]: duplicate link {c} -> {par}")
        seen_pairs.add((c, par))
        check_refs(f"parent link {c} -> {par}", x.get("grade"), x.get("sources"))
        cb, pb, pd = year_of(ids[c].get("born")), year_of(ids[par].get("born")), year_of(ids[par].get("died"))
        noted = re.search(r"adopt|step|foster|guardian", x.get("note") or "", re.I)
        if cb and pb and cb - pb < 12 and not noted:
            E(f"parent link {c} -> {par}: parent born {pb}, child born {cb}")
        if cb and pb and cb - pb > (55 if ids[par].get("sex") == "F" else 80) and not noted:
            W(f"parent link {c} -> {par}: parent would be {cb - pb} at the birth; check that generations are not mixed up")
        if cb and pd and cb > pd + (0 if ids[par].get("sex") == "F" else 1) and not noted:
            E(f"parent link {c} -> {par}: parent died {pd}, before the child was born in {cb}")
    counts = {}
    for x in d.get("parents") or []:
        if not re.search(r"adopt|step|foster|guardian", x.get("note") or "", re.I):
            counts[x.get("child")] = counts.get(x.get("child"), 0) + 1
    for c, n in counts.items():
        if n > 2:
            W(f"{c}: has {n} parents listed; keep two, and give the others a note such as \"Adoptive father\" or \"Stepmother\"")

    # loops: walk up once, marking people as "in progress" and "finished"
    par_of, state = {}, {}
    for c, par in seen_pairs:
        par_of.setdefault(c, []).append(par)
    for start in par_of:
        if state.get(start):
            continue
        stack = [(start, iter(par_of.get(start, ())))]
        state[start] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
            elif state.get(nxt) == 1:
                E(f"{nxt}: is listed as their own ancestor")
            elif not state.get(nxt):
                state[nxt] = 1
                stack.append((nxt, iter(par_of.get(nxt, ()))))

    couples = set()
    for i, u in enumerate(d.get("unions") or []):
        a, b = u.get("a"), u.get("b")
        if a not in ids or b not in ids:
            E(f"unions[{i}]: unknown person ({a!r} + {b!r})")
            continue
        if a == b:
            E(f"unions[{i}]: a person cannot marry themselves")
            continue
        key = (frozenset((a, b)), u.get("date"))
        if key in couples:
            E(f"unions[{i}]: duplicate of an earlier marriage of {a} + {b}")
        couples.add(key)
        check_refs(f"union {a} + {b}", u.get("grade"), u.get("sources"))
        if ids[a].get("living") or ids[b].get("living"):
            if u.get("date") or u.get("place"):
                E(f"union {a} + {b}: involves a living person, so must have no date or place")
            continue
        check_date(f"union {a} + {b} date", u.get("date"))
        for who in (a, b):
            by = year_of(ids[who].get("born"))
            if _before(_date(ids[who].get("died")), u.get("date")):
                E(f"union {a} + {b}: {who} had died before the marriage date {u['date']}")
            if by and year_of(u.get("date")) and year_of(u["date"]) - by < 13:
                E(f"union {a} + {b}: {who} would be {year_of(u['date']) - by} at the marriage")

    living = {pid for pid, p in ids.items() if p.get("living")}
    for k in ("media", "stories", "questions"):
        seen_ids = set()
        for i, m in enumerate(d.get(k) or []):
            mid = m.get("id")
            if not mid or not ID_RE.match(mid):
                E(f"{k}[{i}]: bad or missing id ({mid!r})")
            elif mid in seen_ids:
                E(f"{k}[{i}]: duplicate id {mid}")
            seen_ids.add(mid)
            for pid in m.get("people") or []:
                if pid not in ids:
                    E(f"{k}[{i}]: unknown person {pid!r}")
                elif pid in living:
                    E(f"{k}[{i}]: " + {"media": f"shows a living person ({pid}); leave living people out of the album",
                                       "stories": f"is about a living person ({pid}); remove them from \"people\" and from the text",
                                       "questions": f"asks about a living person ({pid}); living people are not researched"}[k])
            for r in m.get("sources") or []:
                if r not in sids:
                    E(f"{k}[{i}]: unknown source {r!r}")
    for i, m in enumerate(d.get("media") or []):
        if not (m.get("url") or m.get("file") or m.get("data")):
            E(f"media[{i}]: needs a url or a file")
        if m.get("url") and not re.match(r"^https?://", m["url"]):
            E(f"media[{i}]: url must start with http:// or https://")
        if m.get("kind") not in (None, "portrait", "photo", "document", "place"):
            E(f'media[{i}]: kind must be "portrait", "photo", "document" or "place"')
        if m.get("source") and m["source"] not in sids:
            E(f"media[{i}]: unknown source {m['source']!r}")
        if not m.get("title"):
            W(f"media[{i}]: add a title, so people using a screen reader know what the picture is")
        if m.get("file") and not m.get("credit"):
            W(f"media[{i}]: add a credit saying whose photograph it is")
        if m.get("file") and folder is not None:
            path, home = os.path.realpath(os.path.join(folder, m["file"])), os.path.realpath(folder)
            if not path.startswith(home + os.sep):
                E(f"media[{i}]: {m['file']!r} is outside the family folder. Copy the photograph into media/")
            elif not os.path.isfile(path):
                E(f"media[{i}]: photograph not found: {m['file']!r}. Check the name, or remove the entry")
        check_date(f"media[{i}] date", m.get("date"))
    for i, s in enumerate(d.get("stories") or []):
        if not s.get("title") or not s.get("text"):
            E(f"stories[{i}]: needs a title and text")
        if s.get("image") and s["image"] not in {m.get("id") for m in d.get("media") or []}:
            E(f"stories[{i}]: image must be the id of an entry in media (got {s['image']!r})")
        if not s.get("sources"):
            W(f"stories[{i}]: name the sources it is built from")
    for i, q in enumerate(d.get("questions") or []):
        if not q.get("text"):
            E(f"questions[{i}]: needs text")
        if q.get("status") not in ("open", "answered"):
            E(f'questions[{i}]: status must be "open" or "answered"')
    for i, c in enumerate(d.get("changelog") or []):
        if not c.get("text"):
            E(f"changelog[{i}]: needs text")
        check_date(f"changelog[{i}] date", c.get("date"), True)

    placed = set()
    for i, pl in enumerate(d.get("places") or []):
        if not pl.get("name"):
            E(f"places[{i}]: needs a name")
            continue
        lat, lon = pl.get("lat"), pl.get("lon")
        ok = isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and not isinstance(lat, bool) and not isinstance(lon, bool) and -90 <= lat <= 90 and -180 <= lon <= 180
        if not ok:
            E(f"places[{i}] {pl['name']!r}: lat must be -90..90 and lon -180..180 (numbers, west and south are negative)")
        elif lat == 0 and lon == 0:
            E(f"places[{i}] {pl['name']!r}: 0, 0 is in the ocean. Look up the real position, or leave the place out")
        if pl["name"] in placed:
            E(f"places[{i}]: {pl['name']!r} is listed twice")
        placed.add(pl["name"])
    named = set()
    for p in people:
        if not p.get("living"):
            for key in ("born", "died"):
                ev = p.get(key)
                if isinstance(ev, dict) and ev.get("place"):
                    named.add(str(ev["place"]))
    for u in d.get("unions") or []:
        if u.get("place"):
            named.add(u["place"])
    missing = sorted(named - placed)
    if missing:
        W("not yet on the map (add them to \"places\" with lat and lon): " + short(missing))
    for name in sorted(placed - named):
        W(f"places: {name!r} is not used by any birth, death or marriage (the name must match exactly)")
    if meta.get("headline") and len(str(meta["headline"])) > 80:
        W("meta.headline is long; keep it under about 8 words")

    # Private details anywhere a relative could read them. Links are not checked: record numbers in them look like anything.
    names = {}
    for pid in living:
        w = ids[pid].get("name", "").split()
        if len(w) > 1:
            names[pid] = re.compile(r"\b%s\b(?:\s+\S+){0,2}?\s+%s\b" % (re.escape(w[0]), re.escape(w[-1])), re.I)
    for where, text in free_text(d):
        if SSN_RE.search(text):
            E(f"{where}: contains something shaped like a Social Security number. Remove it")
        if PHONE_RE.search(text):
            W(f"{where}: may contain a phone number. Contact details do not belong in the archive")
        if EMAIL_RE.search(text):
            W(f"{where}: may contain an email address. Contact details do not belong in the archive")
        if STREET_RE.search(text):
            W(f"{where}: may contain a home address. Keep to the town")
        if CAUSE_RE.search(text):
            W(f"{where}: may state a cause of death or a medical detail; the kit's rules leave those out")
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if LIFE_RE.search(sentence):
                for pid, rx in names.items():
                    if rx.search(sentence):
                        W(f"{where}: seems to give details about {pid}, who is living. Remove them")
    used = set()
    for p in people:
        for f in p.get("facts") or []:
            used.update(f.get("sources") or [])
    for k in ("parents", "unions", "stories", "media", "questions"):
        for x in d.get(k) or []:
            used.update(x.get("sources") or [])
    used.update(m["source"] for m in d.get("media") or [] if m.get("source"))
    idle = [sid for sid in sids if sid not in used]
    if idle and len(people) > 1:
        W("sources not cited by anything: " + short(idle))
    return errors, warnings


def main():
    setup_output()
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join("my-family", "archive.json")
    if os.path.isdir(path):
        path = os.path.join(path, "archive.json")
    try:
        d = read_json(path)
    except FileNotFoundError:
        print(f"ERROR: Cannot find {path}. Run this from the kit folder, or give the path to archive.json.")
        return 1
    except json.JSONDecodeError as e:
        print(f"ERROR: {path} is not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}. A comma or quotation mark is probably missing or extra just before that point.")
        return 1
    except UnicodeDecodeError:
        print(f"ERROR: {path} was not saved as UTF-8 text. Save it again choosing the encoding UTF-8.")
        return 1
    errors, warnings = validate(d, os.path.dirname(os.path.abspath(path)))
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("ERROR:", e)
    n = len(d["people"]) if isinstance(d, dict) and isinstance(d.get("people"), list) else 0
    print(f"{path}: {n} people, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
