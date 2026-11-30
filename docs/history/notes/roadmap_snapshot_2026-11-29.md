> **Historical snapshot — 2026-11-29.** The roadmap as it stood after the answer-material extraction.
> Preserved before documentation consolidation. “Current,” “next,” and completed-check
> claims below belong to their original checkpoints, not a fresh production inspection.
> Original prose and command blocks are retained; relative Markdown links are rebased.
> Use the [current roadmap](../../../ROADMAP.md) and
> [current project map](../../architecture/project_structure.md) for navigation today.

# Archivist — Roadmap

## Answer-material loading checkpoint — 2026-11-29

Completed locally: `services/answer_materials.py` loads passages and corpus records, gathers
trace identities, and calls the shared integrity checker. `AnswerMaterials` carries the loaded
values, check result, and check duration back to `answer_project_question_result`. The service
retains early returns, progress events, resolver/strategy selection, and provider decisions.
The separate readiness operation preserves its missing-manifest exception; the question path
still passes missing identity information to the checker. Integrity rules remain in shared code.

The moved loading/check logic is preserved with explicit path/callback dependencies. Expanding
the named record in the source audit recovers the original coordinator logic. Service signatures,
startup, the other 42 functions, and all existing tests are unchanged. The service shrank from
922 to 891 lines. Twenty-six new synthetic cases pass before and after extraction; the focused
suite passes 117 checks. Ruff, the full backend suite (1,904 passed, one intentional live-test
skip), all frontend suites, and the TypeScript/Vite build pass. Documentation explains the record
and caller boundaries. No live provider call, feature, dependency, deployment, staging, or commit
is included. The next planned step is the overall architecture review before further splitting.

## Book-index tools checkpoint — 2026-11-29

Completed locally: `services/book_index.py` groups `candidate_terms`, `search_existing_index`,
and `generate_index_entry`. The three existing service entry points retain their signatures
and pass loaders, search callbacks, and provider access explicitly. Shared matching, context
selection, prompts, generator settings, and the separate CLI remain with their existing owners.
This organizes the earlier development tools without promoting or extending Index Assistant Mode.

All three moved bodies and the other 41 service functions are unchanged. `web_project.py`
shrunk from 965 to 922 lines. Two existing tests update only the context-finalizer replacement
location and imports. Twenty new synthetic cases pass before and after extraction, alongside
existing prompt/model/retrieval tests: 61 focused checks. Ruff, the full backend suite
(1,878 passed, one intentional live-test skip), all frontend suites, and the TypeScript/Vite
build passed. Documentation explains book indexing separately from vector search indexing.
No live provider call, feature, dependency, deployment, staging, or commit is included.
Loading/checking answer material and the subsequent architecture review remain future steps.

## Current answer workflow checkpoint — 2026-11-29

Completed locally: `answering/retrieved_answer_workflow.py` owns the existing current RAG
workflow, including its narrow character-social branch, length selection, provider deadlines,
direct evidence, authoring, and fallback coordination. `web_project.py` retains corpus loading
and preflight, resolver/strategy selection, product help, prepared answers, and startup setup.
The service imports the workflow under its existing private name; HTTP callers are unchanged.

All four moved function bodies and signatures are preserved apart from the workflow's clearer
name. Five timeout constants retain their values, and all 44 remaining service functions are
source-identical. The service shrank from 1,378 to 965 lines. Nineteen test dependency replacements
now target their owning module; existing assertions and fake behavior are intact. Nine additional
synthetic cases pass against both the original and extracted workflow; 100 focused checks pass.

Ruff, the full backend suite (1,858 passed, one intentional live-test skip), all frontend suites,
and the TypeScript/Vite build passed. A compatibility error-message import caught by the full
suite was restored before the successful final run. The task map and question trace explain
the service/workflow boundary. No prompt, retrieval policy, route, dependency, historical record,
live provider operation, deployment, staging, or commit change is included.

## Archive indexing and search checkpoint — 2026-11-29

Completed locally: `services/search_indexing.py` owns the existing embedding request/error
handling and archive indexing workflow. `services/archive_search.py` owns the ordinary and
semantic-only archive retrieval coordinators. Four existing service entry points retain their
signatures and pass configured paths, the model, client factories, and callbacks explicitly;
the error-description helper remains available through a direct import.

The five moved bodies preserve their logic with explicit dependency names. The other 44 service
functions, startup constants, client factories, shared retrieval core, and built-in answer
workflow are unchanged. Book-index entry generation remains separate. The service shrank from
1,414 to 1,378 lines; configuration remains visible in its short forwarding functions.

Thirty-four new synthetic cases and the existing retrieval/model/cost checks passed before and
after extraction: 146 focused tests. Ruff, the full backend suite (1,849 passed, one intentional
live-test skip), all frontend suites, and the TypeScript/Vite build passed. Existing test files,
API routes, prompts, and historical evidence are preserved. No real archive was reindexed and
no live provider call, feature, dependency, deployment, staging, or commit is included.

## Development/public route checkpoint — 2026-11-29

Completed locally: `api/development_routes.py` owns the local handlers, preflight, dispatch,
and app factory. `api/public_routes.py` owns public handlers, middleware, readiness, budgets,
disclosure, request state, and the existing public app factory. Seven shared answer-option
helpers live in `api/answer_options.py`. `web_api.py` retains the existing startup entry point,
exposure selector, development singleton, and explicit compatibility imports; it shrank from
1,727 to 112 lines. Neither route module imports the other or the entry point.

The 38 moved handler/helper/class bodies and signatures are unchanged. Development's 17
endpoint registrations retain their order; the complete public factory is unchanged. Snapshots
of 22 development and 13 public registered routes, middleware, and OpenAPI schemas match the
baseline, as do 343 request cases and their schemas. Eight existing test files change only
dependency replacement locations and imports; assertions and mock behavior are preserved.
Two new tests verify app-profile isolation and separate public request counters.

The focused baseline and extraction checks passed 350 tests with one intentional live-test skip.
The final full backend suite passed 1,815 tests with one intentional live-test skip. Ruff, all
frontend suites, and the TypeScript/Vite build passed. Maintained guides now correctly name the
existing public question URL as `/api/projects/current/question`; the earlier `/api/question`
description was inaccurate. No URL, request contract, public protection, dependency, live provider
call, deployment, staging, or commit change is included. Further service extraction remains future work.

## API request and delivery checkpoint — 2026-11-29

Completed locally: the first two approved API refactoring steps. `api/request_models.py` owns
the six request/history models, the development policy enum, and their validation constants.
`api/progressive_delivery.py` owns stream framing, safe errors, heartbeats, text-free timing,
worker retention, and public request-slot cleanup. Existing `web_api` entry points remain
available through direct imports. Routes, startup, preflight/disclosure checks, and service
dispatch remain in `web_api.py`; its source shrank from 2,327 to 1,727 lines.

All seven request/enum definitions and six delivery definitions moved intact. The other 39 API
definitions and startup/route logic are unchanged. All 343 synthetic request cases, six model
schemas, the policy enum, and both application OpenAPI schemas matched the baseline. The 293
focused tests passed before extraction and after each step, including two new lifecycle cases
for worker-first completion and stream-first disconnection. Ruff, the full backend suite
(1,813 passed, one intentional live-test skip), all frontend suites, and the TypeScript/Vite
build passed. Existing test files, services, prompts, and historical evidence are preserved.

**Review checkpoint:** stop here to review validation, request coordination, and delivery as
separate responsibilities. Route separation and further service extraction remain proposed work.
No live provider call, dependency change, deployment, staging, or commit is included.

## Development source-presentation checkpoint — 2026-11-29

