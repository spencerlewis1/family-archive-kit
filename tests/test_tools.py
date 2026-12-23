"""Tests for the kit's Python tools. Needs only Python 3:   python3 -m unittest discover -s tests"""
import base64, contextlib, copy, io, json, os, shutil, struct, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import build, common, families, inbox, photos, publish, validate  # noqa: E402

JPG = os.path.join(ROOT, "docs", "media", "main-street.jpg")
SECRET = b"GPS 41.12345N 081.54321W"


def open_bytes(*p):
    with open(os.path.join(*p), "rb") as f:
        return f.read()


def data_in(html):
    return json.loads(build.TAG.search(html).group(2))


def exif(orientation=6, extra=SECRET):
    t = b"MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01" + struct.pack(">H", orientation) + b"\0\0\0\0\0\0" + extra
    seg = b"Exif\0\0" + t
    return b"\xff\xe1" + struct.pack(">H", len(seg) + 2) + seg


def jpg_with_secrets():
    with open(JPG, "rb") as f:
        b = f.read()
    note = b"\xff\xfe" + struct.pack(">H", len(SECRET) + 2) + SECRET
    return b[:2] + exif() + note + b[2:] + b"trailing video " + SECRET


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def family(self, name):
        d = families.write(name, self.dir)
        return d

    def save(self, d):
        common.write_json(os.path.join(self.dir, "archive.json"), d)

    def run_tool(self, fn, *a, **k):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            r = fn(*a, **k)
        return r, out.getvalue()

    def read(self, *p):
        with open(os.path.join(self.dir, *p), encoding="utf-8") as f:
            return f.read()


