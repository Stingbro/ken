---
title: "{{System Name}}"
aliases: ["{{System Name}}", "{{the name people say for it}}", "how does {{system}} work", "where is the {{system}} code"]
type: system
status: current
audience: dev
updated: {{date}}
sources:
  - "{{repo@sha:path of the code this system lives in, one line per path}}"
---

# {{System Name}}

Working on {{system}}? Here's what it does, what it has to do, how things are done in it, where its code lives, which systems it touches and what's been ruled about it. A ticket names this page in its `system:` field. Scout starts here, and Spec writes a ticket's cases from its requirements. Not here: why a choice was made → the design note it links; whether a feature is built → [[Feature-Status|Feature Status]].

[[#Purpose]] · [[#Requirements]] · [[#Patterns]] · [[#Code]] · [[#Associated Systems]] · [[#Ruled]]

## Purpose

{{One paragraph: what the system does for the people who use it or for the team, in words a person who never reads code can check.}}

## Requirements

Each requirement says what the system has to do, and its scenarios show it. Spec writes a ticket's cases from these. A scenario the ticket adds or changes is written on the ticket. Record folds it in here when the ticket closes, so this list always says what the system does now.

### {{The requirement, as one sentence about what the system does}}

- **Given** {{the state before}} **When** {{what someone does}} **Then** {{the result they can check}}
- **Given** {{an edge or a refusal}} **When** {{what someone does}} **Then** {{what the system does instead}}

## Patterns

| pattern | where it shows | why |
|---|---|---|
| {{the way this system does a recurring thing, such as how it adds a new item or reads its data}} | {{repo:path of the best example to copy}} | {{the ruling or design note it rests on}} |

## Code

| what | lives in |
|---|---|
| {{the entry point, the data files, the config}} | {{repo:path}} |

{{List every path this table names in sources:, because drift measures that code.}}

## Associated Systems

| system | how they meet |
|---|---|
| [[{{Other System}}]] | {{what one reads or writes of the other}} |

## Ruled

- **{{The ruling in the words it was made in.}}** Ruled {{date}} in {{where it was made}}.