Completed locally: `api/development_sources.py` owns `citation_label`,
`merge_adjacent_chunks`, and `source_payload`, beside the existing `api/public_sources.py`.
The API imports the development builder directly; the three earlier service names remain
available through compatibility imports. All three complete function definitions are unchanged.
Source numbering follows input order, while display groups combine neighboring passages after
retrieval. Public excerpt restrictions and server-owned route selection remain unchanged.

All 375 synthetic cases matched byte for byte before and after extraction, including complete
payloads and exception types/messages. The existing 130 focused tests passed before and after.
Ruff, the full backend suite (1,811 passed, one intentional live-test skip), all frontend suites,
and the TypeScript/Vite build passed. The other 49 service functions and all existing test files
are unchanged; the service shrank from 1,500 to 1,414 lines. No provider call, dependency change,
historical-record rewrite, production deployment, staging, or commit is included.

## Answer-run reporting checkpoint — 2026-11-29

Completed locally: `answering/answer_run_details.py` owns the four generation-report builders
for retrieval-authored, character, product-help, and prepared answers. `web_project.py` imports
their existing names directly; the complete function definitions and signatures are unchanged.
Strategy, answer-length, validation, and fallback decisions remain in their existing locations.

All 908 complete synthetic reporting records matched byte for byte before and after extraction,
including field order and prompt/schema fingerprints. The existing 355 focused tests passed
before and after. Ruff, all 1,811 backend tests (with one additional intentional live-test skip),
frontend suites, and the TypeScript/Vite build passed. The other 52 service functions and all
existing test files are unchanged; the service shrank from 1,689 to 1,500 lines. No provider call,
historical-record rewrite, dependency change, deployment, staging, or commit is included.

## Conversation-context checkpoint — 2026-11-29

Completed locally: `services/conversation_context.py` owns the six existing history and follow-up
helpers, their six limits, and the unchanged resolver instructions. Existing `web_project.py`
entry points and constant names remain available. The service supplies the provider client
factory and retains resolver selection, corpus preflight, and answer coordination.

Twenty-five new synthetic regression cases and the existing conversation/application/full-context
checks passed before and after extraction: 116 focused checks. Ruff, the full backend suite
(1,811 passed, one intentional live-test skip), every frontend suite, and the TypeScript/Vite build
passed. Source comparison confirms all six moved bodies exactly, the prompt text and limits,
and the other 50 service functions. The service shrank from 1,796 to 1,689 lines. No provider call,
policy change, API exposure change, dependency change, deployment, staging, or commit is included.

## Archive-setup checkpoint — 2026-11-29

Completed locally: `services/archive_setup.py` owns `build_project`, upload/ZIP handling,
filename cleanup, available-ID selection, and book-index detection. Six existing service entry
points retain their signatures. `web_project.py` supplies the configured projects directory,
clock, and manifest-saving function; document parsing and chunking still use the shared helpers.
Archive creation prepares passages and a description; embedding remains a separate operation.

Thirty new synthetic setup checks passed before and after extraction, alongside the existing
31 archive-description/data-access checks. The backend suite passed 1,786 tests with one intentional
live-test skip; Ruff, frontend suites, and the TypeScript/Vite build passed. Source comparison confirms the six
extracted bodies with explicit directory inputs, unchanged setup constants, and the other 50
service functions. The service source shrank from 1,907 to 1,796 lines. Existing file-handling
and error behavior, API exposure, dependencies, runtime data, and historical evidence are
preserved. No provider call, deployment, staging, or commit is included.

## Archive-description checkpoint — 2026-11-29

Completed locally: `services/archive_details.py` owns `load_manifest`, `save_manifest`,
`current_project_manifest`, and `list_projects`. Existing `web_project.py` entry points keep
their signatures and pass configured paths and callbacks. Startup configuration, chunk loading,
document importing, search, and answer coordination remain in the existing service.

Nine new synthetic checks and the 22 existing data-access checks passed before and after the
extraction. The full backend suite passed: 1,756 tests and one intentional live-test skip. Ruff,
all frontend suites, and the TypeScript/Vite build also passed. Source comparison confirms that
the four moved bodies retain their logic with explicit path inputs, the other 52 service
functions are unchanged, and startup statements, constants, and prompts are preserved. API
routes, runtime files, dependencies, historical evidence, staging, and commits are unchanged.

## Data-access naming checkpoint — 2026-11-29

Completed locally after the owner requested clearer names: the `storage/` source package is now
`data_access/`. File paths and JSON I/O live in `archive_files.py`; shared folder normalization and
database collection naming live in `archive_names.py`. The existing corpus and cost modules moved
under the same package with explanatory introductions. Live imports in 43 Python consumers follow
the new paths, and the existing 22 helper tests are now named `test_archive_data_access.py`.

The nine helper bodies and the corpus/cost logic are preserved. The service keeps its configured
path entry points and existing API terminology. All 1,747 backend tests passed with one intentional
live-test skip, along with Ruff, the frontend suites, and the TypeScript/Vite build. The old source
folder and its disposable Python caches are gone; runtime documents and databases did not move.
Historical source-identity lists and sealed records retain their prior paths. No dependency,
feature, deployment, staging, or commit change is included.

## Project storage checkpoint — 2026-11-29

Completed locally: nine naming, path, and JSON helpers now live in
`backend/src/archivist/storage/projects.py`. The five path helpers receive the projects directory
explicitly. Existing service entry points delegate with `PROJECTS_DIR`; JSON/naming helpers remain
available through service imports. Startup configuration, manifest/import operations, retrieval,
and answer coordination stay in `services/web_project.py`.

Twenty-two synthetic baseline checks passed before and after extraction, covering reserved IDs,
configured paths, missing/damaged files, Unicode writes, manifest behavior, and chunk locations.
Layout checks also passed from different working directories. The full suite passed: 1,747 backend
tests, one intentional live-test skip, Ruff, all frontend suites, and the TypeScript/Vite build.
Source comparison confirms the other 51 service functions, startup sequence, constants, and
prompts are unchanged. No private data, database, dependency, frontend, or deployment change is
included. Higher-level project operations remain a separate possible refactoring step.

## Settings component checkpoint — 2026-11-28

Completed locally: `frontend/src/chat/ConversationSettings.tsx` now renders the existing perspective,
theme, scope, delivery, hidden overrides, and replay controls. ConversationComposer keeps the form,
keyboard handling, submit button, thread-only Settings visibility, and the panel reference used to
close Settings on submission. Its source shrank from 429 to 145 lines. State remains in QuestionMode
and its existing hooks; no new state layer or wrapper element was introduced.

Three new Settings presentation tests passed before and after extraction; the settings suite now
has 12 tests. All 80 synthetic static HTML comparisons matched exactly. Source comparison confirms
the existing derived values, control markup, prop types, and form handlers. All frontend suites,
TypeScript/Vite build, Ruff, and 1,725 backend tests passed, with one intentional live-test skip.
No dependency, CSS, API, backend, or deployment change is included. Browser layout was not revalidated;
the evidence here is unchanged markup/styles and offline interaction checks.

## Conversation hook checkpoint — 2026-11-28

Completed locally: `frontend/src/chat/useConversation.ts` owns the draft, turns, conversation ID,
and the existing submission, complete/progressive request, and retry handlers. QuestionMode keeps
page composition, focus/scrolling, theme, clipboard, budget confirmation, and cost-controller
coordination. Its source shrank from 731 to 446 lines. The learning trace now crosses from the
page's `submit` into the hook's `askQuestionNow` and `runTurn`.

Fourteen synthetic React interaction tests passed before and after extraction. The new
`npm run test:conversation` command covers pending guards, history/profile limits, retry snapshots,
new-thread identity, budget confirmation, result/credit errors, costs, progressive activity,
fallback eligibility, and interrupted streams. All other frontend suites, TypeScript/Vite build,
Ruff, and 1,725 backend tests passed, with one intentional live-test skip. Source comparison
confirms the existing request logic after adapting references to hook inputs/callbacks, plus
unchanged page markup and effects. No dependency, backend, deployment, or evaluation change is
included. Extracting Settings presentation remains a possible later step.