class Validator(unittest.TestCase):
    def errors(self, change=None, name="small"):
        d = families.SHAPES[name]()
        if change:
            change(d)
        return validate.validate(d)

    def refuses(self, words, change, name="small"):
        e, _ = self.errors(change, name)
        self.assertTrue(any(words in x for x in e), "expected %r in %s" % (words, e))

    def warns(self, words, change, name="small"):
        e, w = self.errors(change, name)
        self.assertEqual(e, [])
        self.assertTrue(any(words in x for x in w), "expected %r in %s" % (words, w))

    def test_every_invented_family_passes(self):
        for name in families.SHAPES:
            with self.subTest(name):
                self.assertEqual(self.errors(name=name)[0], [])

    def test_example_is_spotless(self):
        with open(os.path.join(ROOT, "docs", "example.json"), encoding="utf-8") as f:
            self.assertEqual(validate.validate(json.load(f), os.path.join(ROOT, "docs")), ([], []))

    def test_starter_only_wants_a_real_name(self):
        with open(os.path.join(ROOT, "starter", "archive.json"), encoding="utf-8") as f:
            e, _ = validate.validate(json.load(f))
        self.assertEqual(len(e), 1)
        self.assertIn("placeholder", e[0])

    def test_living_people_stay_private(self):
        for key, v in (("born", {"date": "1970"}), ("bio", "x"), ("facts", [{"label": "a", "text": "b", "grade": "D", "sources": ["family"]}]),
                       ("died", {"place": "x"}), ("email", "a"), ("alt", ["x"])):
            with self.subTest(key):
                self.refuses("is marked living", lambda d: d["people"][0].update({key: v}))
        self.refuses("no date or place", lambda d: d["unions"].append(families.pair("sam", "otto", date="1990")))
        self.refuses("shows a living person", lambda d: d["media"][0]["people"].append("sam"))
        self.refuses("about a living person", lambda d: d["stories"][0]["people"].append("sam"))
        self.refuses("asks about a living person", lambda d: d["questions"][0]["people"].append("sam"))
        self.refuses("Mark as living", lambda d: (d["people"][1].pop("died"), d["people"][1].update(born={"date": "1961"})))
        self.refuses("Social Security", lambda d: d["people"][1].update(bio="Number 123-45-6789."))
        self.warns("who is living", lambda d: d["stories"][0].update(text="His grandson Sam Ashdown was born in 1960."))
        self.warns("home address", lambda d: d["people"][1].update(bio="He lived at 214 Oak Street in Millbrook."))
        self.warns("phone number", lambda d: d["people"][1].update(bio="Call 330-555-0142."))
        self.warns("email address", lambda d: d["people"][1].update(bio="Write to a@example.com."))
        self.warns("cause of death", lambda d: d["people"][1].update(bio="He died of influenza."))

    def test_impossible_lives(self):
        self.refuses("died before born", lambda d: d["people"][1].update(died={"date": "1920"}))
        self.refuses("parent born", lambda d: d["people"][3].update(born={"date": "1925"}))
        self.refuses("before the child was born", lambda d: d["people"][3].update(died={"date": "1920"}))
        self.refuses("own ancestor", lambda d: d["parents"].append(families.link("otto", "lee")))
        self.refuses("own parent", lambda d: d["parents"].append(families.link("otto", "otto")))
        self.refuses("had died before the marriage", lambda d: d["unions"][0].update(date="2000"))
        self.refuses("marry themselves", lambda d: d["unions"].append(families.pair("lee", "lee")))
        self.refuses("1955-02-30", lambda d: d["unions"][0].update(date="1955-02-30"))
        self.refuses("2999", lambda d: d["people"][1].update(died={"date": "2999"}))
        self.warns("write dates as", lambda d: d["people"][3].update(born={"date": "about 1902"}))

    def test_evidence_rules(self):
        self.refuses("whose original was read", lambda d: d["parents"][0].update(grade="A"))
        self.refuses("cannot rest only on", lambda d: d["parents"][0].update(grade="B"))
        self.refuses("at least one source", lambda d: d["parents"][0].update(sources=[]))
        self.refuses("unknown source", lambda d: d["parents"][0].update(sources=["nope"]))
        self.refuses("grade must be", lambda d: d["parents"][0].update(grade="Z"))

    def test_adoption_needs_a_note(self):
        self.assertFalse([w for w in self.errors(name="tangled")[1] if "parents listed" in w])
        self.warns("3 parents listed", lambda d: [x.pop("note", 0) for x in d["parents"]], "tangled")

    def test_wrong_shapes_are_explained_never_a_crash(self):
        for bad in (None, [], {}, {"people": {}}, {"people": [1]}, {"people": [], "meta": []}, {"people": [{"id": 3}]}, {"people": [{"id": "a", "facts": "x"}]},
                    {"people": [{"id": "a", "facts": [{"sources": "x"}]}]}, {"people": [], "media": "x"}, {"people": [], "meta": {"events": [1]}},
                    {"people": [{"id": "a", "name": "A", "born": 1921}]}, {"people": [], "parents": [{"child": [], "parent": {}}]}):
            with self.subTest(bad=bad):
                self.assertTrue(validate.validate(bad)[0])

    def test_damaged_large_family_never_crashes(self):
        import random
        rnd, base = random.Random(1), families.large(40, 5)
        for _ in range(400):
            d = copy.deepcopy(base)
            for _ in range(3):
                node = d
                while isinstance(node, (dict, list)) and node:
                    k = rnd.choice(list(node) if isinstance(node, dict) else range(len(node)))
                    if not isinstance(node[k], (dict, list)) or rnd.random() < .25:
                        node[k] = rnd.choice([None, "", 5, "x", [], {}, [1], True, "1890-13-45", -1.5])
                        break
                    node = node[k]
            validate.validate(d)

    def test_command_line_messages(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "archive.json")
            for text, words in ((b'{"people": [,]}', "not valid JSON at line 1"), (b"\xff\xfe\x00", "UTF-8"), (None, "Cannot find")):
                if text is not None:
                    with open(p, "wb") as f:
                        f.write(text)
                elif os.path.exists(p):
                    os.remove(p)
                r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "validate.py"), t], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                self.assertEqual(r.returncode, 1)
                self.assertIn(words, r.stdout.decode("utf-8"))


