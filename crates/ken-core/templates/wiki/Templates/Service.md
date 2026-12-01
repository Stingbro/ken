---
title: "Service"
aliases: ["Service", "back end", "which layer does this go in", "who commits the transaction", "how do I add an endpoint"]
status: current
audience: dev
updated: {{date}}
sources:
  - "{{repo@sha:path of the layer contracts}}"
  - "{{repo@sha:path of the lint config}}"
  - "{{repo@sha:path of the session module}}"
  - "{{repo@sha:path of the migrations}}"
---

# Service

Adding to the back end? Check here which layer a change goes in, who commits it and which gates it has to pass. Here are the service's layers, its models, its data rules, its contracts with the front end and its tool gates. Not here: the components on the front end → [[Component Library]]; the team's other rules → [[000 Rules|Rules]].

[[#Layers]] · [[#Rules]] · [[#Data]] · [[#Contracts]] · [[#Tool Gates]] · [[#Where Things Live]]

## Layers

A request runs from the router down to the repository and back. A background run isn't part of a request, so it opens a session of its own.

| layer | does | never does | enforced by |
|---|---|---|---|
| router | {{reads the request · works out the user and the scope · calls a single service method · turns the result into HTTP}} | {{runs a query · reaches a repository or an entity · decides a business rule}} | {{the import contract that holds it}} |
| service | {{holds one feature's rules · where the transaction starts and ends}} | {{writes a query · commits by itself · knows about HTTP}} | {{the lint rule that bans query building outside the data layer}} |
| repository | {{named queries for one aggregate · a small typed base}} | {{holds a business rule · shapes a response · commits}} | {{the import contract that holds it}} |
| domain core | {{pure types and functions on typed inputs passed in}} | {{fetches a record · opens a session · makes a network call}} | {{review · tests with no database or server}} |
| infrastructure | {{settings · opening and closing sessions · file storage · handing jobs to a worker}} | {{decides what a result means}} | {{the import contract that holds it}} |

{{Each feature has its own router, service and schemas, under the same name in every layer. Name the feature to copy when you add a new one.}}

## Rules

The method's rules are on The Service page in the manual, each with its reason. Mark each one kept or dropped. A dropped rule says why, so a reviewer doesn't flag what the team decided against.

| rule | kept | how it's done here | why it was dropped or added |
|---|---|---|---|
| three kinds of model | {{yes}} | {{entities · service inputs and outputs · API schemas}} | |
| the request owns the commit | {{yes}} | {{the dependency that commits, and the listed exemptions}} | |
| one service, one session | {{yes}} | | |
| schema by migrations only | {{yes}} | {{the migration tool}} | |
| constraints in the database | {{yes}} | | |
| seed data by command | {{yes}} | {{the seed and reset commands}} | |
| deletes classified | {{yes}} | {{the guard test}} | |
| edits as versions, stale saves refused | {{yes}} | {{the services that own a document's body}} | |
| retries with an idempotency scope | {{yes}} | {{the operations that may be retried}} | |
| two caps on every run | {{yes}} | {{the settings that hold them}} | |
| partial state, backstop, orphan sweep | {{yes}} | | |
| config snapshot per run | {{yes}} | | |
| settings read at call time, env example matched | {{yes}} | {{the settings object · the test}} | |
| one mock switch for model calls | {{yes}} | | |
| a hermetic suite | {{yes}} | | |
| {{a rule this service adds}} | added | {{the rule}} | {{why it was added}} |

## Data

| stage | how it's done here |
|---|---|
| schema | {{the migration command · the check that the entities match}} |
| constraints | {{the naming convention}} |
| seed data | {{the seed command · the reset command}} |
| deletes | {{how foreign keys are classified · the guard test}} |
| edits | {{which documents are versioned · how a stale save is refused}} |
| retries | {{the idempotency key and its scope}} |

## Contracts

| contract | how it's held here |
|---|---|
| routes and schemas | {{the golden files · the script that writes them again}} |
| the client | {{the generator and its pinned version · where the generated code lives}} |
| live events | {{where the event classes live · the client's union}} |
| scope | {{the one mechanism, such as a header}} |
| errors | {{the error codes and where they're mapped}} |

## Tool Gates

Each gate is named in `.ken/gates.json`, and G2 runs it by that name. A check never modifies files, and fixing is a separate command. Old debt sits in a frozen baseline (the list of modules a rule still excuses) that may shrink and never grows.

| gate | name in the manifest | command | suite | baseline |
|---|---|---|---|---|
| format | `format` | `{{command}}` | fast | {{none, or the path}} |
| lint and security | `lint` | `{{command}}` | fast | {{none, or the path}} |
| layers | `layers` | `{{command}}` | fast | {{none, or the path}} |
| types | `typecheck` | `{{command}}` | fast | {{none, or the path}} |
| dependencies | `dependencies` | `{{command}}` | fast | |
| migrations | `migrations` | `{{command}}` | full | |
| API shape | `api-shape` | `{{command}}` | fast | |

## Where Things Live

| path | what is there |
|---|---|
| `{{path}}` | {{the routers}} |
| `{{path}}` | {{the services}} |
| `{{path}}` | {{the entities}} |
| `{{path}}` | {{the repositories}} |
| `{{path}}` | {{the migrations}} |
| `{{path}}` | {{the domain core · the vocabulary}} |
| `{{path}}` | {{settings · sessions · errors · logging}} |
| `{{path}}` | {{the tests · the golden snapshots}} |
