"""Invented families of different sizes and shapes, used by every test. None of these people ever existed.

Usage:  python3 tests/families.py FOLDER      writes one family folder per shape into FOLDER
"""
import json, os, random, shutil, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PHOTOS = os.path.join(ROOT, "docs", "media")
FAM = {"id": "family", "title": "What the family told us", "kind": "Family knowledge", "seen": "family", "date": "2026-01-10"}


def person(pid, name, sex="U", born=None, died=None, place=None, living=False, **more):
    if living:
        return {"id": pid, "name": name, "sex": sex, "living": True}
    p = {"id": pid, "name": name, "sex": sex, "living": False, "bio": "%s is an invented person." % name, "facts": []}
    if born:
        p["born"] = {"date": str(born), "place": place} if place else {"date": str(born)}
        p["facts"].append({"label": "Birth", "text": "Born %s." % born, "grade": "D", "sources": ["family"]})
    if died:
        p["died"] = {"date": str(died)}
        p["facts"].append({"label": "Death", "text": "Died %s." % died, "grade": "D", "sources": ["family"]})
    p.update(more)
    return p


def link(child, parent, grade="D", **more):
    return dict({"child": child, "parent": parent, "grade": grade, "sources": ["family"]}, **more)


def pair(a, b, grade="D", **more):
    return dict({"a": a, "b": b, "grade": grade, "sources": ["family"]}, **more)


def archive(title, root, people, parents=(), unions=(), **more):
    d = {"meta": {"schema": 1, "title": title, "root": root, "updated": "2026-03-01"}, "people": people, "parents": list(parents),
         "unions": list(unions), "sources": [dict(FAM)], "places": [], "media": [], "stories": [], "questions": [], "changelog": []}
    d.update(more)
    return d


def tiny():
    """What exists five minutes after Start: one living person."""
    return archive("The Quill Family Archive", "robin", [person("robin", "Robin Quill", living=True)])


def small():
    """Three generations, one photograph of a place, one story, one question."""
    d = archive("The Ashdown Family Archive", "sam",
                [person("sam", "Sam Ashdown", living=True), person("lee", "Lee Ashdown", "M", 1931, 1999, "Millbrook, Iowa"),
                 person("vera", "Vera Pell Ashdown", "F", 1934, 2011), person("otto", "Otto Ashdown", "M", 1902, 1970, "Millbrook, Iowa")],
                [link("sam", "lee"), link("sam", "vera"), link("lee", "otto")], [pair("lee", "vera", date="1955-06-04", place="Millbrook, Iowa")],
                places=[{"name": "Millbrook, Iowa", "lat": 42.1, "lon": -93.2}],
                media=[{"id": "street", "kind": "place", "title": "Main Street", "file": "media/street.jpg", "people": ["otto"], "credit": "Invented family"}],
                stories=[{"id": "shop", "title": "The shop on Main Street", "text": "Otto kept a shop.\n\nNobody remembers its name.", "people": ["otto"], "sources": ["family"], "image": "street"}],
                questions=[{"id": "otto-parents", "text": "Who were Otto's parents?", "next": "Look for his birth register entry.", "status": "open", "people": ["otto"]}])
    return d


def world():
    """Names, alphabets and a title that break careless code."""
    return archive("The Łuczak-O’Néill Family Archive", "zoe",
                   [person("zoe", "Zoë Łuczak-O’Néill", "F", living=True), person("lukasz", "Łukasz Łuczak", "M", 1899, 1980, "Łódź, Poland"),
                    person("yuki", "山田 雪", "F", 1903, 1991, "京都, Japan"), person("amal", "أمل حداد", "F", 1870, 1941),
                    person("quote", 'Mary "Polly" O\'Dell <Smith> & Sons', "F", 1868, 1950), person("long", "Bartholomew-Maximilian Featherstonehaugh-Cholmondeley Wolfeschlegelsteinhausen", "M", 1860, 1930)],
                   [link("zoe", "lukasz"), link("zoe", "yuki"), link("lukasz", "amal"), link("lukasz", "long"), link("yuki", "quote")],
                   places=[{"name": "Łódź, Poland", "lat": 51.76, "lon": 19.46}, {"name": "京都, Japan", "lat": 35.01, "lon": 135.77}])


