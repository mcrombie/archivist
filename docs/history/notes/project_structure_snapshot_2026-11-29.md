> **Historical snapshot — 2026-11-29.** The detailed migration guide and its per-step verification accounts.
> Preserved before documentation consolidation. “Current,” “next,” and completed-check
> claims below belong to their original checkpoints, not a fresh production inspection.
> Original prose and command blocks are retained; relative Markdown links are rebased.
> Use the [current roadmap](../../../ROADMAP.md) and
> [current project map](../../architecture/project_structure.md) for navigation today.

# Finding your way around Archivist

> **Purpose and status:** Maintained architecture reference for the checked-out code.
> See the [documentation index](../../README.md) to distinguish current guidance from historical evidence.

The November 2026 layout groups existing files by responsibility. The algorithms, HTTP routes,
request fields, prompts, and reader interface are unchanged. Filenames such as `web_project.py`
and `rag_pipeline.py` remain recognizable as you continue tracing the program.

## The directory map

```text
archivist/
├── frontend/                  Browser application and JavaScript tooling
│   ├── src/
│   │   ├── main.tsx           Browser entry point; mounts React and loads styles
│   │   ├── App.tsx            Startup configuration, readiness, and screen selection
│   │   ├── api/client.ts      HTTP requests, response types, public/development paths
│   │   ├── chat/              Conversation, composer, turns, delivery, and chat styles
│   │   ├── modes/             Reader mode choices, option controls, and labels
│   │   ├── appearance/        Theme choices and shared styles
│   │   ├── costs/             Cost buttons, dialogs, formatting, and summary state
│   │   ├── sources/           Citation text, source cards, and source navigation
│   │   ├── shared/            Notices, waiting messages, and error text
│   │   ├── projects/          Earlier project tools; not mounted by today's App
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

A task-to-file map is a short lookup table: start with what you want to understand or change,
then find the first relevant file. It complements the directory tree.

Paths in the backend column start at `backend/src/archivist/`.

| What you are investigating | Start here | Why |
| --- | --- | --- |
| What happens when I submit a question? | `frontend/src/chat/QuestionMode.tsx`, then `chat/useConversation.ts` | The page's `submit` calls the hook's `askQuestionNow`, which calls `runTurn` |
| Where do future-answer choices and resets live? | `frontend/src/chat/useAnswerSettings.ts` | The custom hook groups perspective, facets, strategy, and delivery state |
| Where are tour replay and source-tip progress remembered? | `frontend/src/onboarding/useOnboarding.ts` | The hook groups orientation state and handlers; OnboardingTour displays the steps |
| Where is the question box? | `frontend/src/chat/ConversationComposer.tsx` | The controlled field passes input and submit callbacks to QuestionMode |
| Where are the Settings controls? | `frontend/src/chat/ConversationSettings.tsx` | The composer renders this panel with parent-owned values and callbacks |
| What displays an answer and its citations? | `frontend/src/chat/ConversationTurn.tsx` and `frontend/src/sources/` | A turn renderer composes answer text and source disclosures |
| What JSON and URL does the browser send? | `frontend/src/api/client.ts` | The request wrapper and public/development selection live here |
| Which fields may the browser send? | `api/request_models.py` | Separate development/public models define fields, defaults, and validation rules |
| Which URLs and tools does the server expose? | `api/development_routes.py` and `api/public_routes.py` | Separate handlers, preflight checks, and app factories define the two HTTP interfaces |
| Where does the server choose which interface to start? | `api/web_api.py` | The existing app entry point selects development or public exposure |
| Where do both route sets get their answer-option rules? | `api/answer_options.py` | Shared request predicates, feature flags, strategy checks, and mode metadata |
| How do progress updates reach the browser? | `api/progressive_delivery.py` | Stream ordered messages, retain workers after disconnects, and finish request-slot cleanup |
| Where are source labels and browser source records prepared? | `api/development_sources.py` and `api/public_sources.py` | Development responses include full passage text; public responses use their existing disclosure limits |
| What selects development versus public exposure? | `config/exposure_profile.py` | Server startup reads environment configuration |
| How does a project question become an answer? | `services/web_project.py` | `answer_project_question_result` coordinates project data and answer strategies |
| Where are answer passages and corpus identity records loaded and checked? | `services/answer_materials.py` | Load the material, gather trace hashes, and call the shared integrity checker |
| Where do the current RAG answer steps run? | `answering/retrieved_answer_workflow.py` | Retrieve passages, assemble evidence, return excerpts or author prose, and handle fallbacks |
| Where do the records of model calls, validation, and fallbacks come from? | `answering/answer_run_details.py` | Four reporting helpers describe supplied answer outcomes and their settings |
| How does an earlier question help explain a follow-up? | `services/conversation_context.py` | History limits, resolver input, and the existing local/provider-backed follow-up resolvers live here |
| Where are an archive's name, settings, source list, and counts assembled? | `services/archive_details.py` | Manifest loading/saving, the built-in manuscript description, and archive listing live here |
| How do uploaded documents become a prepared archive? | `services/archive_setup.py` | Save uploads, select an available identifier, import/chunk documents, and save the description |
| How do prepared passages become searchable vectors? | `services/search_indexing.py` | Filter passages, request embeddings in batches, store them, and record completion |
| Where are archive-specific searches connected to the retrieval core? | `services/archive_search.py` | Select the collection, prepare trace hashes, and delegate ordinary or semantic-only retrieval |
| Where are the tools for a book's index of names/topics? | `services/book_index.py` | Suggest terms, search an existing index, and coordinate drafting an entry |
| How is the Chroma collection named? | `data_access/archive_names.py` | `collection_name` maps the exact ID `current` to `manuscript`; other IDs use the existing normalized name |
| Where are archive file paths constructed? | `data_access/archive_files.py` | Path helpers receive the configured directory from the service |
| Where is archive JSON read or written? | `data_access/archive_files.py` | `read_json` and `write_json` handle the file format; higher-level decisions remain in the service |
| How is an answer planned and assembled? | `answering/rag_pipeline.py` | The shared RAG orchestration lives here |
| How are passages selected and ranked? | `retrieval/retrieval.py` | The shared retrieval implementation is here |
| How does the program decide whether evidence is sufficient? | `answering/evidence_policy.py` and `answering/answer_coverage.py` | These are runtime evidence rules, distinct from offline evaluation |
| How are documents imported and divided into chunks? | `documents/importers.py` and `documents/ingest.py` | Document processing is grouped together |
| How are prepared passages found and loaded? | `data_access/corpus.py` and `config/paths.py` | Data lookup is separate from ranking passages |
| How are costs recorded and limited? | `data_access/costs.py` | The existing SQLite-backed usage ledger and cost controls |
| Where do mode prompts live? | `modes/` | Prompt text stays beside its loading code |
| How is quality measured? | `evaluation/`, `backend/scripts/`, and `backend/tests/` | Evaluation libraries, runnable tools, and regression tests have distinct roles |

## Your Lesson 1 trace in the new layout

```text
frontend/src/chat/ConversationComposer.tsx
  form submission → onSubmit callback
    ↓