## Onboarding hook checkpoint — 2026-11-28

Completed locally: `frontend/src/onboarding/useOnboarding.ts` groups the existing tour/replay
state, opener reference, saved-progress handlers, and source-tip acknowledgements. QuestionMode
keeps coordination with the cost panel, source-bearing turns, and the question-field focus callback.
OnboardingTour retains its rendering, dialog focus, and spotlight positioning. The conversation
request/retry lifecycle remains a separate possible follow-up.

Eight new mocked React interaction tests passed both before and after extraction, covering
replay without saved-progress changes, focus restoration, cost-panel closure, source eligibility,
and acknowledgements. `npm run test:onboarding` now includes them. Existing frontend suites,
TypeScript/Vite build, Ruff, and 1,725 backend tests passed, with one intentional live-test skip.
Source comparison confirms relocated handlers/state initializers and retained JSX, effects,
request handlers, and focus logic. No dependency or production behavior change is included;
jsdom checks do not establish real-browser layout or native modal behavior.

## Answer-settings hook checkpoint — 2026-11-28

Completed locally: `frontend/src/chat/useAnswerSettings.ts` groups the existing perspective,
facet, answer-strategy, and delivery state. QuestionMode uses its values and handlers while
retaining theme, request/retry, conversation, and onboarding responsibilities. New-conversation
reset delegates to the same facet-reset handler. This completes the first proposed hook extraction;
conversation and onboarding hooks remain separate possible follow-ups.

Three mocked React interaction tests passed before and after extraction. The expanded settings
suite has nine passing tests covering defaults, overrides, independent hook instances, stored
delivery, unavailable features, storage failures, prior turns, and retries. jsdom 26.1.0 is a new
development-only dependency; existing dependency versions are unchanged. Existing frontend
suites/build, Ruff, and 1,725 backend tests pass, with one intentional live-test skip. Source
comparison confirms the existing state initializers, request handlers, JSX, and effects are
preserved. The verification sequence now includes `npm run test:settings`.

## Frontend component checkpoint — 2026-11-28

Completed locally: 26 existing React components now have individual files grouped by feature.
`frontend/src/App.tsx` is 95 lines instead of 3,741 and owns startup/readiness. The existing
conversation lifecycle remains in `chat/QuestionMode.tsx`; composer, turn, cost, and citation
components retain their props and state. Earlier unmounted project tools are preserved under
`frontend/src/projects/`. See the [frontend guide](../../architecture/frontend_components.md).

All 74 extracted declarations retain their original bodies and existing explanatory comments.
The module dependency audit found no runtime cycles among the extracted modules. Existing
frontend suites, TypeScript/build, Ruff, and 1,725 backend tests pass, with one intentional
live-test skip. Static rendering matched across 65 synthetic scenarios covering App and all
26 extracted components; this comparison does not exercise browser effects. No backend logic,
HTTP behavior, CSS, dependency versions, production deployment, or evaluation cohort changed.

## Documentation and readable-code checkpoint — 2026-11-28

Completed locally: documentation is organized by purpose and status under `docs/guides/`,
`docs/architecture/`, `docs/designs/`, `docs/history/`, and `docs/evidence/`. Start at the
[documentation index](../../README.md). The root README is a concise setup/navigation page;
its detailed historical descriptions and evaluation chronology are retained in history.
The `docs/` root now contains only its README and purpose directories. Evaluation accounts
are grouped by experiment under history; generated cost and result files belong in evidence.
Protected artifacts, canonical prompts, locked fixtures, and the measurement contract retain
their original contents. Historical report links and live consumers follow relocated files;
frozen Git-path allowlists and old manifest identities remain unchanged. The former top-level
compatibility pointers have been removed.

The standing source-file convention now pairs a plain-language purpose with a technical role.
Eight main frontend/backend files demonstrate it, and future source work should maintain it.
No component extraction or application behavior change is included in this documentation task.
Local links, protected-file hashes, and comment-only source changes were checked. Ruff,
frontend suites/build, and 1,725 Python tests passed with one intentional live-test skip.
The subsequent remaining-document cleanup updates three annotation-tool prompt references
without changing its algorithm. Its 36 focused offline tests, a synthetic default-prompt check,
Ruff, and the documentation link/content audit pass. No application behavior or deployment changed.

## Layout and learning checkpoint ? 2026-11-28

Completed locally: a layout-only migration into `frontend/` and `backend/`, with Python source
grouped by responsibility under `backend/src/archivist/`. Tests, scripts, dependencies, launch
commands, and VS Code discovery follow the new paths. The directory and task-to-file guide is
in [docs/architecture/project_structure.md](../../architecture/project_structure.md). Offline verification passed: 1,725
Python tests, one intentional live-test skip, Ruff, frontend delivery/mode/onboarding checks,
and the frontend build. No production deployment, new archive feature, or evaluation cohort
was included. This checkpoint supports the owner's codebase-learning workstream.

## Purpose

Published first-edition maintenance checkpoint (2026-11-03): provider-free preparation is complete
on a separate branch. The staged publication has 480 embedded chunks and verified printed-page
locators. The authorized full embedding run completed for $0.00433228, and the private replacement
bundle passed readback and local public-app checks. Separately approved production activation is
the next gate. The July corpus and all
historical measurements remain preserved; this update does not open or rerun a historical cohort.
See [the bounded update runbook](../../guides/published_first_edition_update.md).

This file records Archivist's current workstreams, gates, and next evidence-producing sequence. It
is a roadmap, not the detailed experimental contract or the historical development journal:

- [`EVAL_CONTRACT.md`](../../../EVAL_CONTRACT.md) defines what formal measurement means;
- [`docs/history/protocols/gold_set_authoring.md`](../protocols/gold_set_authoring.md) defines the private held-out authoring
  and provenance workflow;
- [`AGENTS.md`](../../../AGENTS.md) contains standing implementation rules; and
- [`docs/history/BLOGNOTES.md`](../BLOGNOTES.md) preserves the development history and article material.

Archivist remains a retrieval-augmented question-answering system over one long-form historical
manuscript. Its public reader experience is already live; its retrieval-only held-out diagnostic
and its first formal held-out answer-quality baseline are complete. The latter is a descriptive
mechanical baseline, not yet a complete semantic answer-quality scorecard, and those accomplishments
must not be conflated.

## Current checkpoint — 2026-08-13

The built-in retrieval product now defaults to `retrieval-authored-v5`. High-confidence follow-up
resolution is local. One `text-embedding-3-small` request supplies dense query scores; the shared
dense/BM25 reciprocal-rank-fusion retriever and context finalizer then package four to eight
source-bound units, targeting about 2,500 estimated evidence tokens under a hard 4,500-token
evidence ceiling. Frozen `evidence-planned-v26` remains immutable and explicitly callable for
development/evaluation policy compatibility. V27 compact remains an unpromoted historical
experiment whose reader-facing selector has been removed. The separately versioned
`full-context-v2` experiment remains feature-gated and disabled on the public deployment.

The reader-facing application now implements:

- a live, book-specific public demo with private server-side corpus storage and bounded source
  disclosure;
- five reader-selectable modes: Professional, Essential, Pretty Pink Princess, Baleful Black
  Baron, and Ruthless Red Realist;
- five mode-linked appearance choices under Advanced controls;
- Complete answer as the recommended fail-closed default; and
- Progressive response as an experimental checked-claim delivery option.

