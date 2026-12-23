# The archive file

Everything lives in one file, `archive.json`. The website is generated from it. `docs/example.json` is a complete, valid example.

Run `python3 tools/validate.py my-family/archive.json` after every change. It checks everything on this page.

## Top level

```json
{
  "meta": {},
  "people": [],
  "parents": [],
  "unions": [],
  "sources": [],
  "places": [],
  "media": [],
  "stories": [],
  "questions": [],
  "changelog": []
}
```

## Conventions

- **Ids** are lowercase letters, digits, `_` and `-`. For people use `firstname_surname` and add a year if two people share a name (`thomas_marlowe_1889`). Ids never change.
- **Dates** are `YYYY`, `YYYY-MM` or `YYYY-MM-DD`. Use only the precision the evidence gives. If all you have is "about 1858", write `"1858"` and say "about" in the fact text.
- **Places** go from small to large: `"Fairhaven, Ohio"`, `"County Clare, Ireland"`. Use the place name as it was at the time, and one spelling throughout.
- **Grades** are `A`, `B`, `C`, `D`, `E` (see `RULES.md`).
- Leave out any field you have no value for. Do not write empty strings or "unknown".

## `meta`

| Field | Required | Meaning |
|---|---|---|
| `schema` | yes | Always `1`. |
| `title` | yes | Shown at the top of the site. Use the form "The Surname Family Archive": the surname (one word or several) is shown in gold. |
| `root` | yes | The id of the home person. Every relationship is described from their point of view. |
| `headline` | no, but do set it | The large line on the front page. Six words or fewer. Put one word or phrase between asterisks to set it in gold italics: `"Before us, there were *them*."` If absent, a default line is used. |
| `subtitle` | no | A short line above the headline. |
| `intro` | no | One or two sentences for the home page. |
| `note` | no | A notice shown on the home page. |
| `updated` | yes | The date of the last change. |
| `events` | no | World or local events for the timeline: `[{"date": "1918-11-11", "text": "The First World War ends."}]` |

## `people`

```json
{
  "id": "harold_marlowe",
  "name": "Harold Edwin Marlowe",
  "sex": "M",
  "living": false,
  "alt": ["H. E. Marlowe"],
  "born": {"date": "1921-04-09", "place": "Fairhaven, Ohio"},
  "died": {"date": "1998-11-02", "place": "Fairhaven, Ohio"},
  "bio": "Two or three plain sentences about the life.",
  "facts": [
    {"label": "Birth", "text": "9 April 1921 in Fairhaven. The register names both parents.", "grade": "A", "sources": ["harold-birth-1921"]}
  ]
}
```

| Field | Required | Meaning |
|---|---|---|
| `id`, `name` | yes | For a married woman, give the name she is best known by and put other forms in `alt`. |
| `sex` | yes | `M`, `F` or `U`. Used only to choose words such as "grandmother". |
| `living` | yes | `true` or `false`. A living person has **no other fields**: the validator refuses them. Living people may not appear in `media`, `stories` or `questions` either. |
| `alt` | no | Other spellings and names found in records. |
| `born`, `died` | no | The best-supported date and place. The evidence goes in `facts`. |
| `bio` | no | A short life summary in plain words. State only what the facts support. |
| `facts` | no | The evidence, one item per claim. |

Each fact has a `label` (for example Birth, Marriage, Death, Occupation, Household in 1900, Immigration, Military service, Burial, Parents named), a `text` that says what the record says and any doubt, a `grade`, and one or more `sources`.

Rule of thumb: if `born` or `died` has a value, there should be a fact that supports it.

## `parents`

One entry per child-parent link.

```json
{"child": "harold_marlowe", "parent": "thomas_marlowe", "grade": "A", "sources": ["harold-birth-1921"], "note": "The birth register names both parents."}
```

The `note` says in one sentence why you believe the link. Normally a person has at most two parents. For adoption, foster or step-parents, say so in the `note` ("Adoptive father"). The chart draws two parents; the person's page lists them all.

## `unions`

One entry per marriage or partnership.

```json
{"a": "harold_marlowe", "b": "ruth_ellison", "date": "1946-05-18", "place": "Fairhaven, Ohio", "grade": "A", "sources": ["marriage-1946"], "note": "County marriage register."}
```

Leave out `date` and `place` if either person is living.

## `sources`