frontend/src/chat/QuestionMode.tsx
  submit
  ↓
frontend/src/chat/useConversation.ts
  askQuestionNow → runTurn
    ↓
frontend/src/api/client.ts
  askQuestion → JSON request over HTTP
    ↓
backend/src/archivist/api/development_routes.py or api/public_routes.py
  selected by web_api at startup → validate using api/request_models.py → dispatch
    ↓
backend/src/archivist/services/web_project.py
  answer_project_question_result
    → services/answer_materials.py loads/checks material and returns AnswerMaterials
    → coordinator resolves the question and selects an answer strategy
    ↓ for the current application-compiled RAG path
backend/src/archivist/answering/retrieved_answer_workflow.py
  run_retrieved_answer → shared retrieval → evidence → excerpts or authored prose
```

The development and public HTTP boundaries remain separate. Development can address
`/api/projects/{project_id}/question`; the public app exposes `/api/projects/current/question` for the configured
corpus and enforces its narrower request model and server-owned limits. Browser request options
do not switch which server app was created. This describes the checked-out code; production must
be inspected separately to establish which commit and configuration are deployed.

## Scope and compatibility

The initial migration moved whole modules. A subsequent component extraction gave the existing
React components individual files: `App.tsx` now owns startup, and `chat/QuestionMode.tsx`
coordinates the conversation page. Its request lifecycle and conversation state live in
`chat/useConversation.ts`, answer settings in `chat/useAnswerSettings.ts`, and tour/source-tip
state in `onboarding/useOnboarding.ts`. `ConversationComposer.tsx` owns the question form and
delegates Settings presentation to `ConversationSettings.tsx`.
The [frontend component guide](../../architecture/frontend_components.md)
explains the parent/child and hook relationships. On the backend, `data_access/archive_files.py`
owns file paths and JSON I/O, while `data_access/archive_names.py` owns folder and collection
naming. `services/archive_details.py` owns manifest loading/saving, the built-in manuscript's
description, and archive listing. `services/archive_setup.py` owns upload handling and the
document-preparation workflow. `services/conversation_context.py` owns history preparation and
follow-up resolution. `services/search_indexing.py` owns embedding coordination, and
`services/archive_search.py` owns the archive retrieval entry points. `services/book_index.py`
groups the earlier development tools for a book's names/topics index. `web_project.py` retains
startup configuration, client factories, the configured chunk loader, check placement, and
resolver/strategy selection. `services/answer_materials.py` coordinates loading and checking
the answer material. `answering/retrieved_answer_workflow.py` runs the current RAG answer steps.
The service's existing entry points delegate to the
responsible modules with the required configuration or callbacks.
`answering/answer_run_details.py` builds the existing generation-report dictionaries; the service
keeps its original reporting names through direct imports and still chooses the answer workflow.
`api/development_sources.py` owns development source labels and payloads. The API imports its
builder directly; earlier service helper names remain available through compatibility imports.
`api/request_models.py` owns incoming field definitions and validators;
`api/progressive_delivery.py` owns progressive response framing and worker/stream cleanup.
Their earlier `web_api` entry points remain available through direct imports. Registration,
checks, and dispatch live in `development_routes.py` and `public_routes.py`, with shared
answer-option rules in `answer_options.py`. Exposure selection remains in `web_api.py`.

## Reading and saving archive data

`data_access` means **code that reads or saves information**. This is a source-code package, not
the directory holding the private documents or databases. The clearer filenames identify the work:

```text
data_access/
├── archive_files.py   Find archive files and read/write JSON
├── archive_names.py   Form folder names and database collection names
├── corpus.py          Load prepared passages and locate their accompanying records
├── costs.py           Record usage/spending and enforce cost limits
└── __init__.py        Python package marker
```

The service decides **which operations an archive needs and in what order**. For example,
`write_json` saves supplied data; `save_manifest` first updates its timestamp and then writes it.
Likewise, `answer_project_question_result` coordinates answering rather than merely validating
or formatting a response. HTTP routes in the development/public modules use the field definitions and validators
in `api/request_models.py`; their runtime preflight checks remain in the route module.

The older parameter name `project_id` still identifies a collection of archive material; it does
not refer to this software repository. Existing API fields, function names, and on-disk paths keep
that terminology for compatibility. These source-file names do not enable a new archive feature.

| Responsibility | Owner |
| --- | --- |
| Normalize folder names and choose database collection names | `data_access/archive_names.py`: `slugify`, `collection_name` |
| Construct archive, manifest, chunks, existing-index, and source paths | `data_access/archive_files.py`: five path helpers |
| Read/write UTF-8 JSON | `data_access/archive_files.py`: `read_json`, `write_json` |
| Load `.env` and resolve `ARCHIVIST_DATA_ROOT` for this service | Existing startup code in `services/web_project.py` |
| Load/save archive descriptions, assemble the built-in description, and list archives | `services/archive_details.py`, through the existing service entry points |
| Save uploads, select an available archive ID, and prepare documents/passages | `services/archive_setup.py`, through the existing service entry points |
| Build searchable vectors from prepared passages | `services/search_indexing.py`, through the configured service entry point |
| Connect archive searches to the shared retrieval core | `services/archive_search.py`, through the configured service entry points |
| Suggest book-index terms, consult an existing index, and draft entries | `services/book_index.py`, through the existing service entry points |
| Load answer material and coordinate its identity check | `services/answer_materials.py`, using paths and callbacks from the service |
| Choose when to check material and which answer strategy to run | `services/web_project.py` |

The service keeps its existing function names and signatures. For example:

```python
# Existing callers can still ask the service for a configured project path:
web_project.manifest_path("County Records")

