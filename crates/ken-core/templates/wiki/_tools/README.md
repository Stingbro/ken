# Wiki Tools

Someone asks what's open on the boss fights. Without a tool, the answer costs a text search across every ticket ever written, and then a read of whatever came back. `wiki.py` answers it from the ticket fields in one line.

It's one Python file with no installs. It needs no index, no Ken and no network, so it works the same on a laptop, in CI and in a repo you cloned five minutes ago. Copy the file into any Markdown wiki and it runs.

```
python _tools/wiki.py init --name "X" --key CP  name a new library: its name, ticket key and date
python _tools/wiki.py map                      the folders, each with its landing page
python _tools/wiki.py open Vocabulary          one page: summary, headings, links
python _tools/wiki.py open "RAID#R-004"        one section of a page
python _tools/wiki.py walk Project             the pages one or two links away
python _tools/wiki.py links Project --back     what links to a page
python _tools/wiki.py find refund window       pages holding the words, binding ones first
python _tools/wiki.py rows Feature-Status sso  the rows of a table that hold a word
python _tools/wiki.py ruling D-012             one ruling, or the rulings holding some words
python _tools/wiki.py tickets -p P0,P1         open tickets by their fields
python _tools/wiki.py tickets --count-by status -a
python _tools/wiki.py ticket KEY-042           one ticket, and where its work stands
python _tools/wiki.py reading KEY-042          what a kickoff reads for this ticket, in order
python _tools/wiki.py next-id                  the next free ticket number
python _tools/wiki.py board --out board.html   every ticket as one page to filter and sort
python _tools/wiki.py check                    the wiki's shape: what's grown too big or lost its landing page
```

Every command prints paths with line numbers, and `-h` after any of them lists its options.

## The Order It Works In

The wiki is a tree of links. A landing page says what a folder holds and links down to the detail, so the quickest way to a fact is to walk from the top. `map`, `open` and `walk` do that walk. `find` searches text and comes after the walk, and it ranks a rule above a design note and a design note above an old ticket, so an archived page can't pass for the current answer.

Tickets are different. They're rows with fields, so `tickets` filters them by status, priority, tag, system and date without opening a single file. It shows open tickets unless you ask for all of them with `-a`.

## Fitting It To A Wiki

The tool finds the wiki by walking up from where you run it to the folder that holds `START-HERE.md`. The folder names it expects are this template's, and a wiki laid out another way says so in a `wiki.json` beside `START-HERE.md`:

```json
{
  "tickets": "tickets",
  "ticket_id": "[A-Z]+-\d+",
  "closed": ["done", "cancelled"],
  "decisions": ["Decisions/DECISIONS.md"],
  "systems": "Design/Systems",
  "long_page": 400,
  "crowded_folder": 40
}
```

Leave out any line you don't need to change.

A page can carry a number at the front of its file name, such as `010 Web Form.md`, so a folder sorts in reading order. This tool finds the page from `[[Web Form]]` too, but Obsidian doesn't, so write the link as `[[010 Web Form|Web Form]]`.

## The Board

`board` writes one HTML file holding every ticket: a priority by status count, filters for status, priority, type, system and tag, and a date filter with 7, 30 and 90 day buttons. Tickets sit under the month they were created in, newest first. The created date comes from git when the ticket has no `created:` field. Open the file in a browser, and nothing leaves your machine.
