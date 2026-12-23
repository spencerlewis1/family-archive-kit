# Tests

For whoever maintains the kit. Nobody who uses it needs this folder. Every family in here is invented (`families.py`): one person, a small family, names in several alphabets, a tangled family (two mothers, adoption, cousins who married), a mostly living family, and a large one of about 300 people.

**The Python tools** (a few seconds, only Python 3):

```
python3 -m unittest discover -s tests
```

**The website, in a real browser and in Cloudflare's local emulator** (under a minute, needs Node.js 22; nothing is published):

```
cd tests
npm install
npx playwright install chromium
npm test
```

| File | What it proves |
|---|---|
| `test_tools.py` | The validator, the build, hidden photo data, publishing messages, the inbox, and that generated files are up to date. |
| `e2e/viewer.test.cjs` | Every page for every family on a laptop and a phone; the Viewer; keyboard use; living people hidden. |
| `e2e/access.test.cjs` | Automatic accessibility checks (axe) on every kind of page. |
| `e2e/share.test.cjs` | The one-file copy, the locked copy, and a contribution that travels as a file. |
| `e2e/publish.test.cjs` | Setup link, password, lockout, inbox, a dropped connection, a new password, and upgrading a site made with the first version. |

`fixtures/worker-first-version.js` is the website program from the kit's first version. It is kept so that sites already online are known to survive an update.

These tests do not prove everything: they never touch a real Cloudflare account, and automatic checks find only some accessibility problems.
