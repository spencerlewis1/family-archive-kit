#!/usr/bin/env python3
"""Rebuild START-PROMPT.txt, the paste-in version of the kit for assistants that cannot open links.

Usage:  python3 tools/make_prompt.py
"""
import json, os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read().strip()


def make():
    readme = read("README.md")
    manual = readme[readme.index("# AI START HERE"):]
    example = json.dumps(json.loads(read("docs", "example.json")), ensure_ascii=False, separators=(",", ":"))
    parts = [
        "FAMILY ARCHIVE KIT: everything in one file.\n"
        "You are an AI assistant. The person pasted this text because you could not open the kit's link.\n"
        "Read all of it. When they type Start or Continue, follow it exactly.\n"
        "You cannot fetch the kit's other files, so the rules, the file format, the research playbook and the sharing guide are included below.\n"
        "You have no build tool: after each round give the person the full archive.json, and send them to the Viewer named in section 1 (Chat mode).",
        manual,
        read("guide", "RULES.md"),
        read("guide", "SCHEMA.md"),
        read("guide", "PLAYBOOK.md"),
        read("guide", "HOSTING.md"),
        "# A complete example of archive.json (a fictional family)\n\n```json\n" + example + "\n```",
    ]
    return ("\n\n" + "=" * 78 + "\n\n").join(parts) + "\n"


def main():
    out = make()
    # docs/start.txt is the same text, served by GitHub Pages for docs/start.html (the one-button "copy the kit" page).
    for p in ("START-PROMPT.txt", os.path.join("docs", "start.txt")):
        with open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
    print("Wrote START-PROMPT.txt and docs/start.txt (%d KB)" % (len(out.encode()) // 1024))


if __name__ == "__main__":
    main()