# The service delegates to the file-access function with its configured directory:
archive_files.manifest_path("County Records", projects_dir=PROJECTS_DIR)
```

The file-access module receives that directory explicitly instead of reading environment settings
again or importing the service. It uses the shared `slugify` rule from `archive_names` to name folders.
Database collection naming uses that same rule in the naming module, so its behavior cannot drift
into a second copy. Path construction creates no directories; `write_json` creates missing parents
when it writes. The naming module does no file or database I/O.

Only the exact ID `current` selects the `manuscript` collection; `County Records` selects
`archivist_county_records`. The built-in project's chunks still come from the configured legacy
`output/chunks.json` location. `read_json` returns its supplied default for a missing file and
raises on malformed JSON; it accepts valid JSON values without validating a project schema.

The 22 synthetic checks now live in `backend/tests/test_archive_data_access.py`. They retain their
original assertions and exercise naming, configured paths, missing/damaged files, Unicode writes,
manifest operations, and built-in versus project chunk locations without opening Chroma or
contacting a provider.

## Archive descriptions and service entry points

A **manifest** is an archive's descriptive record: its name, settings, source files, counts,
and indexing status. [archive_details.py](../../../backend/src/archivist/services/archive_details.py)
keeps four related operations together: `load_manifest`, `save_manifest`,
`current_project_manifest`, and `list_projects`.

```text
services/
├── archive_setup.py          Prepare a new archive from supplied documents
├── archive_details.py        Read, update, and list archive descriptions
├── conversation_context.py   Interpret follow-ups using bounded recent history
└── web_project.py            Supply configuration and coordinate the selected workflow
```

This is a different responsibility from file access. `archive_files.write_json` saves supplied
data. `archive_details.save_manifest` first updates the archive record's timestamp, then uses
that shared writer. The built-in description is assembled from existing passage/source files
and the search-index count; ordinary archive descriptions are read from saved manifests.

Existing API and internal callers still use `web_project.load_manifest`, `save_manifest`,
`current_project_manifest`, and `list_projects`. Those small entry points pass configured paths
and **callbacks**, meaning functions supplied for the new module to call when needed. For
example, they pass `utc_now` rather than calling it early. This keeps startup configuration in
one place, preserves operation timing, and lets tests substitute a clock or database count.
The dependency goes from `web_project` to `archive_details`; the new module does not import
the larger service back into itself.

The existing rules are unchanged: only the exact ID `current` selects the built-in description;
saving updates the supplied dictionary in place; listing puts the built-in archive first and
then reads saved manifests in path order, skipping malformed JSON. Encoding and filesystem
errors still propagate. These are existing local/development archive operations; moving them
does not expose them on the public API or introduce a new upload feature.

Nine additional synthetic checks in `backend/tests/test_archive_details.py` passed before and
after extraction, alongside the 22 data-access checks. They cover description fields, source
filtering/counts, configured directories, list ordering, missing files, and error behavior with
temporary files and a substituted database count.

## Preparing an archive from documents

[archive_setup.py](../../../backend/src/archivist/services/archive_setup.py) owns the existing
local/development archive-creation workflow. `build_project` chooses an available ID, saves
the supplied files, imports their text, prepares passages, and saves a manifest. It delegates
document parsing and chunking to `documents/importers.py`, and paths/JSON writing to
`data_access/archive_files.py`. Those shared implementations have not been duplicated.

The other five functions keep the supporting work together: `copy_upload_to_source`,
`safe_filename`, `unique_project_id`, `is_index_document_name`, and `is_index_document`.
Here, an **index document** means a book's index of names/topics. Detecting or separating that
text is different from creating the vector search index used to answer questions. Archive
setup leaves `embedded` false; embedding is still a separate service operation.

```text
Development API: create_project
  → web_project.build_project       Supply configuration and existing callbacks
  → archive_setup.build_project     Save files and prepare passages
  → web_project.save_manifest
  → archive_details.save_manifest   Update the timestamp and save the description