class Photos(Folder):
    def test_hidden_location_is_removed_and_direction_kept(self):
        c = photos.clean(jpg_with_secrets())
        self.assertNotIn(SECRET, c)
        self.assertEqual(photos.sniff(c), "image/jpeg")
        self.assertIn(b"Exif", c)                       # only the "which way up" marker
        i = c.index(b"Exif")
        self.assertEqual(photos._orientation(c[i:i + 60]), 6)
        self.assertEqual(photos.clean(c), c)

    def test_png_text_is_removed(self):
        import zlib

        def chunk(t, b):
            return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"tEXt", b"Comment\0" + SECRET) + chunk(b"IDAT", zlib.compress(b"\0\1\2\3")) + chunk(b"IEND", b"")
        c = photos.clean(png)
        self.assertNotIn(SECRET, c)
        self.assertIn(b"IDAT", c)

    def test_big_photo_is_shrunk_if_possible_and_reported_if_not(self):
        p = os.path.join(self.dir, "big.jpg")
        with open(JPG, "rb") as f:
            b = f.read()
        pad = b"\xff\xfe" + struct.pack(">H", 65000) + b"x" * 64998
        with open(p, "wb") as f:
            f.write(b[:2] + pad * 30 + b[2:])
        with mock.patch.object(photos, "SHRINKERS", []):
            self.assertIn("too large", photos.prepare(p)[2])
        data, kind, why = photos.prepare(p, os.path.join(self.dir, "c"))
        if data is None:
            self.skipTest("nothing on this computer can shrink photographs")
        self.assertLess(len(data), 500000)
        self.assertEqual(photos.prepare(p, os.path.join(self.dir, "c"))[0], data)

    def test_wrong_files_are_reported(self):
        for name, b, words in (("a.jpg", b"not a picture", "not a JPG"), ("b.heic", b"\0\0\0\x18ftypheic", "not a JPG"), ("c.jpg", b"\xff\xd8\xff\xe0", "damaged")):
            p = os.path.join(self.dir, name)
            with open(p, "wb") as f:
                f.write(b)
            with mock.patch.object(photos, "SHRINKERS", []):
                self.assertIn(words, photos.prepare(p)[2])


class Build(Folder):
    def test_every_family_builds(self):
        for name in families.SHAPES:
            with self.subTest(name):
                self.dir = tempfile.mkdtemp()
                self.addCleanup(shutil.rmtree, self.dir, True)
                src = self.family(name)
                r, out = self.run_tool(build.build, self.dir)
                self.assertIsNotNone(r, out)
                html = self.read("archive.html")
                d = data_in(html)
                self.assertEqual(len(d["people"]), len(src["people"]))
                self.assertEqual(len([m for m in d["media"] if m.get("data")]), len(src["media"]))
                self.assertNotIn("media/", json.dumps([m.get("file") for m in d["media"]]))
                self.assertEqual(html.count("</script>"), 2)

    def test_living_details_are_stripped_even_without_the_validator(self):
        d = self.family("small")
        d["people"][0].update(born={"date": "1961-07-31"}, bio="PRIVATE", facts=[{"text": "PRIVATE"}])
        d["parents"][0]["note"] = "PRIVATE 1961"
        d["unions"].append({"a": "sam", "b": "otto", "date": "PRIVATE", "place": "PRIVATE", "note": "PRIVATE 1990"})
        d["media"].append({"id": "p", "people": ["sam"], "title": "PRIVATE"})
        d["stories"].append({"id": "p", "people": ["sam"], "text": "PRIVATE"})
        d["questions"].append({"id": "p", "people": ["sam"], "text": "PRIVATE"})
        t = json.dumps(build.strip_living(d))
        self.assertNotIn("PRIVATE", t)
        self.assertNotIn("1961", t)

    def test_errors_leave_the_old_page_alone(self):
        d = self.family("small")
        self.run_tool(build.build, self.dir)
        before = self.read("archive.html")
        d["people"][0]["bio"] = "secret"
        self.save(d)
        r, out = self.run_tool(build.build, self.dir)
        self.assertIsNone(r)
        self.assertIn("Not built", out)
        self.assertEqual(self.read("archive.html"), before)

    def test_text_cannot_become_code(self):
        d = self.family("small")
        d["people"][1]["bio"] = "</script><script>alert(1)</script>\u2028"
        d["meta"]["title"] = "The </title><b>x Family Archive"
        self.save(d)
        self.run_tool(build.build, self.dir)
        html = self.read("archive.html")
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("</title><b>", html)

    def test_lost_and_unreadable_photos_are_named(self):
        self.family("small")
        with open(os.path.join(self.dir, "media", "street.jpg"), "wb") as f:
            f.write(b"broken")
        with mock.patch.object(photos, "SHRINKERS", []):
            r, out = self.run_tool(build.build, self.dir)
        self.assertIsNotNone(r)
        self.assertIn("PHOTO LEFT OUT: media/street.jpg", out)
        os.remove(os.path.join(self.dir, "media", "street.jpg"))
        r, out = self.run_tool(build.build, self.dir)
        self.assertIsNone(r)
        self.assertIn("photograph not found", out)

    def test_files_saved_by_notepad_or_copied_from_a_chat(self):
        text = json.dumps(families.small())
        with tempfile.TemporaryDirectory() as t:
            for t2 in ("\ufeff" + text, "```json\n" + text + "\n```\n"):
                p = os.path.join(t, "a.json")
                with open(p, "w", encoding="utf-8") as f:
                    f.write(t2)
                self.assertEqual(len(common.read_json(p)["people"]), 4)