Essential returns direct cited evidence and makes no prose-generation call, but it is not
providerless: it uses the shared query-embedding request. Each of the other four modes adds exactly
one no-retry `gpt-5.6-sol` authored-response call with low reasoning and medium verbosity. The
existing `QuestionPlan` selects ordinary 500-700 reader-visible-token guidance with a 1,800-token
API ceiling, or 900-1,100 with a 2,400-token ceiling when `BROAD_SYNTHESIS` is present. These
targets are advisory and never justify padding, repetition, or invention; concise special
dispositions may be shorter. That model writes free, question-responsive prose over the rich
dossier and ends with one to three in-character follow-up questions. Grounded runs name opaque
dossier-unit IDs; local code validates and maps those IDs to `[Source N]`. Input schema
`archivist.authored_response_input/2` carries the length profile; output schema
`archivist.retrieval_authored_answer/1`, renderer `retrieval-authored-renderer-v1`, one-call rule,
and zero retries remain unchanged. Retrieval and authoring share 35 seconds:
embedding is capped at eight seconds and authoring at thirty. Timeout, transport failure, provider
exception/refusal, structured-output rejection, and local contract-validation failure receive
distinct text-free diagnostics while the reader sees the same generic Essential fallback. Advanced lens, voice, and worldview settings affect
the generated prose. Dormant mode
definitions and assets are compatibility-only, not current UI/API choices.

Before retrieval, every registered generated mode recognizes only a narrow, conservatively
classified set of social or personal questions. `character-conversation-v3` makes
one no-retry `gpt-5.6-sol` call with low reasoning, low verbosity, a 12-second timeout, and a
576-token ceiling; it sends
the question and character instructions but no embedding, manuscript text, retrieved evidence,
dossier, or history. The output is fictional persona conversation with one to three explicit
manuscript-leading questions and no citations or historical facts. Failure uses deterministic
in-character local dialogue, not Essential. Historical, manuscript, mixed, and Essential turns
continue through the grounded path. The route derives eligibility and behavior from the generated-
mode registry, so Professional and Ruthless Red Realist are covered now and future registered
generated modes inherit it without route edits. The composer labels its disclosure
**Settings**, shows the active perspective above the input, and labels any advanced override
exactly **Custom** while disclosing its underlying preset and distinguishing appearance from bias.

The public service is live at `https://archivist.mcrombie.com`, and the first fixed production-
performance cohort is complete against deployed wrapper commit
`e71d9b79a60a894cb38451c37e0d43b7f9149fa9`. Production deploys remain manual. `/api/version`
bound Render's authoritative `RENDER_GIT_COMMIT`, one unchanged process epoch, the corpus and V26
RAG identities, and the versioned `$2.00` public Complete-RAG request ceiling before any measured
question was sent. That production-performance v1 identity and every result below remain unchanged.
The next source release's public runtime identity schema is
`archivist.public_runtime_identity/4`; it separately binds `retrieval-authored-v5`, hybrid
BM25/RRF retrieval, `text-embedding-3-small`, and the generated-prose model while retaining the
frozen V26 identity. Manual deployment and live identity parity have not yet been verified.

The cohort attempted all 33 predeclared answerable items without retry or replacement. Twenty-nine
were valid successful completions and four failed, for a 12.1212% all-attempt error rate; there
were zero instrumentation failures. Server p50/p95 were 54.393/113.801 seconds across those 29
successes; client p50/p95 were 54.493/113.829 seconds. The run recorded 500,164 tokens, 80 priced
and zero unpriced events, and `$4.90594694` estimated API cost. This is one observed warm cohort,
not an SLA or performance guarantee.

The four failures were localized after successful planning and evidence selection at the
generation-contract boundary: two `missing_unit_requirement_id` cases, one
`obligation_role_mismatch`, and one `unsupported_requirement_has_unit`. None was a budget,
transport, deployment-identity, or instrumentation failure.

The separate `retrieval-authored-v3` Professional run is now terminally closed as a timeout
diagnostic, not a quality cohort. It attempted 37 generations once, producing 30 authored answers
and seven Essential fallbacks; stopped after 14 held-out decomposition attempts; ran zero rubric
or persona calls; and recorded `$1.591521500`. Its final reconciliation and closure were
provider-free. V4 was opened afterward, so none of those results measures v4.

### Last measured development checkpoint

V24 remains the last complete unchanged ten-question **development** cohort. It completed all ten
items with zero retries and valid traces, mappings, and citation tokens. Strict manual grading
found 21/58 essential claims, 23/26 target document groups, 4/25 listed failure modes, and 9/10
expected behaviors. It took 589.577 seconds and cost an estimated `$1.53158052`.

That cohort is useful diagnostic history, not held-out evidence. The ten practical questions were
repeatedly used to guide V11–V26 and therefore cannot support a public benchmark or resume
improvement claim. G007 remains a mechanical development sentinel only; its reader-quality score
is not a gate that may suppress the full development cohort.

V25 subsequently added source-bounded completeness and explicit complete/partial/insufficient
outcomes. V26 added corpus-agnostic comparison grammar before premise adjudication. Neither has
completed the formal held-out evaluation described below; frozen V26 is now the candidate under
measurement.

### Formal held-out gold lock

**Locked — 2026-08-07.** The private-safe gold JSON and version-4 provenance sidecar are committed
against the frozen V26 candidate. Schema, composition, source-location, question-commitment,
development-overlap, privacy, provenance, and clean candidate-boundary checks pass. No held-out
item had reached Archivist at lock time.

**Owner-adjudicated source preserved — 2026-08-06.** H039 was removed by owner decision,
leaving 37 questions across the contracted six strata: 8 focused biographical, 8 focused
analytical, 5 conceptual, 10 broad thematic, 4 out-of-corpus, and 2 adversarial-premise. H020 and
H040 also remain intentionally absent. The final DOCX and canonical private JSON are separate from
the source workbook. Run-of-record schema, composition, manifest-location, and development-overlap
checks passed before candidate exposure. The answer-quality run later began on August 9.

The ordered owner fields and final annotations are bound to candidate
`8d3c6c9c0e7175ff6bd248ee3e9f2863793f700e` under
`evidence-planned-v26`. No external annotation request was made before lock and no H-item had then
reached the answer generator. The later retrieval-only diagnostic sent the 37 locked question
strings to the declared embedding endpoint, but no gold annotation or manuscript passage
accompanied them.

### Answer-quality run incidents and recovery

**Interrupted fail-closed — 2026-08-09.** The owner-authorized `$20.00` run sealed H001 and H002.
H003 then made one embedding call and reached a trace-backed deterministic `clean_abstention`
before answer generation. The harness did not recognize that valid early-release shape and stopped
fail-closed. It made no retry and no H003 answer-generation call. Cumulative recorded spend is
approximately `$0.2957022`. H003 is likely a false abstention and remains part of the result.

Recovery is exact and provider-free. Preserve the original partial run root unchanged; migrate its
audited contents into the dedicated sibling root; retain the H001/H002 inner generated-item
payloads unchanged; construct H003 only from its sealed retrieval trace and existing ledger; then
resume at the first missing provider operation under the same cumulative cap. The final report
binds the migration artifact, identifies H003 as trace-recovered, observes generation latency for
36 of 37 items, and discloses that limitation publicly. This is continuation of the unchanged
cohort, not a retry or a repair of H003.

**All answers sealed; two decompositions stopped fail-closed — 2026-08-09.** The audited recovery
completed all 37 frozen V26 answers. The first two canonical Terra calls, for H001 and H002, each
completed once but returned claim text that did not exactly match declared character spans in the
sealed answer. The harness rejected both outputs. Each provider response was retrieved by its
existing response ID without a model call and preserved as a private hash-bound snapshot. No span
or text repair and no retry occurred. Recovery-02 now contains 90 provider events and recorded
cumulative spend of `$5.46195397`.

