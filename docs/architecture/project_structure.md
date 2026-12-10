# Finding your way around Archivist

> **Purpose and status:** Maintained architecture reference for the checked-out code.
> See the [documentation index](../README.md) to distinguish current guidance from historical evidence.

Use this page to find code by responsibility. For execution order, start with the
[question's round trip](system_overview.md#follow-one-submitted-question). The directory tree
describes this checkout; it does not identify the code or corpus running in production.

## The directory map

```text
archivist/
├── .agents/skills/            Archivist-specific agent workflows; see the skill map below
│   ├── archivist-answer-investigation/SKILL.md
│   ├── archivist-change-verification/SKILL.md
│   └── archivist-deployment/SKILL.md
├── frontend/                  Browser application and JavaScript tooling
│   ├── src/
│   │   ├── main.tsx           Browser entry point; mounts React and loads styles
│   │   ├── App.tsx            Startup configuration, readiness, and screen selection
│   │   ├── api/               HTTP communication
│   │   │   ├── client.ts     Requests, response types, and progressive protocol checks
│   │   │   └── ndjson.ts     Decode streamed JSON messages
│   │   ├── conversation/      The reader's conversation feature
│   │   │   ├── ConversationScreen.tsx  Assemble the page and connect its behavior
│   │   │   ├── components/    Composer, settings, turns, and conversation controls
│   │   │   ├── behavior/      State, question workflow, history, and delivery preferences
│   │   │   ├── openingQuestions.json  Starter-question content
│   │   │   └── conversation.css       Conversation layout and appearance
│   │   ├── modes/             Reader mode choices, option controls, and labels
│   │   ├── appearance/        Theme choices and shared styles
│   │   ├── costs/             Cost buttons, dialogs, formatting, and summary state
│   │   ├── sources/           Citation text, source cards, and source navigation
│   │   ├── shared/            Notices, waiting messages, and error text
│   │   ├── archive-tools/     Earlier archive tools; not mounted by today's App
│   │   ├── onboarding/        Tour component, state, and styles
│   │   └── assets/            Static images
│   ├── tests/                Browser-independent frontend checks
│   └── package.json          Frontend dependencies and commands
├── backend/                   Python application and Python tooling
│   ├── src/archivist/         Importable application package
│   │   ├── api/               HTTP schemas/routes and public exposure protections
│   │   ├── services/          Project operations and answering coordination
│   │   ├── answering/         Answer strategies, evidence contracts, and rendering
│   │   ├── retrieval/         Passage search, ranking, context selection, query plans
│   │   ├── documents/         Importing/chunking, document metadata, edition locators
│   │   ├── data_access/       Archive files and names, prepared passages, usage ledger
│   │   ├── modes/             Reader modes and their prompt resources
│   │   ├── config/            Startup profile, model settings, checkout paths
│   │   ├── cli/               Existing command-line entry modules
│   │   └── evaluation/        Benchmarks, gold validation, scoring, historical harnesses
│   ├── tests/                Python tests, using synthetic inputs where needed
│   ├── scripts/              Preparation, validation, bundling, evaluation commands
│   ├── pyproject.toml         Python dependencies and pytest/Ruff configuration
│   ├── uv.lock               Exact Python dependency resolution
│   └── requirements-web.txt  Existing alternative web dependency list
├── docs/
│   ├── README.md              Documentation entry point and status labels
│   ├── guides/                Current setup and operating instructions
│   ├── architecture/          Maintained explanations and this project map
│   ├── designs/               Pending proposals and optional future workflows
│   ├── history/               Briefs, old designs, journal, and historical context
│   └── evidence/              Preserved result artifacts
├── fixtures/                  Tracked identifiers, contracts, and test/evaluation inputs
├── README.MD                  Setup and overview
├── AGENTS.md                  Standing development rules
├── ROADMAP.md                 Workstreams and their status
├── DEFECTS.md                 Defect and contract-event history
├── EVAL_CONTRACT.md            Evaluation rules
├── render.yaml                Deployment recipe
└── .vscode/settings.json       Project-scoped Explorer and Python discovery settings
```

Private/local directories such as `manuscript/`, `old_manuscript/`, `output/`, `chroma_db/`,
`projects/`, `runtime/`, and `tmp/` may also appear in your checkout. They have not been moved
into the source package. Source code describes operations; those directories contain the inputs,
indexes, and records those operations use. `.env` also remains at the repository root.

The VS Code settings hide generated dependency/cache/build folders from Explorer. They do not
delete them or affect execution. Open **the Archivist folder itself** in VS Code for those
project settings to apply. You can change `files.exclude` whenever you want to inspect a cache.

## Project skills and personal skills

Project skills live in `.agents/skills/` and belong in Git with Archivist. Each folder contains
one `SKILL.md`: a named, task-specific workflow that points to the project's maintained rules,
code, and operating guides. Open Archivist as Codex's working folder for repository skill
discovery; a session opened in a parent directory does not automatically scan every child
project. See [Codex's documented skill locations](https://developers.openai.com/codex/skills#where-to-save-skills).

| Project skill | When it helps |
| --- | --- |
| [archivist-answer-investigation](../../.agents/skills/archivist-answer-investigation/SKILL.md) | Explain an incorrect or incomplete answer by following the actual request, evidence, and presentation. |
| [archivist-change-verification](../../.agents/skills/archivist-change-verification/SKILL.md) | Review a change for commit readiness or verify a significant migration. |
| [archivist-deployment](../../.agents/skills/archivist-deployment/SKILL.md) | Prepare or diagnose a Render release and perform operations already authorized by the owner. |

Personal skills live outside this checkout. The owner's existing installation uses
`~/.codex/skills/`; its reusable skills remain there:

- `codebase-coach`, `guided-change`, and `project-interview-practice` support learning across projects.
- `file-introductions` and `documentation-maintainer` provide general writing/maintenance workflows.
- `rag-investigator` and `archive-source-survey` provide methods reusable in other archive projects.

The project skills have distinct names and work without that personal installation. They add
Archivist-specific paths and checks rather than copying the personal skills. Keep standing rules
in [AGENTS.md](../../AGENTS.md), task procedures in skills, and detailed explanations in the
existing guides. For example, the [file-introduction convention](../guides/file_introductions.md)
already belongs to the repository even when the personal `file-introductions` skill is absent.

## Why both backend and src?

`backend/` is the Python project's boundary. It contains source code, but also tests, scripts,
and dependency configuration. `backend/src/` contains application code only. The next directory,
`archivist/`, gives that code an unambiguous Python package name:

```python
from archivist.services.web_project import answer_project_question_result
from archivist.retrieval.retrieval import retrieve_from_collection
```

`backend` tells you which part of the repository you are in; `src` tells you what kind of files
you are looking at; `archivist` names the application for Python's import system. These are three
different jobs. Empty `__init__.py` files mark packages without running application setup.

## A task-to-file map

Start with the job you want to understand, then open its file. A folder tree tells you where
things live; this lookup explains why you would go there. Backend paths below are relative to
`backend/src/archivist/`.

### Browser: displaying and managing a conversation

| What you want to find | Start here |
| --- | --- |
| Startup configuration, readiness, and screen selection | [App.tsx](../../frontend/src/App.tsx) |
| The page's submit handler and component assembly | [conversation/ConversationScreen.tsx](../../frontend/src/conversation/ConversationScreen.tsx) |
| The question field and submit button | [conversation/components/ConversationComposer.tsx](../../frontend/src/conversation/components/ConversationComposer.tsx) |
| Pending turns, requests, retries, and returned answers | [conversation/behavior/useConversation.ts](../../frontend/src/conversation/behavior/useConversation.ts) |
| Browser turn records, history preparation, and identifiers | [conversation/behavior/conversationData.ts](../../frontend/src/conversation/behavior/conversationData.ts) |
| Future-answer choices and their controls | [conversation/behavior/useAnswerSettings.ts](../../frontend/src/conversation/behavior/useAnswerSettings.ts), [conversation/components/ConversationSettingsPanel.tsx](../../frontend/src/conversation/components/ConversationSettingsPanel.tsx) |
| The request URL, JSON body, and response types | [api/client.ts](../../frontend/src/api/client.ts) |
| Decoding progressive network messages | [api/ndjson.ts](../../frontend/src/api/ndjson.ts) |
| Saved delivery preference and elapsed-time labels | [conversation/behavior/answerDelivery.ts](../../frontend/src/conversation/behavior/answerDelivery.ts) |
| An answer and its citation/source components | [conversation/components/ConversationTurnCard.tsx](../../frontend/src/conversation/components/ConversationTurnCard.tsx), [sources/](../../frontend/src/sources/) |
| Tour state, replay, and the first-source tip | [onboarding/useOnboarding.ts](../../frontend/src/onboarding/useOnboarding.ts) |

The [frontend component guide](frontend_components.md) explains React components, props, and
hooks in more detail. A component draws part of the screen; a hook groups state and the operations
that update it. Neither is a separate server.

### HTTP: receiving and returning data

| What you want to find | Start here |
| --- | --- |
| Server startup and development/public selection | [api/web_api.py](../../backend/src/archivist/api/web_api.py), [config/exposure_profile.py](../../backend/src/archivist/config/exposure_profile.py) |
| Accepted fields, types, defaults, and validation | [api/request_models.py](../../backend/src/archivist/api/request_models.py) |
| Development URLs and their runtime checks | [api/development_routes.py](../../backend/src/archivist/api/development_routes.py) |
| Public URLs, limits, spend gates, and release checks | [api/public_routes.py](../../backend/src/archivist/api/public_routes.py) |
| Shared answer-option checks and metadata | [api/answer_options.py](../../backend/src/archivist/api/answer_options.py) |
| Progress messages and worker/stream cleanup | [api/progressive_delivery.py](../../backend/src/archivist/api/progressive_delivery.py) |
| Full development sources versus restricted public excerpts | [api/development_sources.py](../../backend/src/archivist/api/development_sources.py), [api/public_sources.py](../../backend/src/archivist/api/public_sources.py) |

### Python: answering and working with archive material

| What you want to find | Start here |
| --- | --- |
| Which answer path runs, and with what configuration | [services/web_project.py](../../backend/src/archivist/services/web_project.py): `answer_project_question_result` |
| Passage/manifest loading and corpus integrity preparation | [services/answer_materials.py](../../backend/src/archivist/services/answer_materials.py) |
| Bounded history and interpreting a follow-up | [services/conversation_context.py](../../backend/src/archivist/services/conversation_context.py) |
| The current built-in RAG answer workflow | [answering/retrieved_answer_workflow.py](../../backend/src/archivist/answering/retrieved_answer_workflow.py): `run_retrieved_answer` |
| Shared passage search, ranking, and context selection | [retrieval/retrieval.py](../../backend/src/archivist/retrieval/retrieval.py) |
| Selected evidence and locally resolved follow-ups | [answering/evidence_dossier.py](../../backend/src/archivist/answering/evidence_dossier.py) |
| Model-call, validation-outcome, and fallback reporting | [answering/answer_run_details.py](../../backend/src/archivist/answering/answer_run_details.py) |
| Archive file paths and JSON reading/writing | [data_access/archive_files.py](../../backend/src/archivist/data_access/archive_files.py) |
| Archive folder and database collection names | [data_access/archive_names.py](../../backend/src/archivist/data_access/archive_names.py) |
| Loading, saving, and listing archive descriptions | [services/archive_details.py](../../backend/src/archivist/services/archive_details.py) |
| Recognize and order numbered chapters in document metadata | [documents/chapter_inventory.py](../../backend/src/archivist/documents/chapter_inventory.py) |
| Verify stored contents against imported documents | [documents/book_outline.py](../../backend/src/archivist/documents/book_outline.py), loaded by [services/answer_materials.py](../../backend/src/archivist/services/answer_materials.py) |
| Answer a chapter-count question from the verified outline without a model | [answering/manuscript_structure.py](../../backend/src/archivist/answering/manuscript_structure.py), coordinated by [services/web_project.py](../../backend/src/archivist/services/web_project.py); [walkthrough](system_overview.md#chapter-count-branch) |
| Give the answer writer structural evidence and release its reference | [answering/book_structure_context.py](../../backend/src/archivist/answering/book_structure_context.py), [api/structure_sources.py](../../backend/src/archivist/api/structure_sources.py) |
| Existing local/development upload and document preparation | [services/archive_setup.py](../../backend/src/archivist/services/archive_setup.py), [documents/importers.py](../../backend/src/archivist/documents/importers.py) |
| Embedding prepared passages into a search index | [services/search_indexing.py](../../backend/src/archivist/services/search_indexing.py) |
| Ordinary and semantic-only archive search entry points | [services/archive_search.py](../../backend/src/archivist/services/archive_search.py) |
| Earlier tools for a book's index of names/topics | [services/book_index.py](../../backend/src/archivist/services/book_index.py) |
| Recording usage and enforcing cost limits | [data_access/costs.py](../../backend/src/archivist/data_access/costs.py), [cost-tracking guide](cost_tracking.md) |

## How the responsibilities fit together

### Receiving requests and delivering answers

The HTTP layer is where the browser's request enters the server. Request models check field
shapes and defaults; routes apply runtime policy, invoke the service, and prepare the response.
`web_api.py` assembles the app. It is not where every route's work happens.

Development and public routes have different permissions and source-disclosure rules. Development
source formatting includes full passage records and neighboring display groups. Public formatting
restricts excerpts and attaches edition-qualified locations. Both happen after the answer workflow;
source presentation does not choose the passages retrieved. See
[exposure profiles](system_overview.md#development-and-public-exposure) and
[answer delivery](answer_delivery.md).

### Coordinating work versus doing one operation

`services/web_project.py` is a coordinator: it supplies configured paths and client factories,
chooses when to check a corpus, and selects a resolver and answer strategy. Its smaller service
entry points delegate archive operations to their named modules. A short delegate can be useful
when it keeps configuration in one place and gives callers a stable entry point.

The modules underneath have narrower jobs. `data_access/archive_files.py` reads or writes supplied
JSON; `services/archive_details.py` knows that saving an archive description also updates its
timestamp. A **manifest** is that descriptive record: names, sources, counts, settings, and status.
The naming module performs no file or database access. Only the exact ID `current` selects the
`manuscript` collection. `County Records` originally selects `archivist_county_records`; after a
successful custom rebuild its manifest's `search_collection` selects the completed replacement.
`active_collection_name` performs this lookup; `collection_name` remains the pure naming helper.
Here, `project_id`
means archive material, not the software repository.

The service often passes a **callback**: a function another module may call when it needs it.
For example, `openai_client=openai_client` passes the factory itself; `openai_client()` would
create the client immediately. Supplying dependencies this way keeps operation order explicit
and lets tests substitute fake clients or clocks. The extracted service modules do not import
`web_project` back into themselves.

### Preparing material versus writing the answer

`services/answer_materials.py` loads passages and corpus records, gathers file fingerprints, and
calls the shared integrity checker. It returns an `AnswerMaterials` **dataclass**, a Python record
with named fields such as `chunks` and `integrity`. The record can contain a failed check;
constructing the record does not certify success. The coordinator chooses when preparation runs.

The question path passes a missing manifest to the checker as `None`; standalone readiness instead
raises `FileNotFoundError`. The current retrieved workflow rejects failed integrity before creating
a provider client. These are distinct caller responsibilities, not interchangeable checks.

`services/conversation_context.py` prepares bounded history and helps interpret a follow-up.
`answering/retrieved_answer_workflow.py` then carries out the selected RAG workflow: retrieve,
assemble evidence, return excerpts or author prose, and handle fallbacks. Shared search algorithms
remain in `retrieval/`. Reporting helpers in `answer_run_details.py` describe the outcome supplied
to them; recording a validation result does not validate historical claims.

### Two meanings of index

A **search index** stores numerical representations of passages so a question can find related
material. `search_indexing.py` builds it; retrieval searches it. Preparing an archive's documents
is an earlier operation, separate from embedding them.

For custom archives, indexing writes a uniquely named replacement collection, checks all expected
passage IDs, and then publishes its name in `manifest.json` using a same-directory temporary file
and atomic replacement. Readers see the old or new complete manifest, never a half-written one.
Provider, storage, or publication failure leaves the active index and readiness record intact;
cleanup targets only the unpublished build. Older successful collections remain for existing readers
and manual rollback. Concurrent successful builds each publish a complete index; the last manifest
publication wins. There is no automatic old-collection cleanup yet, so repeated rebuilds use disk space.
Built-in `current` indexing and its separately governed corpus promotion keep their existing path.

Uploads reject case-insensitive, sanitized filename-stem collisions before ZIP extraction. Different
folders do not make two `chapter.md` files distinct because passage IDs derive from document names.
Rename conflicting sources before retrying. A separated book index has its own logical name and
passage IDs. Failed imports may leave uploaded files in an unpublished project folder; they are never
silently overwritten. Development embedding and book-index generation check the hard budget before
starting and at tracked provider calls, returning HTTP 402 when exhausted.

A **book index** is the alphabetical list of names/topics a reader finds at the back of a book.
`book_index.py` groups the earlier term-suggestion, lookup, and entry-drafting tools. Those tools
and the older `frontend/src/archive-tools/` screens are outside today's reader navigation. Their
existence does not provide public archive uploads or a measured Index Assistant product.

## Current code, compatibility names, and historical records

Read the [answer-path guide](system_overview.md#which-path-am-i-reading) before assuming a familiar
filename identifies the active policy. `web_project.py` now calls `run_retrieved_answer` by its
implementation name. Older records use the alias `_run_application_compiled_answer`; the
historical `application_compiled` request option remains unchanged. Renaming an internal call
is different from changing an API field or recorded policy identity.

`answering/rag_pipeline.py` contains the older evidence-planned workflow as well as result types
and integrity checks still shared with current code. It cannot be treated as wholly obsolete.
Service/API reexports with repository callers remain, including `web_project.source_payload`
and deadline constants used by the evaluation adapter. Unused reexports have been removed;
import their functions from the owning modules. Configured service delegates still perform
useful work and retain their entry points. Follow callers before changing an import boundary.

The [history index](../history/README.md#translating-old-source-references) translates old paths.
The [previous structure guide](../history/notes/project_structure_snapshot_2026-11-29.md) retains
the migration accounts and their verification results. Frozen evaluation source-path lists belong
to their original commits and intentionally retain historical paths.

## Imports and runtime locations

Use the [backend guide](../../backend/README.md) for current launch, test, and import commands.
Uvicorn's `--app-dir`, pytest configuration, and operational-script bootstraps expose `backend/src`
for their entry points. This remains a checkout-based uv project.

`config/paths.py` locates the repository root. Existing `ARCHIVIST_DATA_ROOT` overrides apply where
supported; private data has not become part of the Python source package. Source code and runtime
data have separate roles even when they sit in the same checkout.

Use the [documentation index](../README.md) for current guides, pending proposals, history, and
preserved evidence. New or substantially changed source modules follow the
[plain-language and technical introduction convention](../guides/file_introductions.md).