class StartToContinue(Folder):
    """The steps README.md gives the assistant, carried out for an invented family."""

    def tool(self, name, *a):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", name), self.dir] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode, r.stdout.decode("utf-8")

    def test_the_whole_way(self):
        # Start: copy the starter, enter the interview, check, build.
        shutil.rmtree(self.dir)
        shutil.copytree(os.path.join(ROOT, "starter"), self.dir)
        code, out = self.tool("build.py")
        self.assertEqual(code, 1)
        self.assertIn("placeholder", out)
        d = json.loads(self.read("archive.json"))
        cite = {"grade": "D", "sources": ["family-knowledge"]}
        d["meta"].update(title="The Brightwater Family Archive", root="noor_brightwater", updated="2026-03-01")
        d["people"] = [{"id": "noor_brightwater", "name": "Noor Brightwater", "sex": "F", "living": True},
                       {"id": "tomas_brightwater", "name": "Tomás Brightwater", "sex": "M", "living": False, "died": {"date": "1998"},
                        "facts": [dict(cite, label="Death", text="Died about 1998, the family says.")]}]
        d["parents"] = [dict(cite, child="noor_brightwater", parent="tomas_brightwater")]
        self.save(d)
        self.assertEqual(self.tool("validate.py")[0], 0)
        code, out = self.tool("build.py")
        self.assertEqual(code, 0, out)
        self.assertIn("<title>The Brightwater Family Archive</title>", self.read("archive.html"))
        # Continue: a photograph arrives, is placed, and the item is closed.
        os.makedirs(os.path.join(self.dir, "inbox"))
        with open(os.path.join(self.dir, "inbox", "Dad.jpg"), "wb") as f:
            f.write(jpg_with_secrets())
        self.assertIn("1 new, 1 waiting", self.tool("inbox.py")[1])
        iid = [x for x in os.listdir(os.path.join(self.dir, "inbox")) if x != "done"][0]
        os.makedirs(os.path.join(self.dir, "media"))
        shutil.copyfile(os.path.join(self.dir, "inbox", iid, "01-Dad.jpg"), os.path.join(self.dir, "media", "tomas.jpg"))
        d["media"] = [{"id": "tomas", "kind": "portrait", "title": "Tomás", "people": ["tomas_brightwater"], "credit": "Family", "file": "media/tomas.jpg"}]
        self.save(d)
        self.assertEqual(self.tool("inbox.py", "--done", iid)[0], 0)
        self.assertEqual(self.tool("build.py")[0], 0)
        m = data_in(self.read("archive.html"))["media"][0]
        self.assertNotIn(SECRET, base64.b64decode(m["data"].split(",")[1]))
        self.assertIn(SECRET, open_bytes(self.dir, "media", "tomas.jpg"))       # the original is untouched
        # Publish, as far as the folder that would be sent.
        self.assertEqual(self.tool("publish.py", "--prepare")[0], 0)
        f = data_in(self.read("site", "public", "index.html"))["media"][0]["file"]
        self.assertNotIn(SECRET, open_bytes(self.dir, "site", "public", f))


