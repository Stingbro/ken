# Templates

What Ken lays down. `wiki/` is the knowledge base: one repo holding the library, the decisions log, the RAID register (`Current/RAID.md`, the risks and issues), the tickets, `log.md` and `.ken/knowledge.json`. `code/CLAUDE.md` is the short pointer for a code repo the knowledge base covers: the Level 2 part of the code brief in Ways of Working (`templates/code/CLAUDE.md`). A person adds it, and Ken never overwrites one; Ken will propose it when a code repo is added (ruled, not yet built).

The method these follow is the Knowledge page of Ways of Working (`docs/manual/docs-system.html`); this folder is the one copy of the templates, and the method links here.

`wiki/` is the Ways of Working starter kit as merged there on 2026-11-30 (`b78fd1e`), file for file, with `_tools/wiki.py` as Ways of Working PR 132 leaves it (2026-12-01). Each folder opens with a landing page named `000 <folder name>.md`. `SESSION-ZERO.md` is the first hour with an agent on a blank library. `_tools/wiki.py` reads the library from a shell with no index, so the same library works where Ken is not installed. `Rules/Shape and Naming.md` holds the naming rule. `Reference/Kinds/` holds one page per kind of work, linking what a ticket of that kind reads before its kickoff.

## What Ken Fills

At set-up Ken fills `{{workspace_name}}`, `{{wiki_repo}}`, `{{KEY}}`, the repo table on Start Here, the repos in `.ken/knowledge.json`, and every `updated:` date. The blanks in `Templates/` keep their placeholders: a page is copied from one when something writes it, so no page ships that only holds placeholders.

## Frontmatter

Seven keys: `title`, `aliases`, `status` (`draft` · `current` · `superseded`), `updated`, `sources` (each `repo@sha:path` or `[[Note Name]]`), `checked` (the date and commit the page was last re-read against its sources at, `checked: 2026-10-13 f00218c`, written by the check that read it) and, on a retired page, `superseded_by` (the page that replaces it, a path or a `[[link]]`), plus an optional `reviewed_by`. A Research page is `current` too: its section makes it a record. A retired page is `status: superseded` with `superseded_by:` naming its successor, and a hit on it says so (`doc · superseded · 2026-07-21 · superseded by Design/New.md`); an older page's `replaced_by` reads the same. Tickets keep their own keys (`id`, `status`, `type`, `assignee`).