```

The setup module receives `projects_dir`, `utc_now`, and `save_manifest` explicitly. It does
not import `web_project`, load the environment, or construct provider/database clients.
The six existing service entry points retain their names and signatures. API routes and
public exposure remain unchanged; this extraction adds no public upload feature.

Thirty synthetic checks in `backend/tests/test_archive_setup.py` passed before and after the
move. They cover supported files, ZIP handling, filename/index detection, identifier collisions,
source/passages/manifest output, both index settings, configured roots, and import failures.
The tests deliberately retain the old behavior: ZIP member paths are flattened, later members
with the same filename overwrite earlier ones, and a failed import can leave partial files.
The move does not add cleanup, stricter upload rules, or a new chunking policy.

## Preparing and searching an archive's search index

The code uses **index** for two different things. A vector search index stores numerical
representations of passages so a question can find related material. A book index lists names
and topics for readers. Preparation and search of the vector index live in the two service
modules below. The separate book-index tools live in `services/book_index.py`; their prompt
remains in the shared prompt module.

| File | Responsibility |
| --- | --- |
| [search_indexing.py](../../../backend/src/archivist/services/search_indexing.py) | Embedding requests and error messages; filtering, batches, collection writes, and completion metadata |
| [archive_search.py](../../../backend/src/archivist/services/archive_search.py) | Collection selection, corpus trace hashes, and delegation to ordinary or semantic-only retrieval |
| `retrieval/retrieval.py` | Shared search algorithms, ranking, filtering, and context selection |
| `services/web_project.py` | Configuration, client factories, existing entry points, and built-in answer coordination |

The service's four entry points keep their signatures. For example, callers still use
`retrieve_project(project_id, query, n_results=5)`. The service supplies the configured paths and
functions required by the new module. This is **dependency injection**: the function receives
the things it needs instead of reaching back into the application to find them.

In the delegation call, `openai_client=openai_client` supplies the function itself as a named
argument. Writing `openai_client()` there would invoke it immediately and supply its result.

That timing matters. Empty archives still fail before clients are constructed, and a search that
cannot load its collection/passages still fails before creating an embedding client. Tests can
supply fake functions through the same service entry points. The new modules do not import
`web_project` or start the web application.

Indexing retains batches of 50, existing document exclusions, and the same completion fields.
The built-in `current` collection is reused; custom collections retain the existing deletion/
recreation behavior. A failure can leave earlier batches written, as before; the extraction does
not introduce a transaction or change when manifest fields are updated or saved. Embedding calls
still use the tracked usage wrapper and existing model configuration.

Ordinary archive retrieval preserves the selected collection, result count, passage order, and
available file hashes in its trace. Semantic-only retrieval continues to call the dedicated
shared semantic function, including when book-index entry generation requests it. The built-in
answer pipeline still performs its own preflight and calls the shared core directly; it has not
been rerouted through these archive wrappers.

Thirty-four synthetic tests cover batching boundaries, excluded/empty archives, collection
replacement, provider errors and causes, partial failures, configured paths, trace hashes,
result counts, and callback order. They passed against the original implementation and the
extracted modules, together with the existing retrieval/model/cost tests: 146 focused checks.
These tests use fake clients and invented passages; they do not rebuild a real search index.

## Preparing a book's index of names and topics

[book_index.py](../../../backend/src/archivist/services/book_index.py) groups three existing
operations from the earlier development interface:

| Function | What it does |
| --- | --- |
| `candidate_terms` | Count capitalized phrases in eligible passages and return suggested terms, ordered by frequency |
| `search_existing_index` | Find case-insensitive substring matches in a supplied book index, retaining their order and applying the result limit |
| `generate_index_entry` | Retrieve relevant passages, optionally consult the existing index, build the shared prompt, and request a draft entry |

The first two operations use local data. Entry generation first requests semantic search with
`n_results=5`, then uses the shared `finalize_index_context` function, which prioritizes exact
mentions of the term. The optional existing-index material is supplied as comparison context.
The response uses the same central generator settings and tracked `index_generation` operation.

```text
Development API
  → web_project.generate_index_entry       Supply archive/provider callbacks
  → book_index.generate_index_entry        Coordinate the entry workflow
      → semantic search and passage loading
      → shared context selection
      → optional existing-index lookup
      → shared prompt and tracked model request
