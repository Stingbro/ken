---
title: "Work Kinds"
aliases: ["Work Kinds", "work kinds", "kind pages", "what does a ticket have to read", "the reading list"]
status: current
audience: dev
updated: {{date}}
code_repos: []          # the repo names that mean a ticket changes code · their tickets also read the second list below
---

# Work Kinds

You've picked up a ticket. Which pages do you have to read before its kickoff? The links answer that, so you don't have to guess. Not here: the how-tos themselves → [[000 Reference|Reference]]; the rules → [[000 Rules|Rules]].

[[#Every Ticket]] · [[#Tickets That Change Code]] · [[#Kinds]] · [[#Adding a Kind]]

## Every Ticket

- `CLAUDE.md` · the short form of every rule
- [[START-HERE]] · the front door

## Tickets That Change Code

Nothing yet. Link the repo map and the how-to every code change follows, once they exist.

## Kinds

| kind | page | the work it covers |
|---|---|---|

A ticket carries a kind as one of its `tags:`. Its reading list is the two lists above, its system page, each kind's Required list, its parents and the pages its own body links. Every page on that list gets a row and a verdict in the kickoff's docs table.

## Adding a Kind

Copy `Templates/Work-Kind.md` to `Reference/Kinds/` when tickets of one kind keep needing the same pages. A kind page links those pages and copies nothing from them, so there's one place to fix when a how-to moves. Add the kind to the table above in the same change.