class Publish(Folder):
    def test_slug(self):
        for title, want in (("The Marlowe Family Archive", "marlowe-family-archive"), ("The Łuczak-O’Néill Family Archive", None), ("山田", "family-archive"), ("x" * 90, "x" * 50)):
            s = publish.slug(title)
            self.assertRegex(s, r"^[a-z0-9]([a-z0-9-]{0,48}[a-z0-9])?$")
            if want:
                self.assertEqual(s, want)

    def prepare(self, **k):
        return self.run_tool(publish.prepare_site, self.dir, **k)[0]

    def test_site_folder(self):
        self.family("small")
        cfg = self.prepare()
        d = data_in(self.read("site", "public", "index.html"))
        f = [m["file"] for m in d["media"]]
        self.assertEqual(len(f), 1)
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "site", "public", f[0])))
        text = self.read("site", "wrangler.jsonc")
        w = json.loads(text[text.index("{"):])
        self.assertTrue(w["assets"]["run_worker_first"])        # otherwise photographs would be public
        self.assertFalse(w["preview_urls"])
        public = "".join(self.read("site", "public", n) for n in os.listdir(os.path.join(self.dir, "site", "public")) if n.endswith(".html"))
        self.assertNotIn(cfg["inbox_key"], public)
        self.assertNotIn(cfg["setup_code"], public)
        if os.name != "nt":
            for n in ("site.json", "wrangler.jsonc"):
                self.assertEqual(os.stat(os.path.join(self.dir, "site", n)).st_mode & 0o077, 0)
        # Publishing again keeps the address and keys; a removed photograph is gone; --new-password renews only the code.
        self.assertEqual(self.prepare(), cfg)
        a = families.small()
        a["media"], a["stories"] = [], []
        a["meta"]["title"] = "The Renamed Family Archive"
        self.save(a)
        again = self.prepare(new_password=True)
        self.assertEqual(os.listdir(os.path.join(self.dir, "site", "public", "media")), [])
        self.assertEqual((again["name"], again["inbox_key"]), (cfg["name"], cfg["inbox_key"]))
        self.assertNotEqual(again["setup_code"], cfg["setup_code"])

    def test_errors_become_one_next_step(self):
        for text, want in (("In a non-interactive environment, it's necessary to set a CLOUDFLARE_API_TOKEN environment variable", "NEEDS SIGN-IN"),
                           ("You are not authenticated. Please run `wrangler login`", "NEEDS SIGN-IN"),
                           ("More than one account available but unable to select one in non-interactive mode. set CLOUDFLARE_ACCOUNT_ID", "NEEDS AN ACCOUNT CHOICE"),
                           ("You need to verify your account's email address [code: 10034]", "NEEDS EMAIL CONFIRMED"),
                           ("You need to register a workers.dev subdomain before publishing", "NEEDS ONE CLICK"),
                           ("getaddrinfo ENOTFOUND api.cloudflare.com", "NO CONNECTION"),
                           ("Wrangler requires at least Node.js v22", "NEEDS A NEWER NODE.JS"), ("odd", "Publishing did not finish")):
            with self.subTest(text):
                self.assertTrue(publish.explain(text, "my-family").startswith(want))

    def deploy(self, out, code=0, pages=()):
        pages = dict(pages)
        done = subprocess.CompletedProcess([], code, stdout=out.encode("utf-8"))
        with mock.patch.object(publish.shutil, "which", return_value="npx"), mock.patch.object(publish.subprocess, "run", return_value=done), \
                mock.patch.object(publish.time, "sleep"), mock.patch.object(publish, "visit", side_effect=lambda u: pages.get(u.split(".dev")[1], (0, ""))):
            return self.run_tool(publish.main, [self.dir])

    def test_publish_messages(self):
        self.family("small")
        url = "Uploaded ✨\nhttps://ashdown.example.workers.dev\n"
        gate, setup = "Private family archive", 'Private family archive action="/__setup"'
        code, out = self.deploy(url, pages={"/": (503, gate), "/__setup": (200, setup)})
        self.assertEqual(code, 0)
        self.assertIn("SETUP LINK", out)
        self.assertIn("/__setup#" + json.loads(self.read("site", "site.json"))["setup_code"], out)
        code, out = self.deploy(url, pages={"/": (401, gate), "/__setup": (303, "")})
        self.assertNotIn("SETUP LINK", out)
        self.assertIn("already set", out)
        code, out = self.deploy(url, pages={"/": (200, '<script id="archive-data"')})
        self.assertEqual(code, 1)
        self.assertIn("STOP, NOT LOCKED", out)
        code, out = self.deploy(url)
        self.assertIn("did not answer yet", out)

    def test_cloudflares_own_advice_is_not_passed_on(self):
        self.family("small")
        code, out = self.deploy("set a CLOUDFLARE_API_TOKEN\nrerun this command with `--temporary`", 1)
        self.assertEqual(code, 1)
        self.assertIn("NEEDS SIGN-IN", out)
        self.assertNotIn("--temporary", out)

    def test_keys_are_never_printed(self):
        self.family("small")
        cfg = self.prepare()
        _, out = self.deploy("oops %s %s" % (cfg["inbox_key"], cfg["setup_code"]), 1)
        self.assertNotIn(cfg["inbox_key"], out)
        self.assertNotIn(cfg["setup_code"], out)

    def test_no_node(self):
        self.family("tiny")
        with mock.patch.object(publish.shutil, "which", return_value=None):
            code, out = self.run_tool(publish.main, [self.dir])
        self.assertEqual(code, 2)
        self.assertIn("NEEDS NODE.JS", out)


