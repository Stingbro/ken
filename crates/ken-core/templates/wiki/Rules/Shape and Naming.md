---
title: "Shape and Naming"
aliases: ["Shape and Naming", "how do I name a file", "where does a new page go", "when do I split a page", "landing page", "file order", "order numbers"]
status: current
audience: business
updated: {{date}}
---

# Shape and Naming

Every folder opens with a landing page that links down to its detail pages, its files sort in reading order, and a page or folder splits before it gets too big to read.

[[#The Shape]] · [[#Names]] · [[#Links]] · [[#When to Split]] · [[#Ruled]]

## The Shape

A folder is one subject. Its landing page says what the subject is, what it's for and how it's designed at a high level, then links down to a page for each part. A reader who opens the folder cold starts there, and so does an agent. When a part grows parts of its own, it becomes a folder with its own landing page.

A system starts as one page in `Design/Systems/`, from `Templates/System.md`. When it grows parts it becomes a folder, and that page becomes the folder's landing page. A ticket names it either way: `system: "[[000 Claims|Claims]]"`.

```
Design/
  000 Design.md
  Systems/
    000 Systems.md
    010 Claims/
      000 Claims.md          the system page: what claims is for, what it has to do, then links down
      010 Intake/
        000 Intake.md        what intake is for, how it should work, then links down
        010 Web Form.md
        020 Phone Script.md
      020 Adjudication.md
    020 Payments/
      000 Payments.md
      010 Refund Window.md
      020 Approvals.md
```

| tier | what it is | where |
|---|---|---|
| landing | the summary of a subject and the links down | `000 <folder name>.md`, one per folder |
| main | the pages that are true now | beside the landing page |
| archive | what's been replaced, kept for the record | `Archive/` inside the section, with `status: superseded` and `superseded_by:` |

A search ranks them in that order. Research and closed tickets rank below all three, because they say what was true on their date.

## Names

| what | name |
|---|---|
| a landing page | `000 <folder name>.md` · it sorts first, and no two landing pages share a name |
| a folder you add, or a page with a reading order | three digits and a space in front, stepping by ten at every level: `010 Web Form.md`, `020 Phone Script.md` · a new one fits between two old ones without renaming either |
| a page with no reading order | what a person would call it, in plain words: `Glossary of Claim Types.md` |
| dated evidence (a finding, meeting notes, an ingested source) | the date first: `2026-12-01 Vendor Call.md` |
| a ticket | its id: `{{KEY}}-001.md` |
| a version | none in the name · git keeps the history, and a replaced page moves to `Archive/` |

The folders the method names keep their plain names: the sections (`Rules/`, `Decisions/`, `Design/`, `Current/`, `Reference/`, `Research/`, `tickets/`, `Templates/`), and `Design/Systems/`, `Reference/Platform/`, `Research/Findings/`, `Research/Ingestion/` and `Archive/`. Numbers go on what you add below them. Two pages never share a name, because a link to that name can't be resolved.

## Links

A link names the file and shows the plain name: `[[010 Web Form|Web Form]]`. Obsidian finds a page by its file name, so `[[Web Form]]` alone won't open `010 Web Form.md` there. `wiki.py` resolves both forms.

Renaming or renumbering a page rewrites the links to it in the same change. Rename inside Obsidian and it does that for you.

## When to Split

| when | do |
|---|---|
| a page passes 400 lines, or covers a second subject | split it, and link the parts from where it was |
| a folder passes 40 pages, or holds a second kind of thing | give it subfolders named after the subjects, each with a landing page |
| dated evidence piles up | group it by month: `Research/Findings/2026-12/` |
| a subject sits more than four folders deep | split it sideways |

`python _tools/wiki.py check` lists every page and folder past those lines, so nobody has to remember them. The `tickets/` folder stays flat: `wiki.py tickets` and `wiki.py board` are how it's read.

## Ruled

- 2026-11-30 · the library is read in Obsidian, so links stay wikilinks and name the file.
- 2026-11-30 · order numbers go on folders and on pages with a reading order · the sections keep their names.
- 2026-11-30 · a landing page is `000 <folder name>.md`.
- 2026-11-30 · a new page is listed on its own folder's landing page, or on the nearest one above it when its folder has none.
- 2026-11-30 · dates first on dated evidence only · no versions in names · split at 400 lines and 40 pages · four folders deep at most · tickets stay flat.
- 2026-11-30 · the pattern applies to new pages and to one pilot folder first · nothing else is renamed until the pilot is measured.
