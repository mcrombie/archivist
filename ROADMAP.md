# Archivist — Roadmap

**Purpose:** Track remaining work and its entry conditions. **Status:** Maintained for the local
checkout, reviewed 2026-12-10. This is not a deployment report or permission to run an experiment.
Completed implementation accounts and measurements are linked below rather than repeated here.

## Current focus: learning and maintainability

The owner's priority is to understand Archivist, practice a reliable development workflow, and
explain the project confidently. The structural refactoring has separated the React screen,
state hooks, HTTP boundaries, archive operations, and current answer workflow. Documentation now
separates today's navigation from dated migration accounts.

Start with the [question's round trip](docs/architecture/system_overview.md#follow-one-submitted-question)
and use the [task-to-file map](docs/architecture/project_structure.md#a-task-to-file-map) alongside it.

The final cleanup places progressive stream decoding in `frontend/src/api/ndjson.ts`, beside
the HTTP client, and removes unused compatibility reexports from the backend entry modules.
Configured service delegates and imports still used by tests/scripts remain. The November 30
naming pass makes screens, panels, form handlers, and HTTP requests explicit; the
[frontend naming guide](docs/architecture/frontend_components.md#names-tell-you-what-kind-of-file-you-are-opening)
records the convention. The
[development journal](docs/history/BLOGNOTES.md) records the audit and verification.

**Pause structural refactoring here.** Trace the current question/response path and explore its
tests before choosing another change. Further refactoring should address a specific difficulty
encountered while reading or modifying the code, rather than splitting a file just because it is
large. The migration has completed offline review, including current-versus-historical
source identity checks. Committing and deployment remain separate actions.

### Implemented locally: verified contents and chapter-count answers

Requested by the owner on 2026-12-03 for a later guided exercise, after the current question
trace. Start by deriving a verified chapter list and count from the archive's document
metadata, distinguishing numbered chapters from front/back matter. Then trace how a question
about the book's structure should reach those facts instead of relying on a few retrieved
passages. Agree on the scope before adding word counts or edition-specific page counts.

The first implementation is `documents/chapter_inventory.py`: parse the explicit `Chapter N:`
title convention and build numerically ordered chapter records from a supplied document
inventory. Preserve titles and filenames, reject duplicate numbers or invalid metadata, and
count the returned records rather than the highest chapter number. Synthetic tests cover these
rules; no manuscript-specific count is hard-coded.

The current `manuscript-structure-v2` count branch requires a verified contents outline.
`documents/book_outline.py` reconstructs the stored contents from manifest-bound chunks and
checks its titles, ordering, and numbered-chapter coverage against imported documents. Generated
RAG modes receive that outline alongside passages under `retrieval-authored-outline-v1`, with
typed structural citations and a separate reader reference. Ordinary retrieval exclusions stay
unchanged; no re-embedding is required. Missing or inconsistent contents yields an unavailable
local count, while ordinary RAG can still use its passage-only path. Public/development and
Complete/Progressive deliveries share these rules. Synthetic checks establish local behavior,
not deployed corpus identity or live answer quality. See the
[backend walkthrough](docs/architecture/system_overview.md#chapter-count-branch).

Next, review the change and verify the selected runtime before deployment. Then, with separately
authorized live calls, check counts, chapter titles/order, mixed historical/structural questions,
and page-count abstention. Chapter lists can use the generated path; Essential still returns
passage excerpts except for explicit local count requests. Broader deterministic routing, word
counts, and edition-specific page counts remain outside this step.
Learning sessions focus on design decisions, integration, and verification, with routine
implementation delegated to the agent when requested.

## What the checkout currently implements

The December 10 reliability pass implements the seven reproduced review fixes and adds offline CI.
Prepared answers now verify their approved edition and text; conversation limits, errors, and retry
history match their contracts. Development archive operations enforce budgets, reject colliding
source names, and publish completed replacement indexes atomically. Previous successful custom
collections are retained for in-flight readers and manual rollback; automatic cleanup is deferred.
Review and publication of this change remain separate from implementation.

Caching is deferred after a 30-run local measurement: material loading, hashing, integrity, and
outline checks took 42.207 ms median (39.325–52.729 ms). This used warm files and an in-memory
collection adapter, excluding actual Chroma I/O and provider work. Measure those costs on the
intended runtime before adding a cache with an invalidation policy.

| Area | Current local behavior | Read more |
| --- | --- | --- |
| Reader interface | React/TypeScript; Professional is the new-reader mode and Complete is the default delivery. Mode changes affect future turns. | [Frontend components](docs/architecture/frontend_components.md), [modes](docs/architecture/archivist_modes.md) |
| Built-in manuscript answers | `retrieval-authored-v5`: shared passage retrieval, direct cited evidence for Essential, one authored response attempt for generated modes with an Essential fallback. | [System overview](docs/architecture/system_overview.md), [standing policy](AGENTS.md#current-priorities-and-answer-surfaces) |
| HTTP exposure | Separate development and restricted public apps, selected by server configuration at startup. | [API boundary](docs/architecture/system_overview.md#development-and-public-exposure) |
| Other answer paths | Local product help, opted-in prepared answers, narrow character conversation, historical policies, and a default-disabled full-context experiment have distinct conditions. | [Which path am I reading?](docs/architecture/system_overview.md#which-path-am-i-reading) |
| Reader orientation and controls | First-visit orientation and shared perspective chooser are implemented locally. | [Onboarding](docs/architecture/reader_onboarding.md) |

These statements describe source behavior. They do not establish the commit, configuration, or
corpus currently deployed. A source refactor also changes source identities; it is not the frozen
candidate used by an earlier evaluation, even when offline behavior checks pass.

## Open work and its gates

| Work | Recorded status | Required before proceeding |
| --- | --- | --- |
| Standard-versus-Fast latency comparison | Harness implemented offline; live run has not started. | New exact **$12.00** authorization for the six-attempt protocol. Promotion remains `owner_pending` until an acceptable-cost threshold is supplied. See the [pending design](docs/designs/product_fast_latency_comparison.md). |
| Published first-edition activation | November 3 preparation/staging is recorded; it does not establish current production activation. | Separately approved activation and the identity/rollback checks in the [edition update guide](docs/guides/published_first_edition_update.md). Preserve July corpus/evaluation identities. |
| Deployment identity verification | Not established by this documentation or refactoring pass. | Verify the actual deployed commit, profile, and corpus against the intended release using the [deployment guide](docs/guides/public_deployment.md). |
| Production-performance v2 | Later, separately versioned measurement. | Verified deployment identity, a declared cohort and protocol, and fresh authorization. Preserve v1 unchanged; comparisons must identify the different answer policy. |
| Semantic scoring supplement | Optional, lower priority; the first descriptive baseline's semantic scorecard remains incomplete. | Separate calibration/supplement scope, the declared subset and agreement checks, and preserved original outcomes. Never repair the baseline by changing its denominators. |
| Educational project write-up | An opportunity to explain the architecture and what the measurements taught us. | Tie every numerical claim to its exact candidate, cohort, denominator, and limitations. Use the [evaluation history](docs/history/reports/evaluation_history.md). |

The comparison design owns its latency, integrity, no-retry, and cost gates. This shorter roadmap
does not replace that protocol. No live provider run, archive rebuild, deployment, or new feature
is authorized by the roadmap alone.

## Completed evidence to preserve

| Record | Status and interpretation |
| --- | --- |
| Frozen V26 gold lock, retrieval benchmark, and first answer baseline | Completed historical evidence. The answer baseline is descriptive; decomposition failures limit claim-derived results. Preserve the gold, candidate, artifacts, and original denominators. |
| Production-performance v1 | Completed 33-attempt cohort for its recorded deployment; 29 valid completions and four failures. An observed cohort, not an SLA or current deployment measurement. |
| Retrieval-authored v3 | Terminal timeout diagnostic. Do not resume or relabel it as a quality cohort. |
| Retrieval-authored v4 and its separate social suite | Complete and sealed. V4 results do not become v5 results after a refactor. |
| Product latency smoke | Complete, sealed three-question diagnostic; not a general latency or quality claim. |
| V27 and application-compiled cue selection | Historical, superseded iterations; not the current product default. |

The [history index](docs/history/README.md) and
[evaluation index](docs/history/reports/evaluations/README.md) locate the accounts and artifacts.
The [locked measurement contract](EVAL_CONTRACT.md) and [standing rules](AGENTS.md) retain the
governing requirements. Historical commands are records of the original checkout, not instructions
to replay completed runs.

## Deferred possibilities

| Possibility | What would make a useful next step |
| --- | --- |
| Curated Virginia History Archive | Explore available source material and its limits, then define a bounded proof of concept. Keep the learning goal central and preserve manuscript-only scope as a deliberate choice. No feature development is underway. |
| Reusable uploads and private family archives | A later, separate design scope covering corpus isolation, access permissions, storage, and operating limits. The existing development tools are not a public upload product. |
| Index Assistant Mode | Define a separate gold set and measurement contract before repairing or promoting its ranking behavior. |
| Additional edition locators | Obtain edition-specific pagination and bind each profile to its source hash. |
| Retrieval tuning or learned reranking | Identify a retrieval problem and use fresh development material; held-out questions cannot become tuning data. |
| Precision@k claims | Establish exhaustive relevance judgments and amend the contract before collecting results. |
| Saved conversations | Define retention, deletion, consent, and public abuse boundaries first. |

## Where the detailed history went

The [previous roadmap](docs/history/notes/roadmap_snapshot_2026-11-29.md) preserves the full
workstream table, completed sequence, evaluation recovery accounts, and publication criteria.
The [previous structure guide](docs/history/notes/project_structure_snapshot_2026-11-29.md)
preserves the migration explanations and per-step verification counts. Their dated “next” and
“current” statements are historical. The [development journal](docs/history/BLOGNOTES.md) remains
the chronological record; new results belong there, with current priorities summarized here.
