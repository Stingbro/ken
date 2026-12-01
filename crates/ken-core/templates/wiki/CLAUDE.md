# {{wiki_repo}}

You're in the {{workspace_name}} knowledge base. Start at `START-HERE.md`. A library that's still blank starts with `SESSION-ZERO.md`.

This file loads into every session, so it holds the short form of every rule and how to work in this library. The full rules are in `Rules/`. When the two disagree, this file wins and the rule's page gets fixed the same day.

## What This Is

A library kept for the project, beside the code. **The code is the truth about how the product works today. The library holds what the code can't tell you,** such as why it's built this way, what was decided and reversed, what came out of a meeting and how the parts fit. For the detail, a page points to a file by its path, in backticks. A page that copies code goes stale with the next commit.

| folder | holds |
|---|---|
| `Rules/` | how the team works and the conventions it holds itself to, one rule per page · binding |
| `Decisions/DECISIONS.md` | every ruling, added and never edited · binding until superseded |
| `Design/` | what we chose to build, and why we turned down the alternative · `Systems/`, one page per system a ticket can name |
| `Current/` | what's true now: the project, the roadmap, feature status · rewritten in place, never appended to |
| `Current/RAID.md` | the risks and issues, `## R-001 · date · title` then `status:`, `owner:` and `sources:` · an entry gets the next number, then its status changes in place |
| `Reference/` | the vocabulary, how-tos, where things live · `Kinds/`, what each kind of work reads · `Platform/`, one page per dependency we build on |
| `Research/` | dated findings · `Ingestion/Raw/` is the inbox and `Ingestion/Ingested/` holds the notes · evidence from its date |
| `tickets/` | the work in flight and the work done |
| `Templates/` | the blanks a new page is copied from |
| `_tools/` | `wiki.py`, the commands for walking, filtering and checking this library |
| `log.md` | one dated line per ingest, drift run and lint pass |

## Shape and Names

- **A folder is one subject, and it opens with its landing page,** `000 <folder name>.md`, which says what the subject is and links down to each part.
- **A folder you add, or a page with a reading order, gets three digits in front,** stepping by ten: `010 Web Form.md`. The folders the method names keep their plain names.
- **A link names the file and shows the plain name:** `[[010 Web Form|Web Form]]`. A rename rewrites the links to the page in the same change.
- **Dated evidence starts with its date.** Nothing carries a version in its name, because git keeps the history and a replaced page moves to `Archive/`.
- **Split a page past 400 lines and a folder past 40 pages.** `python _tools/wiki.py check` lists both. `Rules/Shape and Naming.md` has the rest.

## Finding Things

Walk the links before you search. `_tools/wiki.py` does each step below from the shell and prints paths with line numbers. It needs no index, so it works whether or not Ken is running.

1. **Work on a ticket starts with `reading <id>`.** It lists what to read, in order: the pages every ticket reads, then the pages for this ticket's kind and system, its parent, and the pages its body links.
2. **A question starts at a landing page.** `map` shows the sections. `open <page>` prints a page's summary, headings and links, and `walk <page>` follows the links down. Read the one section you need with `open "<page>#<heading>"`. Don't read a long page from top to bottom.
3. **Filter tickets by their fields.** `tickets -p P0,P1 --since 30d` and `tickets --count-by status` say what's open without opening a ticket, and `ticket <id>` prints one.
4. **Look a ruling up** by id or by its words with `ruling`, and a status row with `rows <page> <words>`.
5. **Search after the walk.** `find <words>` ranks the binding pages first. Ken's search finds a page by meaning when Ken is running. A plain text search is the last step.

## Answering

- **In code, use Ken's code index** (definition, usages, outline, imports) before grep when Ken is running, and read the lines around a hit. To find out why code changed, read its git history.
- **A ruling is settled.** Don't reopen it in an answer. When the code doesn't match it, say so and cite both.
- **The code wins on what was built.** A page, ticket or plan says what was intended. When it disagrees with the code, say so and cite both.
- **An empty search proves nothing.** Check `Reference/Vocabulary.md` for the other word, then read the repos directly before you say something isn't there, and say where you looked.
- **A Research page or an ingested note is evidence from its date.** Cite it with its date.
- **File a good answer back** as a source when it'll be asked again. Ingest makes the pages.

## Ingesting

A source dropped in `Research/Ingestion/Raw/` becomes a dated note in `Ingested/`, and the source moves beside it. The pages it changes get updated one section at a time, citing the note, and a new page joins its folder's landing page (the nearest one above it when its own folder has none).

- What it contradicts, in a page, a ruling, a ticket or the code, gets named and becomes a finding. So does each question it leaves open.
- A ruling waits for one confirm into the decisions log, and a risk or issue for one confirm into `Current/RAID.md`. An action becomes a proposed ticket.
- An edit that rewrites more than a fifth of a page, lands on a `Rules/` page, touches a page someone changed during the run, or contradicts a ruling or the code waits for a person.
- Each ingest is one commit in this repo with one line in `log.md`, so git can take it back.

## Working a Ticket

- **Walk the reading list first.** It's every page the ticket's links reach: the pages every ticket reads (`Reference/Kinds/000 Kinds.md`), its system page, a page for each kind of work in its tags, its parents and the pages its body links. Search comes after.
- **The kickoff goes on the ticket under nine headings**, in the order `Templates/Ticket.md` gives. Its docs table has a row and a verdict for every page on the reading list.
- **Whoever merges moves the ticket in the same pass:** its status, and a lane line saying what merged and what it still waits on.

## Keeping It True

- A page lists what its claims rest on under `sources:`, each with the commit it was read at.
- When a page is no longer true, retire it and keep it: `status: superseded`, and `superseded_by:` naming the page that replaces it. Move anything true that exists nowhere else first.
- A move rewrites the links to the page in the same change.
- Tag what the team inferred. When a line or a field value is something the team concluded and nobody said, mark it inferred, as in `influence: high (inferred)`.
- A quoted number carries the date it was measured.
- Write only inside this repo. A change to this file waits for a person.
- {{a trap that costs time on this team, and the page that holds it}}