```json
{
  "id": "harold-birth-1921",
  "title": "Harold Edwin Marlowe · birth register entry",
  "kind": "Birth record",
  "seen": "image",
  "repository": "Fairhaven County Probate Court",
  "date": "1921-04-09",
  "citation": "Birth register vol. 7, p. 112, entry 344; image 58 of 410.",
  "url": "https://…",
  "notes": "Read from the image. Names father Thomas Marlowe and mother Ada Finch."
}
```

| Field | Required | Meaning |
|---|---|---|
| `id`, `title` | yes | Title pattern: who or what, a middle dot, the kind of record. |
| `seen` | yes | `image`, `index`, `book`, `compiled` or `family`. Be honest. |
| `kind` | no | Birth record, Marriage record, Death record, Census, Newspaper, Immigration record, Military record, Cemetery, Church register, Probate, Land record, Directory, Compiled tree, Family knowledge. |
| `repository` | no | Who holds the record or runs the site. |
| `date` | no | The date of the record. |
| `citation` | recommended | Enough for a stranger to find the same record: collection, volume, page, entry or certificate number, image number. |
| `url` | recommended | The address you actually opened. |
| `notes` | recommended | What it says, who supplied the information, and its limits. |

The starter file already holds the family source, `family-knowledge`, with `"seen": "family"`. Set its `repository` to the person's name and its `date` to today, and cite it for everything the family tells you.

## `places`

```json
{"name": "Fairhaven, Ohio", "lat": 40.75, "lon": -82.5}
```

One entry for each place named in a birth, death or marriage, so it appears on the Atlas map. `name` must match the place text exactly. `lat` and `lon` are decimal degrees; south and west are negative. Town-level accuracy is right: never the coordinates of a house. A place with no entry still appears in the list under the map, marked "not yet placed". The validator lists the places still missing.

## `media`

```json
{"id": "wedding-1946", "title": "Harold and Ruth on their wedding day", "date": "1946-05-18", "people": ["harold_marlowe", "ruth_ellison"], "caption": "Outside the church.", "credit": "Marlowe family album", "file": "media/wedding-1946.jpg", "kind": "photo", "describe": "A couple outside a church door; the bride holds white flowers"}
```

| Field | Required | Meaning |
|---|---|---|
| `id`, `title` | yes | The title is a fact, not a guess: "Harold at the tool works", or "Two people on a porch" if nobody knows who they are. |
| `file` or `url` | one of them | `file` is a photograph in `my-family/media/`. `url` links to the image at its source. |
| `kind` | recommended | `portrait` (one person's likeness; used on their page and in the tree), `photo`, `document`, or `place` (a street, a house, a ship). |
| `people` | no | Ids of the people shown. **Never anyone living.** |
| `describe` | recommended | What the picture shows, read aloud to people who cannot see it. |
| `date`, `caption` | no | |
| `credit` | with `file` | Whose photograph it is. |
| `source` | no | For a document: the id of its entry in `sources`. The picture then appears on that record's page. |

Copy photographs in at full size. The build makes large ones smaller, turns them the right way up, removes hidden details such as the GPS position a phone records, and leaves your originals alone. JPG, PNG, WebP and GIF always work; HEIC (iPhone) usually works on a Mac and otherwise needs saving as JPG first. Any picture it cannot use is named on a line starting `PHOTO LEFT OUT`.

If no picture is marked `portrait`, the first `photo` in the list that names the person is used.

## `stories`

```json
{"id": "nora-crossing", "title": "Nora's crossing", "text": "Paragraphs separated by a blank line.", "people": ["nora_byrne"], "sources": ["nora-passenger-1914"], "image": "nora-ship"}
```

Stories are short narratives built from the facts. Say which parts are record and which are family memory. `image` (optional) is the id of a `media` entry to show at the top.

## `questions`

```json
{"id": "q-vasquez-parents", "text": "Who were Miguel Vasquez's parents?", "people": ["miguel_vasquez"], "status": "open", "next": "Read his 1987 death certificate."}
```

`status` is `open` or `answered`. Unproven leads belong here.

## `changelog`

Newest first. One plain sentence per round, written for the family, not for a programmer.

```json
{"date": "2026-01-12", "text": "Confirmed Harold's parents from his birth register entry and the 1940 census."}
```

## Importing a GEDCOM file

If the person gives you a GEDCOM file, read it and create people, parent links and unions from it. Grade everything C, cite one source with `"seen": "compiled"` named for the file, mark people living by the 100-year rule, and drop any living person's details. Then research as usual: an imported tree is a set of leads.