```

The service's three entry points retain their names and signatures. They pass functions for
the workflow to call when needed, preserving the order of file access, retrieval, and provider
creation. The new module does not import the service back into itself. Matching algorithms,
prompt text, and the separate CLI implementation stay with their existing owners.

Term suggestions remain a capitalization/counting heuristic, not an assessment of historical
importance. Moving this code does not improve entry quality or bring Index Assistant Mode into
the current reader interface. Twenty synthetic cases check matching, filtering, limits, tie
ordering, prompt inputs, optional comparison material, operation order, failures, and spending
stops. They pass before and after the move with fake provider responses.

## Loading and checking answer material

[answer_materials.py](../../../backend/src/archivist/services/answer_materials.py) prepares the
material that an answer workflow receives. It opens the selected search collection, loads the
prepared passages, reads the corpus manifest (the record describing the material's identity),
and calls the existing integrity checker. File hashes record which bytes were read.

The result is an `AnswerMaterials` **dataclass**: a Python record with named fields. For example,
`materials.chunks` holds the passages and `materials.integrity` holds the check result. Keeping
these related values together makes their origin visible when the coordinator passes them to
an answer workflow. The record can contain a failed check; creating it does not certify success.

```text
web_project.answer_project_question_result
  → answer_materials.load_answer_materials
      → open collection and load passages
      → read manifest and gather trace hashes
      → call the shared corpus integrity checker
      → return AnswerMaterials
  → resolve the question when integrity passed
  → dispatch the selected answer workflow with the material and check result
