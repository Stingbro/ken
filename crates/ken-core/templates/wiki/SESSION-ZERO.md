---
title: "Session Zero"
aliases: ["Session Zero", "first session", "project kickoff", "how do I set this library up", "what do I fill in first"]
status: current
audience: business
updated: {{date}}
---

# Session Zero

You've unzipped an empty library and every page is a blank. An hour with an agent changes that: it asks you eight things, in order, and writes each answer onto the page that owns it. At the end the library says what you're building, who it's for, what's been decided and what the first pieces of work are. Not here: how a single ticket starts → `Templates/Ticket.md`; what each section is for → [[START-HERE]].

[[#Before You Start]] · [[#The Order]] · [[#How the Agent Runs It]] · [[#Done]]

## Before You Start

Name the library and pick a short ticket key. The first command writes both into every page, and the next two show you what you have.

```
python _tools/wiki.py init --name "Claims Portal" --key CP
python _tools/wiki.py map
python _tools/wiki.py check
```

Then open the folder with your agent and say: *Run session zero in SESSION-ZERO.md with me, one step at a time.*

## The Order

Each step ends when its page reads true to you. A step you can't answer yet stays open, and the agent lists it at the end.

| step | the agent asks | the answer lands in |
|---|---|---|
| 1 · the product | What is it, and what does it do for the people who use it? Who are they? What is the team trying to achieve, and how will it know? What are you not building? | `Current/Project.md` |
| 2 · where things live | Which repos, folders and tools does the work touch, and what is each one for? | the Repos table on `START-HERE.md` · a code repo also gets the brief from the kit's `code/` folder |
| 3 · the words | Which words does the team use that the code, the client or the platform spells differently? | `Reference/Vocabulary.md` |
| 4 · what's decided | What has already been ruled, and by whom? | `Decisions/DECISIONS.md`, one entry per ruling, each one confirmed by you before it's written |
| 5 · what could go wrong | What might hurt the project, and what's already hurting it? Who owns each? | `Current/RAID.md` |
| 6 · the main subjects | What are the three to seven things this project is made of? What does each one have to do? | one system page each in `Design/Systems/`, from `Templates/System.md`, numbered in reading order and listed on `Design/Systems/000 Systems.md` |
| 7 · the first work | What are the first five pieces of work, and which system does each belong to? | `tickets/`, one file each from `Templates/Ticket.md` · `python _tools/wiki.py next-id` gives the number |
| 8 · the traps | What costs a newcomer the most time here? | the Traps table on `START-HERE.md`, and the last line of `CLAUDE.md` |

Step 6 sets the shape the library grows in. A system page says what the system is for, what it has to do and how things are done in it. Every ticket names one, and that's where research on the ticket starts. When a system grows parts, it becomes a folder: its page becomes the landing page, `000 <system>.md`, and links down to a page for each part. [[Shape and Naming]] has the names.

## How the Agent Runs It

- **One step at a time.** Ask, write the page, then read back what was written and wait for a yes before the next step.
- **Write only what was said.** When the agent concludes something nobody said, it marks the line inferred. A guess left unmarked gets quoted later as a fact.
- **A ruling waits for a yes.** Nothing goes into the decisions log or onto a `Rules/` page until the person confirms that entry.
- **Bring what exists.** A brief, a README, a deck or meeting notes go into `Research/Ingestion/Raw/` first, and the agent drafts steps 1 to 5 from them for the person to correct.
- **An unknown stays open.** The agent doesn't fill a gap to finish a page. It keeps the question and lists it at the end.
- **Pages come from their blanks.** A new page is copied from `Templates/` and joins its folder's landing page in the same change.

## Done

```
python _tools/wiki.py check      no placeholders left outside Templates/, every folder has a landing page
python _tools/wiki.py map        the systems from step 6 show under Design/Systems/
python _tools/wiki.py tickets    the first tickets, open
```

The agent then adds one line to `log.md`, lists the questions still open, and commits the library as one change. From here a question starts at [[START-HERE]] and work starts at a ticket.
