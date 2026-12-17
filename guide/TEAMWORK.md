# Several assistants, one archive (optional)

One assistant is enough. If you want two or three working at once (for example one that can run code and others that research in a browser), use this pattern so they do not overwrite each other.

## One editor

Exactly one assistant is the **editor**. Only the editor changes `archive.json`, runs the build, and handles anything to do with sharing. Tell each assistant its role at the start: "You are the editor" or "You are a researcher. The editor is the only one who changes the archive."

## A handoff folder

Create `my-family/handoff/` with:

- `BOARD.md`: written by the editor. What is done, the current queue, and who is working on which branch of the family. Every assistant reads it first.
- `from-<name>.md`: one file per researcher. Each researcher only ever **appends** to its own file.

## Research packets

A researcher writes its findings as dated packets:

```
## Packet 4 · 2026-01-12 · Marlowe line

| Finding | Where exactly | How seen |
|---|---|---|
| Harold E. Marlowe born 9 Apr 1921, parents Thomas Marlowe and Ada Finch | County birth register vol. 7 p. 112 entry 344 · https://… | image |
| Obituary names wife Ruth, son Robert, sister Pearl Dunn | Gazette, 4 Nov 1998, p. 12 · https://… | index |

Not found: Thomas Marlowe's death record (searched state index 1955–1965 under Marlowe, Marlow, Marlo).
Suggested next: 1900 census for Thomas, aged about 11, in Fairhaven.
```

Every line says how the record was seen: `image`, `index`, `book`, `compiled` or `family`. Dead ends are listed with the searches tried.

## Merging

The editor reads the packets, checks anything surprising against the original, applies `RULES.md`, updates `archive.json`, and notes in `BOARD.md` which packets have been merged. A researcher's grade is a suggestion. The editor decides.

## Rules that still apply to everyone

All of `RULES.md`. In particular: no contact with anyone, no spending, no passwords, nothing about living people, and nothing published except by the keeper's own assistant when the person types Publish.