class Inbox(Folder):
    def contribution(self, **more):
        it = {"id": "abc123", "received": "2026-02-01T10:00:00Z", "from": "Aunt Pat", "about": "otto", "note": "Line one\n# not a heading",
              "files": [{"name": "../../evil.jpg", "data": base64.b64encode(b"hello").decode()}]}
        it.update(more)
        return {"kit": "family-archive-contribution", "v": 1, "items": [it]}

    def drop(self, name, content):
        os.makedirs(os.path.join(self.dir, "inbox"), exist_ok=True)
        with open(os.path.join(self.dir, "inbox", name), "wb") as f:
            f.write(content if isinstance(content, bytes) else json.dumps(content).encode())

    def go(self, *a):
        return self.run_tool(inbox.main, [self.dir] + list(a))

    def test_file_is_sorted_once(self):
        self.drop("contribution-1.json", self.contribution())
        _, out = self.go()
        self.assertIn("1 new, 1 waiting", out)
        self.assertIn("> # not a heading", out)
        self.assertEqual(sorted(os.listdir(os.path.join(self.dir, "inbox", "abc123"))), ["01-evil.jpg", "note.md"])
        self.assertIn("0 new, 1 waiting", self.go()[1])
        self.assertEqual(self.go("--done", "abc123")[0], 0)
        self.assertIn("0 new, 0 waiting", self.go()[1])
        self.drop("contribution-1.json", self.contribution())           # sent twice
        self.assertIn("0 new, 0 waiting", self.go()[1])

    def test_loose_photo_and_damaged_files(self):
        self.drop("grandma.jpg", b"\xff\xd8\xffx")
        self.drop("broken.json", b"{oops")
        self.drop("other.json", {"hello": 1})
        self.drop("part.json", self.contribution(id="part1", files=[{"name": "a.jpg", "data": "%%%"}]))
        _, out = self.go()
        self.assertIn("2 new, 2 waiting", out)
        self.assertIn("broken.json is damaged", out)
        self.assertIn("other.json is not a contribution", out)
        self.assertIn("INCOMPLETE: 1 file(s)", out)

    def test_ids_cannot_leave_the_folder(self):
        self.drop("c.json", self.contribution(id="../../../x"))
        self.go()
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "inbox", "x")))
        for bad in ("..", "done", "/", "nope"):
            self.assertEqual(self.go("--done", bad)[0], 1)
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "inbox", "done")))


class Repository(unittest.TestCase):
    """Generated files must match their sources, and private work must stay out of git."""

    def text(self, *p):
        with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
            return f.read()

    def test_generated_page_is_current(self):
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "x.html")
            subprocess.run([sys.executable, os.path.join(ROOT, "tools", "assemble.py"), out], check=True, stdout=subprocess.DEVNULL)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(f.read(), self.text("docs", "index.html"), "run: python3 tools/assemble.py")

    def test_paste_in_prompt_is_current(self):
        import make_prompt
        want = make_prompt.make()
        for p in (("START-PROMPT.txt",), ("docs", "start.txt")):
            self.assertEqual(self.text(*p), want, "run: python3 tools/make_prompt.py")

    def test_every_link_between_the_guides_works(self):
        import re
        files = ["README.md", "hosting/README.md", "tests/README.md"] + ["guide/" + f for f in os.listdir(os.path.join(ROOT, "guide"))]
        for f in files:
            for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)#]+)", self.text(*f.split("/"))):
                self.assertTrue(os.path.exists(os.path.join(ROOT, os.path.dirname(f), link)), "%s links to %s" % (f, link))

    def test_examples_in_the_guides_are_real_json(self):
        import re
        for f in ("README.md", "guide/SCHEMA.md"):
            blocks = re.findall(r"```json\n(.*?)\n```", self.text(*f.split("/")), re.S)
            self.assertTrue(blocks)
            for b in blocks:
                json.loads(b)

    @unittest.skipUnless(shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")), "needs git")
    def test_family_files_can_never_be_committed(self):
        for p in ("my-family/archive.json", "my-family/site/site.json", "archive.json", "archive.html", "PROGRESS.md", "contribution-2026.json", "my-family/inbox/a/note.md"):
            r = subprocess.run(["git", "check-ignore", "-q", p], cwd=ROOT)
            self.assertEqual(r.returncode, 0, p + " is not ignored")
        for p in ("starter/archive.json", "docs/media/ship-1914.jpg", "starter/PROGRESS.md"):
            self.assertEqual(subprocess.run(["git", "check-ignore", "-q", "--no-index", p], cwd=ROOT).returncode, 1, p + " is ignored")


if __name__ == "__main__":
    unittest.main()
