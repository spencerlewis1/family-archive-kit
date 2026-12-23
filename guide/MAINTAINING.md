# For whoever maintains this kit

## After editing the README or any guide

Run `python3 tools/make_prompt.py`. It rebuilds `START-PROMPT.txt`, the paste-in copy for assistants that cannot open links, and its copy `docs/start.txt`. A test fails if you forget.

## If you copy or rename the repository

The kit's links point to `spencerlewis1/family-archive-kit`. To point them at your own copy, run this from the kit folder, with your own GitHub name and repository:

```
python3 - <<'PY'
import pathlib
old, new = "spencerlewis1/family-archive-kit", "YOUR-NAME/YOUR-REPO"
old_pages, new_pages = "spencerlewis1.github.io/family-archive-kit", "YOUR-NAME.github.io/YOUR-REPO"
for p in pathlib.Path(".").rglob("*"):
    if p.is_file() and p.suffix in (".md", ".txt", ".html") and ".git" not in p.parts:
        t = p.read_text(encoding="utf-8")
        u = t.replace(old_pages, new_pages).replace(old, new)
        if u != t:
            p.write_text(u, encoding="utf-8")
PY
python3 tools/make_prompt.py
```

## The online Viewer

The Viewer is `docs/index.html`, served by GitHub Pages from the `docs` folder of the `main` branch (repository Settings → Pages). It runs entirely in the visitor's browser and uploads nothing. Never put a real family's data in `docs/`.

## Changing the look of the site

The site template is assembled from `site-src/`: `viewer.html` (all markup, styles and script), the two Fraunces font files, and `basemap.json` (map outlines). Edit `site-src/viewer.html`, then run `python3 tools/assemble.py` to rebuild `docs/index.html`. People using the kit never run this.

The pictures in the example (`docs/media/`) are drawn by `site-src/example-art/draw.js`. They show nobody: the family is invented.

## Testing a change

See [tests/README.md](../tests/README.md). GitHub runs the same tests on every pull request.

## What must never be in this repository

Any real family's `archive.json`, photographs, or built archive. `.gitignore` excludes `my-family/` for that reason.