def tangled():
    """Two mothers, adoption with three parents, cousins who married, a remarriage, unknown sexes."""
    return archive("The Merrow Family Archive", "kit",
                   [person("kit", "Kit Merrow", living=True), person("ann", "Ann Merrow", "F", 1930, 2001), person("bea", "Bea Stone", "F", 1932, 2010),
                    person("cy", "Cy Merrow", "M", 1900, 1960), person("di", "Di Merrow", "F", 1904, 1981), person("eli", "Eli Merrow", "M", 1875, 1940),
                    person("flo", "Flo Merrow", "F", 1878, 1950), person("gus", "Gus Merrow", "M", 1845, 1910), person("hal", "Hal Reed", "U", 1901, 1977)],
                   [link("kit", "ann"), link("kit", "bea"), link("ann", "cy"), link("ann", "di"), link("ann", "hal", note="Adopted in 1935."),
                    link("cy", "eli"), link("di", "flo"), link("eli", "gus"), link("flo", "gus")],
                   [pair("ann", "bea"), pair("cy", "di", date="1925"), pair("di", "hal", date="1962")])


def modern():
    """Mostly living people: almost everything must stay hidden."""
    ps = [person("p%d" % i, "Person%d Vale" % i, living=True) for i in range(14)] + [person("gran", "Gran Vale", "F", 1920, 2004)]
    return archive("The Vale Family Archive", "p0", ps, [link("p%d" % i, "gran") for i in range(5)] + [link("p%d" % (i + 5), "p%d" % (i % 5)) for i in range(9)])


def large(n=300, photos=60):
    """Nine generations of ancestors and their other children, with photographs."""
    rnd = random.Random(7)
    first = {"M": ["John", "Peter", "Amos", "Carl", "Hugh", "Silas", "Owen"], "F": ["Mary", "Ruth", "Edith", "Clara", "Agnes", "Nell", "Dora"]}
    last = ["Harrow", "Finn", "Lark", "Moss", "Thorne", "Wick", "Dale", "Frost", "Penn", "Rowe"]
    towns = [("Town%d, Ohio" % i, 39 + i * .2, -83 + i * .3) for i in range(12)] + [("Port%d, Ireland" % i, 52 + i * .3, -8 + i * .2) for i in range(4)]
    ps, par, uni, kids, q = [person("root", "Jo Harrow", living=True)], [], [], 0, [("root", 1960, 0)]
    while q and len(ps) < n:
        child, year, gen = q.pop(0)
        if gen > 8:
            continue
        duo = []
        for s in "MF":
            pid, b = "x%d" % len(ps), year - rnd.randint(22, 34)
            ps.append(person(pid, "%s %s" % (rnd.choice(first[s]), rnd.choice(last)), s, b, b + rnd.randint(40, 90), rnd.choice(towns)[0]))
            par.append(link(child, pid, rnd.choice("CD")))
            duo.append(pid)
            if rnd.random() < .93:
                q.append((pid, b, gen + 1))
        uni.append(pair(duo[0], duo[1]))
        for _ in range(rnd.randint(0, 3)):
            pid, b = "x%d" % len(ps), year + rnd.randint(-3, 3)
            if b <= 1930:
                ps.append(person(pid, "%s %s" % (rnd.choice(first["M"]), rnd.choice(last)), "M", b, b + rnd.randint(1, 80)))
                par += [link(pid, duo[0]), link(pid, duo[1])]
    dead = [p["id"] for p in ps if not p["living"]]
    used = {(p.get("born") or {}).get("place") for p in ps}
    return archive("The Harrow Family Archive", "root", ps, par, uni,
                   places=[{"name": a, "lat": b, "lon": c} for a, b, c in towns if a in used],
                   sources=[dict(FAM)] + [{"id": "s%d" % i, "title": "Record %d" % i, "kind": "Census", "seen": "index", "citation": "Page %d" % i} for i in range(150)],
                   media=[{"id": "m%d" % i, "title": "Photograph %d" % i, "file": "media/p%d.jpg" % i, "people": [dead[i % len(dead)]], "credit": "Invented family"} for i in range(photos)])


SHAPES = {"tiny": tiny, "small": small, "world": world, "tangled": tangled, "modern": modern, "large": large}


def write(name, folder):
    """Writes the family as a folder like my-family/ and returns its data."""
    d = SHAPES[name]()
    os.makedirs(os.path.join(folder, "media"), exist_ok=True)
    have = sorted(os.listdir(PHOTOS))
    for i, m in enumerate(d["media"]):
        shutil.copyfile(os.path.join(PHOTOS, "main-street.jpg" if m.get("kind") == "place" else have[i % len(have)]), os.path.join(folder, m["file"]))
    with open(os.path.join(folder, "archive.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d


if __name__ == "__main__":
    for shape in SHAPES:
        write(shape, os.path.join(sys.argv[1], shape))
