---
id: {{KEY}}-001
title: "{{What needs doing}}"
status: todo          # todo | in-progress | blocked | in-review | done | cancelled
type: {{type}}        # bug | feature | design | spike | refactor | process | milestone
assignee: {{person}}  # or empty: unclaimed
system: "[[{{System}}]]"   # the system page this work belongs to · Scout starts there
priority: {{priority}}    # p0 | p1 | p2 | p3 · its rank in the backlog
tags: []              # the kinds of work it is · the board filters on them
updated: {{date}}
---

## What and Why

Write one paragraph that somebody with no memory of the conversation can act
on. On a team with agents, that's who picks it up.

## Evidence

Put the log line, the reproduction, the measurement and the note it came from
here.

## What Not to Do

List the wrong turns already taken and why they failed. It's usually the most
valuable paragraph in the ticket, because wrong turns are what gets repeated.

## How You Would Know It Worked

Name the success condition you'll be able to see, before anyone starts.

## thread

<!-- You only append here. Nothing gets edited or removed, and a correction goes
     in as a later entry. Anyone adds a dated note:

       2026-01-01 15:40  {{handle}}  the second failure was already failing — its own ticket, {{KEY}}-002
       2026-01-01 16:21  {{handle}}  lane  session={{name}} | worktree={{path or none}} | branch={{KEY}}-001 | PRs={{repo#n state or none}} | done={{one line}} | next={{the exact next step}} | waiting-on={{a question, a person or nothing}}

     While the ticket is in-progress, blocked or in-review, its newest lane line
     says where the work is: the session that holds it, the worktree, the
     branch, the open pull requests, what's done, the exact next step and what
     it waits on. Add a new one at every step change, such as the kickoff, the
     approach agreed, a pull request, a review verdict, a merge, a hold and a
     handoff. The newest one is the truth. If the work holds a shared lock, the
     line names it. Someone with no chat, no memory and a different account
     should know what to run next from it alone. At close it reads next=none and
     the worktree is removed. A handoff file or a chat log can help, but it never
     replaces the lane line. A handoff file is committed in the repo beside the
     ticket, never left in a scratch folder. -->