```

Two callers retain different responsibilities:

| Caller | Existing behavior when the selected manifest is missing |
| --- | --- |
| Standalone readiness check | Raise `FileNotFoundError` before invoking the integrity checker |
| Question preparation | Pass `None` for the manifest and its hash to the checker, then carry its result to the answer workflow |

Readiness also does not perform the question path's separate passage-file hash read. Keeping
the operations distinct preserves those access/error boundaries. Neither operation creates an
embedding or answer-generation client. `preflight_ms` measures the checker alone, excluding
file loading and hashing, as before.

The module belongs in `services/` because it coordinates several operations. `data_access/`
still owns file reading and path selection; the shared answering code still owns integrity
rules. `web_project.py` supplies configuration and callbacks and chooses when preparation runs.
Product help, prepared answers, and custom-project dispatch keep their earlier return paths.

Twenty-six synthetic cases pass before and after extraction. They cover both callers, three
answer strategies, passed/failed checks, trace hashes, malformed/missing records, store metadata,
callback order, and failures before provider access. Existing test files remain unchanged.

## Running the current answer workflow

[retrieved_answer_workflow.py](../../../backend/src/archivist/answering/retrieved_answer_workflow.py)
owns `run_retrieved_answer`: the steps for the current `retrieval-authored-v5` path. The service
first delegates material loading/checking to `services/answer_materials.py`, resolves the
question, and selects a strategy.
It then passes those results and its client factory to the workflow.

```text
web_project.answer_project_question_result
  → load/check material through answer_materials, interpret follow-up, choose strategy
  → run_retrieved_answer
      → reject failed corpus integrity before creating a client
      → narrow social question? Reply without manuscript retrieval
      → otherwise search through retrieval/retrieval.py
      → assemble a dossier (the selected evidence passages)
      → Essential: return direct excerpts
      → generated mode: author once, or fall back to those excerpts
  → service attaches mode metadata and overall timings
  → API applies its development/public response rules