Leave recovery-02 immutable. The next recovery is a provider-free recovery-03 sibling migration
that binds all 37 answers, the ledger, both private response snapshots, and two explicit technical
decomposition failures. Resume must skip H001 and H002 and make exactly 35 missing Terra calls,
one per remaining answer, under the same cumulative `$20.00` cap. Any further completed parseable
result that reproduces one of the four predeclared local ID/span failures is sealed without repair
or retry and the run continues; every other unexpected failure stops. Completion means 37 answers
and exactly 37 attempted canonical decomposition calls, partitioned into `N` usable decompositions
and `37 - N` disclosed technical failures. Only decomposition-dependent denominators exclude those
failed attempts. This is measurement-instrument recovery, not candidate repair.

**Recovery-03 advanced, then H029 ended incomplete — 2026-08-09.** The provider-free migration
preserved H001/H002, and the resumed pass sealed 27 ordered outcomes. H029's one Terra call then
ended with provider status `incomplete`: 8,000 output tokens, all reported as reasoning, and no
output text. No retry occurred. The existing response was retrieved by ID without a model call and
privately snapshotted. Recovery-03 has 116 provider events and cumulative spend of `$6.80227647`.

**Recovery-04 closed the complete descriptive baseline — 2026-08-09.** The provider-free migration
preserved recovery-03, sealed H029 as `incomplete_response`, and the resume made exactly the nine
untouched H030–H038 calls. No answer or decomposition attempt was retried. All 37 answer artifacts
are preserved: 35 completed/released answers and two generation-side technical-error artifacts.
The decomposition ledger closes at exactly 37 Terra attempts, of which ten are usable and 27 are
technical measurement failures—26 `exact_span_mismatch` and one `incomplete_response`. The latter
are failures of the measurement instrument, not 27 failed V26 answers.

The report covers 198 sources and 251 citation references. Available mechanical results are
citation resolvability 251/251 (1.000), malformed citations 0/250, citation completeness 34/41
(0.829), cited-source to gold-location match 23/34 (0.676), and gold-location retrieval coverage
75/428 (0.175). Two of the ten schema-valid decompositions are zero-claim generation-error records,
so the 41-claim denominator covers eight substantive releases; answer-level
citation syntax measures retain all applicable answers. Semantic measures remain pending by design.
The exact ledger records 125 priced events, zero unpriced events, and `$7.02298147` total spend.
This is a complete descriptive baseline, but the 27/37 instrument-failure rate sharply limits
claim-derived interpretation.

Parts of the completed annotations began as historical Claude drafts, then were directly checked,
adopted, or revised by the manuscript owner. The owner has elected to retain that adjudicated work
rather than commission a new pass solely to manufacture prospective records. Provenance v4 records
the exact limitation: the model/surface and complete raw draft were not captured, and prospective
blinding is not claimed. The owner adjudication is authoritative; the historical drafting is
assistance, not ground truth. Two claims responsible for three copied-language flags were
paraphrased without changing their source bindings, and the private privacy audit now reports zero
flags.

After formal lock:

- run H-items only through the predeclared measurement sequence and preserve every result;
- never revise the locked gold or V26 in response to a held-out result;
- treat any later answer-pipeline change as a new cohort rather than a repair to this baseline;
- keep the workbook, DOCX review copy, raw drafts, and manuscript evidence private and ignored;
  and preserve the committed private-safe gold and provenance artifacts unchanged.

## Workstreams and brief status

| Workstream / brief | Status | What remains |
|---|---|---|
| **0. Project brief and boundaries** | **Complete** | Maintain the book-specific product boundary and links to the governing documents. |
| **1. Unified Answer Mode path** | **Complete** | Preserve one shared implementation of every retrieval primitive across retrieval-backed surfaces. |
| **2. Frozen corpus and reproducible run identity** | **Mostly complete** | The corpus manifest, stable chunk IDs, hashes, eligible boundary, and explicit `l2` distance space exist. Because OpenAI currently exposes canonical `gpt-5.6-sol` and `gpt-5.6-terra` IDs but no immutable dated snapshots, the first answer cohort must bind the committed catalog observation plus requested/returned IDs and disclose the limitation. |
| **3. Held-out gold question set** | **Complete and formally locked** | Preserve the synchronized private source, committed private-safe gold, provenance sidecar, and frozen-candidate boundary unchanged. |
| **4. Retrieval recall and dense-vs-hybrid benchmark** | **Complete** | The frozen run found 24.71% dense versus 25.97% hybrid macro Recall@5 (+1.26 points), with a mixed per-stratum effect. Preserve the private text-free result and do not tune V26 from it before the answer-quality baseline. |
| **5. Citation-accuracy harness** | **Complete for the first descriptive baseline** | Preserve recovery-04 and its exact 37-attempt closure. Mechanical citation results are emitted with exact denominators; decomposition-dependent results use ten usable outcomes and disclose 27 technical instrument failures. |
| **6. Faithfulness and abstention calibration** | **Deferred, lower priority** | After the full baseline is preserved, label the fixed ten-item subset, measure judge agreement, and settle §§6–7. This work may fill semantic fields in a separate supplement; it may not delay or overwrite the baseline. |
| **7. Formal baseline and evaluation report** | **Complete descriptive baseline; semantic scoring pending** | Preserve the public/private hash-bound reports. Diagnose the decomposition instrument in a separate new measurement cohort before relying heavily on claim-derived results; any later semantic calibration is a separate supplement. |
| **8. Public-demo safety gate** | **Complete for the launched public boundary** | Continue bounded excerpts, edition-qualified locators, server-side controls, and private corpus handling. Confirm deployed-commit parity manually after releases. |
| **8A. Production observability and latency evidence** | **Complete for the first observed cohort** | Preserve the text-free public artifacts and private audit root. The 33-attempt run produced 29 latency-eligible successes, four request failures, zero instrumentation failures, 54.393-second server p50, 113.801-second server p95, and `$4.90594694` estimated cost. Treat these as one observed warm cohort, not an SLA. |
| **8B. V27 compact generation representation** | **Historical experiment; unpromoted and superseded** | Preserve the offline experiment and its proposed A/B in `docs/history/designs/latency_optimization.md`. No paid candidate call ran, its old UI selector is gone, and it is not the current product path. |
| **8C. Application-compiled answer path** | **Historical product iteration; superseded** | Preserve the closed-cue implementation history and its narrow three-call smoke. Its three 32-word cards overcorrected for structural safety and produced answers that were often too thin or off-target. Do not use its smoke as evidence about the current policy. |
| **8D. Retrieval-authored answer path** | **Current v5 default; adaptively sized and narrowly measured** | Preserve v1-v4 as historical identities. V5 keeps v4 retrieval, dossier, strict output schema, one no-retry Sol call, local citations, required follow-ups, generic fallback, diagnostics, and 35/8/30-second boundaries. `RouteTrait.BROAD_SYNTHESIS` in the existing `QuestionPlan.traits` selects advisory 900-1,100-token broad guidance and a 2,400-token API ceiling; other questions use 500-700 and 1,800. Input schema is `/2`; output and renderer remain `/1` and v1. Its sealed three-question smoke is directional only; do not turn it into a general latency claim. |
| **8E. Retrieval-authored v4 evaluation** | **Complete and sealed historical cohort** | Preserve [`docs/history/reports/evaluations/retrieval-authored-v4/runbook.md`](../reports/evaluations/retrieval-authored-v4/runbook.md), its private root, report, and fixed-length product identity unchanged. It sealed 37 once-only generation outcomes (34 generated and three delivered Essential fallbacks), the repaired decomposition phase, and all 12 social outcomes. Its observations remain v4 evidence and may not be relabelled as v5. |
| **8F. Conversational persona evaluation** | **Complete for the sealed v4 suite** | Preserve the separate twelve-outcome Professional, Pretty Pink Princess, Baleful Black Baron, and Ruthless Red Realist social suite. It is exploratory non-gold v4 evidence, not a v5 or historical-answer quality claim. |
| **8G. Adaptive-policy latency smoke** | **Complete and sealed** | Preserve the fixed three-question, non-gold [`product latency smoke`](../reports/evaluations/product-latency-smoke/protocol-and-results.md): 3/3 authored, zero fallbacks/retries, `$0.177749880` cost, and 19.772/21.967/26.105-second minimum/median/maximum wall time. Ordinary turns were 19.772 and 21.967 seconds and the broad turn 26.105; generation stages were 17.399, 18.929, and 25.449 seconds. This is directional diagnostic evidence, not p95, an SLA, quality proof, or a general latency claim. |
| **8H. Paired Standard-versus-Fast latency comparison** | **Implemented offline; live run not started** | Use the same three questions for six counterbalanced fresh Professional turns under [`product-fast-latency-comparison-v1`](../../designs/product_fast_latency_comparison.md). Pair `default` Standard with the pinned `priority` alias for OpenAI Fast; keep embeddings on the untiered standard embedding path, require exactly one embedding and generation per attempt, and allow no retry/resume. A live run needs new exact `$12.00` authorization. Latency/integrity gates are predeclared; acceptable-cost promotion remains `owner_pending`. |
| **8I. First-visit reader orientation** | **Implemented offline** | Keep the landing page independently explanatory, then offer one optional welcome plus three non-interactive spotlight steps for Ask, Perspective, and Settings. Completion and skip are versioned locally; replay remains available; after tour completion, a contextual Sources note waits for the first source-bearing answer. The flow is provider-free, keyboard-dismissable, responsive, reduced-motion aware, and documented in [`docs/architecture/reader_onboarding.md`](../../architecture/reader_onboarding.md). |
| **8J. Perspective labels as controls** | **Implemented offline** | Make the header, composer Perspective label, Settings current-mode label, and each turn mode badge open one shared accessible chooser. Selection changes future answers only; completed and pending turns retain their snapshotted label/settings, and retry remains bound to that snapshot. Preserve keyboard dismissal, focus return, modal containment for inline pickers, responsive layout, and clear future-answer copy. |

