#!/usr/bin/env python3
"""Maintainers only: rebuild docs/index.html (the site template and online viewer)
from site-src/. People using the kit never need to run this."""
import base64, os
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "site-src")
def b64(name):
    return base64.b64encode(open(os.path.join(SRC, name), "rb").read()).decode()
html = open(os.path.join(SRC, "viewer.html"), encoding="utf-8").read()
html = html.replace("%%FONT_NORMAL%%", b64("fraunces-normal.woff2"))
html = html.replace("%%FONT_ITALIC%%", b64("fraunces-italic.woff2"))
html = html.replace("%%BASEMAP%%", open(os.path.join(SRC, "basemap.json"), encoding="utf-8").read().strip())
assert "%%" not in html.split("<script>")[0]
out = os.path.join(HERE, "..", "docs", "index.html")
open(out, "w", encoding="utf-8").write(html)
print("wrote docs/index.html, %d KB" % (len(html.encode()) // 1024))