```

This separates **choosing a workflow** from **carrying out that workflow**. The service remains
the place to understand which path runs. Product-help and prepared answers still return there
early; custom archives, historical RAG policies, and the disabled full-context experiment keep
their own paths. The new module calls the shared search algorithms directly; it does not go
through the archive-search wrappers or duplicate ranking logic.

The service imports `run_retrieved_answer` under its earlier private name,
`_run_application_compiled_answer`. These are two names for the same function, not two
implementations. The historical `application_compiled` request flag remains unchanged.
Tests replace retrieval/authoring dependencies in the new module, where the function now looks
them up. Service configuration and client factories still belong to `web_project.py`.

The shared 35-second provider deadline, eight-second embedding cap, thirty-second authoring cap,
answer-length profiles, fallbacks, source order, and progress events retain their existing logic.
Nine additional synthetic tests check failed integrity before client creation, empty evidence,
cost-limit exceptions, and a shortened authoring allowance after retrieval. They pass against
both the original and extracted implementation; the existing answer/conversation checks remain
intact. Offline verification does not establish which code is deployed or measure live latency.

## Interpreting a follow-up question

[conversation_context.py](../../../backend/src/archivist/services/conversation_context.py) groups
the six existing helpers that prepare conversation history and interpret follow-ups. For example,
after "Who was Clara Mercer?", the local subject rule can turn "When did she live?" into
"When did Clara Mercer live?" The result is a `ResolvedTurn`: a standalone question plus intent
fields and the user messages that supplied context. This step prepares the question for later
work; it does not produce the historical answer.

The module owns `_truncate_conversation_text`, `bounded_conversation_history`,
`build_conversation_query_input`, `resolve_conversation_turn`, `resolve_conversation_query`,
and `resolve_application_compiled_turn`. Existing service entry points and constant names
remain available in `web_project.py`.

History preparation takes the last six candidate turns, drops incomplete turns, limits each
question to 1,500 characters and each answer to 3,000, then removes oldest turns until the
serialized history fits 16,000 characters. Earlier answers affect completeness and size checks,
but are omitted from the provider resolver's JSON and never enter `trusted_user_texts`.
That field records user wording, not proof that a historical assertion is true.

The built-in application path retains its narrow local resolver from `answering/evidence_dossier.py`.
Other existing paths retain provider-backed resolution. The service selects the path and keeps
its corpus checks and short circuits; the new module does not choose a policy. The provider
resolver receives a **client factory**, a function it calls only after finding usable history.
Its instructions, model settings, 2,000-token output cap, 4,000-character resolved-question limit,
and no-retry behavior are unchanged. Ordinary provider/parse failures return the original
question; `CostLimitExceeded` still propagates to the caller.

Twenty-five synthetic checks in `backend/tests/test_conversation_context.py` passed before and
after extraction, together with the existing conversation, application-path, and full-context
tests. They cover limits, Unicode, incomplete history, request content, user-text provenance,
local ambiguity, provider failures, and cost errors using fake clients. No live provider test
or production deployment is implied by these offline results.

## Recording how an answer was produced

[answer_run_details.py](../../../backend/src/archivist/answering/answer_run_details.py) builds the
structured records that help explain one attempt to answer a question. They describe whether
a model was called, the supplied validation result, fallback codes, model settings, prompt/schema
fingerprints, and the chosen answer-length target where applicable. They become the existing
`diagnostics["generation"]` records attached by the answering service.

| Existing helper | Kind of response it describes |
| --- | --- |
| `_retrieval_authored_generation_trace` | Retrieval-based answers, skipped generation, and fallbacks |
| `_character_conversation_generation_trace` | Character replies and their local fallbacks |
| `_product_help_generation_trace` | Application-owned help answers |
| `_prepared_answer_generation_trace` | Existing prepared answers |

The helpers describe outcomes supplied by the caller. They do not select a strategy, generate
an answer, decide its length, validate historical claims, or save the record themselves. For
example, `_authored_answer_length_target_for_plan` remains in `web_project.py`; the reporting
helper records the target it receives. A `validation_result` field reports a specific existing
contract check and must not be read as proof that every historical statement is correct.

These functions need no service-specific configuration, so `web_project.py` imports them
directly under their existing names. Existing calls continue to work without an additional
forwarding function. The new module imports shared metadata and settings from their existing
owners and does not import the service back into itself.

For this extraction, all 908 complete synthetic records matched byte for byte before and after
the move, including field order and prompt/schema fingerprints. The comparison covered registered
generated modes, perspective overrides, length targets, skipped calls, failures, character replies,
help, and prepared answers. It used local metadata only. All 355 existing focused answer-path
tests also passed before and after the move; no permanent test assertions or sealed records were
rewritten. These comparisons verify the reporting refactor, not live answer quality.

## Receiving requests and delivering answers

The API's responsibilities have separate homes:

| File | Plain-language job | Technical boundary |
| --- | --- | --- |
| [request_models.py](../../../backend/src/archivist/api/request_models.py) | Describe and check the information a browser may send | Pydantic models, field limits, default resolution, and cross-field validators |
| [web_api.py](../../../backend/src/archivist/api/web_api.py) | Start the interface selected by server configuration | Stable application entry point, app selection, and compatibility imports |
| [development_routes.py](../../../backend/src/archivist/api/development_routes.py) | Provide local tools and question handling | Development routes, local preflight, costs, full source access, and service dispatch |
| [public_routes.py](../../../backend/src/archivist/api/public_routes.py) | Provide the restricted public reader interface | Fixed corpus routes, middleware, readiness, public spend/disclosure checks, and telemetry |
| [answer_options.py](../../../backend/src/archivist/api/answer_options.py) | Apply answer-option rules shared by both interfaces | Request predicates, feature flags, strategy availability, and mode metadata |
| [progressive_delivery.py](../../../backend/src/archivist/api/progressive_delivery.py) | Send progress and answer messages while work continues | Ordered NDJSON frames, heartbeats, safe stream errors, timing, and worker/stream cleanup |

A request model describes incoming data. It does not decide which application the server starts
or grant permission to bypass its runtime checks. The existing development/public distinction
remains explicit:

| Question option | Development request | Public request |
| --- | --- | --- |
| Maximum question length | 4,000 characters | 1,500 characters |
| Maximum history length | 12 turns | 6 turns |
| Requested result count | `n_results`, default 5, range 1–12 | No client field |
| Budget bypass option | `allow_over_budget` | No client field |

Public question and history models reject extra fields. Both question models retain their own
mode/default validators and restrictions on incompatible choices. Their names remain importable
from `web_api`; callers can also import them directly from their new owner.

For a complete response, a route returns its assembled result normally. For progressive delivery,
the route supplies an answer worker to `_progressive_answer_response`. A worker is the function
doing the answering work; its callbacks report progress and eligible checked passages. The
delivery module runs it in a thread and sends one JSON message per line, with sequence numbers
and heartbeat messages during quiet periods. The final result remains authoritative. Public
source and disclosure checks stay in the public answering path before material reaches delivery.

A public request slot limits concurrent work. Closing the browser stream does not stop an
already-running worker: it must finish its usage accounting. The slot stays reserved until
both the worker and stream finish, and is then released exactly once. The delivery module owns
the retained worker-task set and lifecycle classes; its timing log keeps the existing `web_api`
logger name and text-free payload. The API imports those same objects without creating a second
task set. Neither new module imports the web application back into itself.

The extraction preserves the seven request/enum definitions and six delivery definitions.
Before/after checks compare 343 synthetic request outcomes, six model schemas, the policy enum,
and both application OpenAPI schemas. Existing API regression tests and two new lifecycle cases
exercise request behavior, streaming, errors, and both worker/stream completion orders. These are
offline checks of the local refactor, not measurements of production or paid model behavior.

### How the route split works

`web_api.create_app` retains its existing selection behavior. The entry point constructs the
development app once; selecting development returns that instance. Selecting public creates a
public app with a separate request gate. Both route modules share answer options, request models,
and delivery helpers without importing each other or importing the entry point back.

The development factory registers existing handlers explicitly in their original order. For
example, `app.get("/api/health")(health)` associates a GET URL with the `health` function; it does
not run a health request at startup. Static assets stay before the API handlers and the catch-all
page handler stays last. The public factory keeps its existing middleware and nested route
definitions, including API-denial and page-fallback order.

The public question URL is `/api/projects/current/question`; its progressive counterpart adds
`/progressive`. Development accepts a variable project ID in those locations. Earlier maintained
prose naming `/api/question` was incorrect; no route changed during this refactor.

Earlier calls such as `web_api.question(...)` still refer to the moved handler. Its dependencies
now belong to the route module: tests replace `development_routes.answer_project_question_result`
or its public counterpart when supplying a fake answerer. Existing assertions and mock behavior
were preserved; only replacement locations and the necessary imports changed.

Before/after snapshots compare all 22 development and 13 public registered routes (including
assets, documentation routes where enabled, and fallbacks), their order, methods, metadata,
middleware, and OpenAPI schemas. Request validation retains the 343-case comparison. Two new
offline tests verify that public app creation leaves development routes unchanged and that
independent public apps do not share request counters.

## Preparing source references for the browser

Source presentation has two existing responsibilities, now visible beside one another:

```text
api/
├── development_sources.py   Full passage records, labels, and display groups
├── public_sources.py        Edition references, limited excerpts, and disclosure checks
├── development_routes.py    Development response coordination
└── public_routes.py         Public response coordination and release checks
```

[development_sources.py](../../../backend/src/archivist/api/development_sources.py) contains
`citation_label`, `merge_adjacent_chunks`, and `source_payload`. A **payload** is the collection
of data sent in a response. Here it contains a `sources` list and `display_groups` for the browser.
The module uses only the Python standard library and does not import the application or start
a server.

`sources` preserves the supplied passage order and assigns the same one-based source numbers
used by citations. `display_groups` can present neighboring passages in document/paragraph order,
combining overlapping text while retaining those original source numbers and labels. This is
display grouping after retrieval; it does not change the selected evidence, rewrite stored
passages, or put presentation labels into a model prompt.

The development builder includes full source text and applies no public excerpt limits.
`web_api.py` selects the interface; its route module coordinates responses. `public_sources.py` retains its
separate edition and disclosure rules. Moving these helpers does not change which routes are
public. Existing calls such as `web_project.source_payload(chunks)` still work through direct
compatibility imports, while the API now imports the builder from its owning module.

All 375 synthetic cases matched byte for byte before and after extraction: citation labels,
merged groups, complete payloads, and exception types/messages for malformed input. They covered
reordered passages, overlapping/contained/adjacent ranges, gaps, repeated chunks, missing fields,
title fallbacks/truncation, Unicode, and invalid ranges. The checks also confirmed that input data
stayed unchanged and successful payloads placed every source number exactly once across their
display groups. All 130 existing focused citation, retrieval, development/public API, and
progressive-delivery tests passed before and after. The public source module and existing test
assertions were preserved.

## Imports and runtime locations

Python's old bare imports (for example `import web_project`) are now explicit package imports.
The backend start command and source paths have therefore changed, while HTTP behavior has not.
See the [backend instructions](../../../backend/README.md) and the root README for current commands.
No dependency versions changed; existing virtual environments were not moved.

Live Python imports use `archivist.data_access` in place of `archivist.storage`. Retained v3/v4
evaluation source-identity lists still contain the former `storage/` paths. Those historical
path lists and sealed records remain unchanged; this refactored tree must not be represented
as the frozen evaluated candidate.

Runtime root calculations now use `config/paths.py`, so a deeper module cannot accidentally
look for a new database under `backend/src/`. Existing data-root environment overrides still
apply in the modules that already supported them. Operational scripts find the checkout root
from their own location, then add `backend/src` to their import path.

Documentation is now separated by purpose and status in the [documentation index](../../README.md).
Ordinary briefs, old designs, and the journal live under `docs/history/`, with historical commands
and source references retained. The [history index](../README.md#translating-old-source-references)
translates old source and document references. The `docs/` root now contains only its README
and purpose directories. Human-written evaluation accounts live under `history/reports/`, while
generated evidence lives under `evidence/`. Relocated artifacts and canonical prompts retain
their original bytes; narrative reports keep their recorded observations and command blocks,
with relative links updated for navigation. Locked fixtures and private run records remain in place.

Frozen Git-path allowlists intentionally retain the paths belonging to their old commits.
A structural migration changes source hashes and is not the old frozen candidate; passing
offline tests does not authorize rerunning or relabeling a sealed evaluation. Source-file
introductions follow the [plain-language and technical convention](../../guides/file_introductions.md).