## Next sequence

The order below is the shortest credible path from the completed owner-authoring milestone to
publishable measurement. Do not substitute another retrieval iteration for the lock work at the
top of the list.

1. **Completed — hold the system still until the gold set is locked.** Existing code may be repaired for an
   independently discovered security or correctness defect, but no change may be derived from an
   H-item or its draft annotation.
2. **Completed — canonicalize the owner workbook.** H039 was removed, 37 retained items were parsed
   into private canonical JSON, and schema, location, overlap, and privacy diagnostics were run.
3. **Completed — freeze and fingerprint before first candidate exposure.** Candidate
   `8d3c6c9c0e7175ff6bd248ee3e9f2863793f700e` / `evidence-planned-v26` is frozen; the common JSON
   projection closes the old tooling gap; and `fixtures/gold_questions.commitment.json` records the
   text-free owner-field commitment.
4. **Completed — preserve owner-adjudicated annotations honestly.** The completed workbook remains
   the authoritative source. Historical Claude drafting is disclosed retrospectively; no fresh
   batch, complete raw-draft record, or prospective-blinding claim is being invented.
5. **Completed — complete and lock provenance.** The validated JSON and version-4 provenance are
   committed; exact gold, question commitment, corpus, development-registry, owner-attestation,
   privacy, and clean frozen-candidate checks pass.
6. **Completed — run the retrieval-only benchmark.** One authorized, no-retry embedding operation
   cached all 37 locked question vectors. Dense macro Recall@5 was 24.71%; hybrid was 25.97%, a
   predeclared +1.26-point delta. Hit@5 was 90.91% versus 93.94%. The five fixed-subset repetitions
   had zero spread, while the per-stratum result remained mixed. No generator or judge ran, and V26
   was not changed.
7. **Completed — finish canonical decomposition without retrying failed instrument calls.**
   Recovery-04 preserved every earlier result, recorded H029 as `incomplete_response`, and made
   exactly the nine untouched H030–H038 calls. The cohort closes with all 37 answer artifacts and
   exactly 37 Terra attempts: ten usable decompositions, 26 `exact_span_mismatch` failures, and one
   `incomplete_response`. No answer or attempted decomposition was retried, corrected, or replaced.
8. **Completed — emit the descriptive baseline artifacts.** The private machine-readable result
   and text-free public-safe summary/report bind cohort identity, cost, latency, response status,
   mechanical citation measures, limitations, every migration, H003 recovery, and all measurement-
   instrument failures. Generation latency reports the 36 observed full turns: 1,817.196 seconds
   total, 50.478-second mean, 47.928-second p50, 91.695-second p95, and 108.685-second maximum.
   Semantic fields remain explicitly pending rather than blocking publication.
9. **Completed — run the production-performance cohort.** The measured release passed the fixed
   identity and warm-process checks, then attempted exactly 33 fresh, sequential Essential/Complete/
   RAG first turns with empty history, no retry or replacement, and a minimum 12-second start
   interval. Twenty-nine completions entered the latency sample; four request failures remained in
   the all-attempt denominator; instrumentation failures were zero. Server p50/p95 were
   54.393/113.801 seconds, and estimated spend was `$4.90594694`.
10. **Completed — fill the evidence-backed production claim.** The text-free public report supports
    the exact 33-attempt denominator, 29-success latency denominator, 12.1212% request-failure rate,
    zero instrumentation failures, and observed cost. Publish the result as one warm cohort rather
    than an SLA or generalized production guarantee.
11. **Completed historically — preserve the unpromoted V27 compact experiment.** Its offline
    equivalence and serialization work remains useful negative/development evidence, but no paid
    comparison ran and it was never promoted. The old V26/V27 browser selector is removed. Both
    policies remain explicit development calls only; see `docs/history/designs/latency_optimization.md`.
12. **Completed historically — make `application-compiled-v1` the built-in RAG default.**
    Local planning and BM25 produce at most three bounded immutable cards. Essential renders them
    directly with zero provider calls. Professional, Pretty Pink Princess, and Baleful Black Baron
    each get one no-retry low-reasoning Sol selection call over card placeholders and typed
    mode-bound cue IDs; application code owns every displayed word and citation, and failures fall
    back to direct evidence. Runtime identity is now
    version 3. Frozen V26 and production-performance v1 remain unchanged. This design was then
    superseded because three 32-word cards and closed local cues overcorrected for control and hurt
    relevance and substance.
13. **Completed for narrow historical compatibility — run the generated-mode smoke.** After exact
    payload/provider authorization, one Professional, one Princess, and one Baron call all passed
    the closed cue contract with no retries in 8.357/6.839/5.162 seconds, using 6,292 tokens and
    `$0.060071250` estimated cost. This single question is not a performance cohort. Before making a
    speed, quality, or reliability claim, bind the exact
    questions, deployment/commit, mode mix, runtime identity, denominators, no-retry rule, and cost
    ceiling in a separately versioned cohort. Do not use the informal local experience as a latency
    result. It does not measure the later retrieval-authored policy.
14. **Completed historically for offline implementation — replace the cue selector with
    `retrieval-authored-v1`.** One shared hybrid query-embedding/retrieval pass now feeds a rich
    four-to-eight-unit dossier. Essential skips prose generation; the other three modes each make
    one no-retry low-reasoning/medium-verbosity Sol call that authors free prose and one to three
    follow-up questions. Local code maps validated support IDs to citations and falls back to
    Essential on failure. Runtime identity is version 4. Repository-wide Ruff, 1,189 Python tests
    with one intentional skip, both frontend suites, and the production frontend build pass
    offline. No live/provider test or measured latency or quality claim belongs to this
    implementation step.
15. **Completed for offline implementation — add the narrow character-conversation route as
    `retrieval-authored-v2`.** Princess and Baron social/personal turns are recognized locally
    before retrieval. `character-conversation-v1` sends only the question and character prompt to
    one compact, no-retry Sol call with a 12-second timeout, forbids manuscript claims and citations, requires manuscript-
    leading questions, and uses a deterministic in-character local fallback. Historical and
    manuscript turns retain the v1 hybrid/dossier path. The UI now exposes the active perspective,
    labels its disclosure Settings, and makes Custom state explicit without hiding its base mode.
    This implementation made no live/provider call and supports no post-change latency, quality,
    or reliability claim.
16. **Completed for offline implementation — generalize generated-mode conversation and add
    `retrieval-authored-v3`.** `character-conversation-v2` now derives eligibility, character
    instructions, and deterministic fallback copy from the generated-mode registry. Professional,
    Pretty Pink Princess, Baleful Black Baron, and the new Ruthless Red Realist therefore handle
    the same narrow social turns without retrieval; Essential remains excluded. Ruthless Red
    Realist uses the existing `ember_and_ink` appearance and a text-free realist-statecraft profile
    centered on calculation, power, leverage, incentives, tradeoffs, and institutional capacity.
    Its Machiavelli/Kissinger inspiration is high-level only: no outside work was ingested and no
    impersonation, imitation, quotation, or attributed doctrine is permitted. Schemas remain `/1`
    and the renderer remains `character-conversation-renderer-v1`. This step made no live/provider
    call and supports no post-change latency, quality, or reliability claim. Repository-wide Ruff,
    1,298 Python tests with one intentional skip, both frontend suites, and the production frontend
    build pass offline.
17. **Completed — close v3 as a timeout diagnostic.** Preserve all 37 one-attempt generation
    outcomes (30 authored, seven Essential fallbacks), 14 decomposition attempts, zero rubric or
    persona calls, and `$1.591521500` recorded spend. H014 was reconciled without replay; terminal
    closure made zero provider calls. Never resume this cohort as if it were a quality run.
18. **Completed for offline implementation — open `retrieval-authored-v4` and its adapter.** The
    product keeps Sol, strict `/1` Structured Outputs, the 1,800-token ceiling, the shared client,
    and zero retries. It raises the total provider boundary to 35 seconds and authoring cap to
    thirty seconds, and records granular text-free failure classes behind the unchanged generic
    reader fallback. The isolated adapter binds product commit `536acc8`, the validated cached
    embeddings, once-only H001–H010 prefix, automatic exact ambiguity reserve, 60-second
    decomposition timeout, and separate four-mode social suite.
19. **Completed and sealed — run v4.** Preserve all 37 once-only generation outcomes (34 generated
    and three delivered Essential fallbacks), repaired decomposition outcomes, rubric results,
    twelve separate social outcomes, exact usage, and final text-free report. Never replay or
    rewrite the cohort, and never use its fixed 1,800-token results as v5 evidence.
20. **Completed for offline implementation — open `retrieval-authored-v5`.** Reuse the existing
    `RouteTrait.BROAD_SYNTHESIS` in the existing `QuestionPlan.traits` instead of inventing a second classifier. Ordinary answers
    target 500-700 visible answer tokens with 1,800 tokens of API headroom; broad answers target
    900-1,100 with 2,400. The target is advisory, special dispositions may be shorter, and padding
    is forbidden. The input schema advances to `/2`; output schema `/1`, renderer v1, retrieval,
    validation, fallback, no-retry, and 35/8/30-second boundaries remain unchanged.
21. **Completed and sealed — preserve the limited latency smoke.** The three fixed non-gold
    Professional first turns produced 3/3 authored responses, zero fallbacks/retries,
    `$0.177749880` cost, and 19.772/21.967/26.105-second minimum/median/maximum wall time.
    Preserve every artifact and do not report p95, an SLA, quality, or a general latency claim.
22. **Implemented offline; awaiting new exact authorization — compare Standard with Fast.** Run
    the same three questions once per arm as six counterbalanced fresh turns. The paired median
    Fast/Standard generation-stage ratio must be at most 0.70 and Fast must win at least two of
    three pairs; the independent mechanical gate requires no ambiguity, fallback, validation
    failure, accounting failure, or tier mismatch. Live execution requires exact `$12.00`
    authorization. Report cost, but leave promotion `owner_pending` until the owner supplies an
    acceptable-cost threshold.
23. **Completed offline — repair present-time social routing and truthful waiting copy.** Advance
    the current social route to `character-conversation-v3`, accepting only anchored `now` and
    `right now` variants of the existing “How are you?” family while preserving historical,
    compound, and multiline rejections. Complete-answer waiting copy and progress stages shared by
    social and manuscript routes are route-neutral; manuscript-specific wording begins only at a
    retrieval-only stage. This change makes no provider call and creates no performance claim.
24. **Completed offline — answer direct product-help questions locally.** Add `product-help-v1`
    for a closed capability/how-to phrase set such as “What do you do?” across every reader mode.
    Exact-match the whole normalized question, then compare it with the closed phrase set using
    bounded nearest-phrase optimal-string-alignment distance. Permit one ordinary edit per token,
    same-letter scrambles, up to three total edits, and narrowly bounded spacing errors, while explicit collision guards preserve
    meaning-changing alternatives and appended context remains ineligible. This is typo recovery,
    not open-ended fuzzy intent routing. Return fixed product-truth copy before corpus loading or spend enforcement, with no
    provider call or sources; keep historical, manuscript, compound, multiline, and contextual
    near-misses grounded.
25. **Later, after deployment identity verification and fresh authorization — open
    production-performance v2.** Preserve v1's
    54.393/113.801-second p50/p95 and all four failures unchanged. A v2 report must state that it
    measures a different answer policy and must remain an observed cohort comparison unless the
    required repeat/noise protocol supports a stronger claim.
26. **Later — calibrate semantic scoring if it remains useful.** Hand-label the predeclared ten-item
    subset only after all 37 answers, all 37 canonical attempts, every usable decomposition, and the
    technical failures are preserved, measure judge and decomposition agreement, and publish a
    hash-bound scoring supplement. Judge failure selects manual/pending dimensions and never changes
    the original baseline. This is optional, lower-priority work and must not be represented as part
    of the completed descriptive baseline.

## Why this order

The gold set is the ruler. Improving the system before the ruler is frozen makes it impossible to
know whether later success reflects a better RAG or a test shaped by the system's known behavior.
Prospectively blinded drafting can reduce clerical work on a future benchmark, but this cohort does
not pretend that workflow occurred. Its defensible boundary is narrower: owner-authored questions,
no candidate exposure before lock, explicit retrospective assistance disclosure, and source-level
owner adjudication preserve the distinction between assistance and authority.

Retrieval is measured before generation so the result can distinguish “the index did not find the
evidence” from “the context builder or model did not use evidence that was found.” Citation,
faithfulness, and abstention then measure separate boundaries rather than collapsing every failure
into a subjective answer-quality score.

Production latency follows the frozen measurements because it must identify the same V26 RAG
policy and corpus boundary whose historical behavior was measured. The observability implementation
may live in a later release commit, so the production report binds both that deployed commit and
the unchanged policy/corpus identities. Timing an unidentified deployment or a new retrieval/prompt
cohort would produce an operational number about a different system.

The first production cohort identified its V26 answer-generation boundary as the site of all four
request failures. `application-compiled-v1` responded by moving all displayed prose into local
cards and cue catalogs, but that three-by-32-word boundary overcorrected: structural control came at
the cost of question relevance and substantive answers. `retrieval-authored-v1` deliberately
reversed that choice, and v3 preserves its historical/manuscript path. Archivist now owns
retrieval, dossier construction, support-ID validation,
and citation mapping; the Sol model owns generated prose and useful length. This is another new
system, not a retroactive repair to V26 or to the cue-selector smoke. The narrow v2
Princess/Baron branch and the registry-generalized v3 route are likewise new systems rather than
v1 measurements. Deployment and production-
performance v2 may follow only after a fresh identity and authorization are fixed, and no
improvement claim precedes that evidence.

## Reader experience workstream

The visual and interpretive reader experience exists now; it is no longer a hypothetical second
phase. Frozen V26 has a descriptive neutral baseline, but the current retrieval-authored policy
and its prose modes have no paid comparative evaluation.

Current contract:

- A new reader can understand the one-manuscript scope without opening a modal. The public reader
  additionally offers one skippable first-visit orientation, a permanent replay control, and a
  deferred explanation when Sources first become available. The tour is explanatory only and
  cannot submit a question or change answer, mode, or Settings state.
- Professional is the new-reader default.
- Essential is the direct, evidence-first product path; frozen V26 Essential remains the evaluated
  baseline.
- Only Professional, Essential, Pretty Pink Princess, Baleful Black Baron, and Ruthless Red
  Realist are selectable.
- Essential is direct cited evidence with no prose-generation call in current RAG; it still uses
  the shared query-embedding provider call. Essential plus Full Context is rejected.
- The other four modes author free prose over the same rich dossier and end with one to three
  in-character follow-up questions. They retain one strict no-retry Sol call. Ordinary questions
  target 500-700 visible answer tokens with a 1,800-token API ceiling; `BROAD_SYNTHESIS` questions
  target 900-1,100 with a 2,400-token ceiling. The targets are advisory and never justify padding.
  The shared provider boundary is 35 seconds: embedding is capped at eight seconds and
  authoring at thirty. A failed call falls back to direct evidence without retry; text-free
  diagnostics distinguish timeout, transport, provider exception/refusal, structured-output
  rejection, and local validation while reader copy remains generic.
- Narrow social questions in every registered generated mode bypass retrieval and use one compact
  character call with deterministic in-character local fallback; they contain no manuscript claims
  or citations and end by leading the user back to the book. Essential is excluded, and future
  generated modes inherit the route through registration rather than another hard-coded mode list.
- Ruthless Red Realist uses Ember & Ink and emphasizes cold-blooded calculation, power, leverage,
  incentives, tradeoffs, and statecraft without impersonating Machiavelli or Henry Kissinger or
  using either as a source of historical facts.
- **Fey Fir-Green Folklorist** is an approved name for a possible future persona. It is dormant:
  it has no registered mode contract, generated behavior, selectable control, or evaluation item.
- Local code maps valid support IDs to citations, but does not claim to prove semantic entailment.
- The input displays its active Perspective; its disclosure is Settings. Every selected-mode label
  in the header, composer, Settings, and turn provenance opens the same chooser, but changes apply
  only to future answers and never rewrite an existing turn. Fine-grained lens, voice, worldview,
  and appearance overrides remain Advanced controls and label the active mode exactly Custom while
  disclosing the base preset and whether only appearance changed.
- Complete answer is the recommended default.
- Progressive response is experimental. It may show locally compiled direct evidence in Essential;
  generated prose remains terminal because support-ID validation is structural rather than a
  semantic proof. It is not chain-of-thought and does not promise lower total latency.
- Full book is a separately versioned, high-cost evidence-scope experiment and remains disabled on
  the public deployment unless the owner deliberately enables its additional safety and budget
  controls.

Until the baseline is complete, work in this stream should be limited to independently motivated
usability, accessibility, privacy, and correctness fixes. A later perspective-mode study must ask
the same questions of multiple modes while holding retrieved evidence fixed and applying the same
grounding and citation checks to every answer.

## Deferred work

Deferred means valuable but not on the critical path to the first defensible measurement.

| Deferred item | Why revisit it | Entry condition |
|---|---|---|
| **Index Assistant Mode** | The original back-of-book indexing idea remains useful, but its exact-match ranking defect needs a separate gold set and metric. | The Answer Mode descriptive baseline is complete; write an Index-specific contract before resuming this work. |
| **Multi-corpus Archivist** | A second public-domain Virginia history could test corpus identity, isolation, and transferability without exposing *Cradle*. | Preserve byte-identical *Cradle* chunk IDs and retrieval behavior first; require fail-closed exposure policy and corpus-local absence messages. |
| **Additional edition locator profiles** | Paperback, hardcover, and ebook locators would let readers use the edition they own. | The owner supplies edition-specific pagination; each profile binds to its own source hash. |
| **Precision@k as a public metric** | It is useful only when non-relevant labels are genuinely exhaustive. | Amend the contract before results and complete owner-verified exhaustive relevance judgments; otherwise report Recall@k and context recall. |
| **Learned reranking or new retrieval tuning** | It may improve ordering, and the first baseline now documents low gold-location retrieval coverage, but its held-out questions cannot become tuning data. | Diagnose the retrieval-specific defect and build a fresh development set before opening a new comparison cohort. |
| **Durable saved conversations** | It would improve return visits but adds storage and privacy obligations. | Define retention, deletion, consent, and public abuse boundaries first. |

## Resume-claim release criteria

The numerical retrieval and production bullets are now publishable because their applicable gates
have closed. The following remain permanent publication conditions; the faithfulness condition
applies only if a later claim reports faithfulness:

- the evaluated commit, deployed commit, corpus manifest, index, model/configuration, and gold-set
  hashes identify one frozen candidate;
- the owner-designed, owner-adjudicated held-out gold set—with historical drafting assistance
  disclosed under provenance v4—passes schema,
  leakage, privacy, location, and provenance validation;
- the committed retrieval runner reproduces vector-only and hybrid results from one command;
- every reported metric states its denominator; the first descriptive baseline explicitly states
  that generator spread is not yet measured, and every later comparative claim reports it;
- the dense-vs-hybrid comparison uses the predeclared metric rather than a favorable metric chosen
  after results;
- faithfulness dimensions use either an owner-ratified qualifying judge or the declared
  manual/pending fallback;
- the production report covers exactly 33 attempted answerable first turns with no retry or
  replacement; states the valid-success denominator for p50/p95, the all-attempt error rate,
  instrumentation failures, recorded and conservative cost accounting, unavailable-usage attempts,
  the bound request-cost ceiling, and cold/warm handling; and
- public artifacts contain no manuscript text, held-out question text, private prompts,
  credentials, or raw user conversations.

The retrieval evidence supports this form:

> Published a 37-question retrieval benchmark with owner-authored questions and source-level
> owner-adjudicated annotations, measuring Recall@5 and context recall; dense/BM25
> reciprocal-rank fusion increased macro Recall@5 from 24.71% to 25.97% (+1.26 percentage points)
> versus vector-only retrieval.

> Deployed on Render with privacy-safe request tracing, per-stage latency, and token/cost
> telemetry; in a predeclared 33-request warm production cohort, observed 54.393-second p50 and
> 113.801-second p95 end-to-end server latency across 29 successful completions, with four request
> failures (12.1212%), zero instrumentation failures, and `$4.90594694` estimated API cost.

The production form is an observed cohort result rather than an SLA, uptime study, load test, or
guarantee. It states that p50/p95 cover 29 valid successful completions in 33 attempts while the
12.1212% failure rate uses all 33 attempts; the four failures were not replaced.

Use “improved” only where the frozen comparison actually improved, retain every denominator, and
link each claim to the same reproducible artifacts.

## Publication sequence

1. **Answer Mode post:** the public product, the context-window design, the held-out benchmark,
   dense-vs-hybrid result, citation/faithfulness findings, production latency, failures, and privacy
   boundary.
2. **Index Mode post:** only after its separate measurement and repair.
3. **Perspective-mode essay:** a paired demonstration of how framing changes interpretation while
   evidence and factual checks remain fixed.

The first post is not “I built a RAG.” Its defensible story is “I built one, learned why attractive
answers were not enough, and constructed a measurement and privacy boundary capable of showing
where it succeeds and fails.”
