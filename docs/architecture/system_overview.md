# How Archivist works

**Purpose:** Follow a user's question through the application and back to the screen.
**Status:** Maintained reading guide for the checked-out code, not a claim about the live
deployment's commit, configuration, or corpus. Use the [project map](project_structure.md) to
find files by responsibility and the [roadmap](../../ROADMAP.md) for remaining work.

## The browser and the server

The frontend is a React application written in TypeScript. It displays controls, holds the
question draft and conversation state, and sends requests. `frontend/src/main.tsx` starts React;
[App.tsx](../../frontend/src/App.tsx) loads app configuration, checks readiness, and selects the
screen. The question's submit handler now lives in `conversation/ConversationScreen.tsx`.

The backend is a Python application using FastAPI. It receives HTTP requests, enforces its own
rules, selects archive material, and coordinates answering. Its source is under
`backend/src/archivist/`. The browser and server exchange data; they do not share a JavaScript
object or React state.

## Follow one submitted question

This tutorial has **34 numbered checkpoints**, from the form submission to the displayed
answer. These are learning boundaries, not a count of every executed statement or helper call.
The reference path is an ordinary manuscript question using the built-in `current` project,
the public API, Professional mode, RAG, and Complete delivery. It assumes an available corpus,
accepted request, sufficient budget, and successful retrieval and authoring. This describes the
checked-out code; production configuration and corpus identity need separate verification.

RAG means retrieving relevant passages before preparing an answer. A stored preference can
select Progressive delivery when available. Essential, prepared answers, errors, and other
branches can skip checkpoints. Labels such as **5a/5b** are alternatives within checkpoint 5;
they are not extra numbered checkpoints. We retain the established numbers 1–15.

### How to read the comments

Search within Archivist for `Question trail, step 14 of 34`, for example.

- **Call** names the operation being entered and its definition file. Paths beginning with
  `frontend/` or `backend/` are relative to the repository root. Follow the selected call, not
  the next function definition printed below it.
- **Entry/helper** marks the called function. Several helpers can belong to one checkpoint.
- **Return/resume/join** explains where a result comes back. `return helper(...)` calls the
  helper, then returns its result to the caller; it does not continue into the code below.
- **Branch** identifies an alternative or early exit. An `if`/`elif` chain executes only its
  selected branch. Source-code order alone does not tell you which path a request takes.
- **Render/transport** marks a different kind of boundary: React renders components; HTTP
  transports data between processes. Neither is a direct Python-to-JavaScript function call.

Public middleware can reject a request before the step 7 handler runs. FastAPI also validates
the request using [request_models.py](../../backend/src/archivist/api/request_models.py) before
calling that handler. Server startup in [web_api.py][web-api] chooses the
public or development application once; it is setup, not a per-question numbered checkpoint.

### The 34 checkpoints

Read one group at a time. The table is an index into the comments, not a requirement to learn
every helper at once. Function names link to their owning files.

**Browser: capture the question and send it (1–6)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 1 | [ConversationComposer's form callback][composer] | Send/Ask or Enter submits the form; it closes Settings and forwards the event. |
| 2 | [handleFormSubmit][screen] | Prevent the browser's normal form navigation and pass the current draft onward. |
| 3 | [submitQuestion][hook] | Trim input, reject blank/concurrent submissions, snapshot history/settings, create a pending turn, and clear the draft. |
| 4 | [runTurn][hook] | Coordinate the request, progress callbacks, final result, and errors for that turn. |
| 5 | [requestAnswer (5a) or streamAnswer (5b)][client] | Build the appropriate request body; Complete and Progressive use different endpoints. |
| 6 | [requestJson][client] | Complete uses this helper's browser `fetch`. Progressive owns its own `fetch` and skips this shared JSON helper. |

`onSubmit={handleFormSubmit}` registers a callback; it does not invoke it during rendering.
Clearing React's draft state does not erase the captured `trimmedQuestion` value. JSON
serialization sends data, not the original browser object. Public requests omit development-only
fields; backend validation remains authoritative.

**Server: admit the request and prepare the work (7–12)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 7 | [public_question / public_progressive_question][public-routes] | FastAPI supplies a validated `PublicQuestionRequest`; the server's settings are separate from browser data. Development uses [its own handlers][development-routes]. |
| 8 | [_run_public_question][public-routes] | Apply public option/spending policy and coordinate answering. Development uses `_run_development_question` with its own contract. |
| 9 | [answer_project_question_result][service] | Resolve answer options and select the answering path. Product-help and prepared-answer branches can return early. |
| 10 | [load_answer_materials][materials] | Load passages, open the search collection, collect identity metadata, and run the integrity check. Package the values in `AnswerMaterials`; its check can report failure. |
| 11 | [resolve_application_compiled_turn][conversation-context] | Through the [service wrapper][service], reuse an existing resolved turn or clarify a follow-up with local rules when integrity passes. Other policies use a separate resolver. |
| 12 | [run_retrieved_answer][workflow] | Enter the current built-in RAG workflow with the original question, resolved turn, prepared material, options, and callbacks. |

Step 10 loads material; it does not yet retrieve the passages relevant to this question.
An `AnswerMaterials` constructor packages values already obtained. Step 11 can preserve a
standalone question unchanged. Earlier assistant prose is not promoted into source evidence.

**Planning: a nested call and return (13–16)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 13 | [build_question_plan][planning] | Receive `resolved_turn`. This caller omits `planner_output`, so it takes the local-rule branch. |
| 14 | [deterministic_fallback_plan][planning] | Classify question traits and choose a pattern branch; build requirements, proposed search facets, premises when applicable, and trusted targets into a `QuestionPlan`. |
| 15 | [insert_original_facet][planning] | Add the unchanged **resolved standalone question** as search facet `F0`, validate the assembled model, and return the plan. |
| 16 | [_authored_answer_length_target_for_plan and the resumed workflow][workflow] | Select ordinary/broad writing guidance for generated modes, check corpus integrity, and distinguish the narrow social-question branch before retrieval. |

The actual call stack on this path is:

```text
run_retrieved_answer
  plan = build_question_plan(resolved_turn)       13
           return deterministic_fallback_plan     14
                    return insert_original_facet 15
  answer_length_target = ...                     16 (after those returns)
```

Within step 14, `route_question` identifies traits using local text rules. The first matching
pattern branch builds **requirements** (what the answer should address) and **facets** (proposed
search queries). It then constructs the `QuestionPlan`. Its name includes “fallback” because the
helper is reusable when no external plan is available; this particular caller deliberately
supplies no external planner output. No model-planning request occurs here.

`validate_question_plan` is another caller of `insert_original_facet`; it is **not** a prerequisite
for every call to that helper. Both `validate_question_plan` and `validate_planner_question_plan`
belong to the supplied-plan branch that this call skips. `QuestionPlan.model_validate` is a
different method: it checks the assembled model's structure and validators.

**Important for this checkout:** the current workflow uses the plan for answer-length selection
and result/reporting data. Step 17 searches with `resolved_turn.standalone_question`; it does
not pass this plan to the separate `retrieve_plan_from_collection` machinery. Creating search
facets does not establish that those facets were executed. The evidence dossier later derives
its own requirements from the question.

**Retrieval: select the evidence (17–23)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 17 | [retrieve_from_collection][retrieval] | Coordinate a semantic candidate pool and local keyword ranking for the resolved question. |
| 18 | [embed_query][retrieval] → [tracked_embeddings_create][costs] | Send the question to the embedding provider and obtain a numeric vector, with spending checks and usage recording. An empty collection returns before this call. |
| 19 | [retrieve_semantic_from_collection][retrieval] | Call Chroma's `collection_handle.query` with that vector to obtain matching IDs, metadata, and distances. Chroma is a dependency, not a repository-defined function. |
| 20 | [build_hybrid_results][retrieval] | Use `lexical_candidates` for BM25 keyword ranking, combine ranks with semantic candidates using reciprocal-rank fusion, and apply selection rules. |
| 21 | [plan_context_chunks][retrieval] | Filter primary passages, add eligible neighbors, preserve ordering, and cap the final context. This does not create a `QuestionPlan`. |
| 22 | [build_retrieval_dossier][dossier] | Package selected passages as evidence units with source identities and token/size limits. The complete manuscript is not the authoring input. |
| 23 | [compile_evidence_packet and render_direct_evidence_answer][compiler] | Prepare bounded, cited excerpts for Essential mode and as the generated-mode fallback. This itself makes no prose-generation request. |

**Authoring: request prose and check it (24–27)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 24 | [generate_authored_response / build_authored_response_input][authoring] | For an eligible generated answer, prepare instructions plus question, mode, length guidance, and the evidence dossier. |
| 25 | [tracked_responses_parse][costs] | Enforce spending limits and make the structured-output provider request through the SDK. Retain usage even when parsing fails. |
| 26 | [validate_and_render_authored_response][authoring] | Check supplied support IDs and text rules, enforce quotation limits, and map evidence IDs to numbered citations locally. |
| 27 | [the resumed run_retrieved_answer][workflow] | Choose accepted authored prose or the direct fallback, retain matching sources/status, and return an `AnswerModeResult`. |

Essential and empty-evidence paths skip steps 24–26. Insufficient remaining time can also skip
the writing call. A generation or contract failure can produce the direct fallback; budget or
retrieval failures follow their own error paths. A partial/insufficient answer disposition is
not proof that the entire archive lacks an answer. Structural citation checks establish valid
references, not the historical truth of every claim.

The later `emit_progress(...VALIDATING_ANSWER)` is a notification. Authored-response validation
already occurred at step 26; that event does not perform another validation pass.

**Return journey: release, deliver, and display (28–34)**

| Step | Start here | What crosses this boundary |
| --- | --- | --- |
| 28 | [the resumed answer_project_question_result][service] | Attach mode metadata and supplied timing measurements; return the result to the API wrapper. |
| 29 | [_run_public_question][public-routes] → [public_source_payload][public-sources] | Reject unreleasable results or excessive quotations, require verified locators, and build restricted public references/excerpts. Development uses [a different source builder][development-sources]. |
| 30 | [the route's returned dictionary][public-routes] | Complete returns through FastAPI's JSON serialization. [Progressive transport][progressive] wraps the result or safe error in an NDJSON frame. |
| 31 | [requestJson / streamAnswer][client] | Read the HTTP response or progressive frames and return the final result, or throw an error. [readNdjson][ndjson] decodes the stream; `streamAnswer` validates frame meaning/order. |
| 32 | [the resumed runTurn][hook] | Update costs and React turn state with the answer/status/sources, or record an error and clear provisional content. |
| 33 | [ConversationScreen][screen] → [ConversationTurnCard][turn-card] | React renders the updated pending, failed, or completed turn. It can also render intermediate states while earlier work is still running. |
| 34 | [CitedTextPanel][text-panel] → [CitationText][citation-text] | Display paragraphs and resolve supplied source markers into citation controls. The card also provides public/development Sources views. The answer is now visible. |

`requestJson`'s `as T` is a TypeScript assertion, not runtime response-field validation. A
successful Python return does not directly redraw the browser: data crosses HTTP, the hook
updates state, and React renders. Clicking a citation, copying an answer, or asking another
question is a later user action, outside this submission's final checkpoint.

### Reading Progressive alongside Complete

Progressive uses the same answer service, but transport work overlaps the numbered backend
checkpoints. The route sets up `_progressive_answer_response` at step 7, its worker enters step 8,
and its stream sends stages/heartbeats while that worker runs. Step 30 labels its delivery
responsibility, not a claim that stream setup waits until all earlier work has finished.
The browser's step 31 can therefore update pending UI before the final answer exists.

Complete's `ProgressStatusIndicator` advances waiting labels on a timer; those labels are not
server progress reports. Progressive consumes actual stage messages and eligible checked claims.
The current generated RAG path does not stream raw model tokens through this UI; Essential can
publish its locally assembled checked excerpts. A final result replaces provisional content.
Only the specifically supported unavailable-endpoint errors permit the Complete fallback;
ordinary failed streams do not automatically trigger a second answer attempt.

[web-api]: ../../backend/src/archivist/api/web_api.py
[composer]: ../../frontend/src/conversation/components/ConversationComposer.tsx
[screen]: ../../frontend/src/conversation/ConversationScreen.tsx
[hook]: ../../frontend/src/conversation/behavior/useConversation.ts
[client]: ../../frontend/src/api/client.ts
[public-routes]: ../../backend/src/archivist/api/public_routes.py
[development-routes]: ../../backend/src/archivist/api/development_routes.py
[service]: ../../backend/src/archivist/services/web_project.py
[materials]: ../../backend/src/archivist/services/answer_materials.py
[conversation-context]: ../../backend/src/archivist/services/conversation_context.py
[workflow]: ../../backend/src/archivist/answering/retrieved_answer_workflow.py
[planning]: ../../backend/src/archivist/retrieval/query_planning.py
[retrieval]: ../../backend/src/archivist/retrieval/retrieval.py
[dossier]: ../../backend/src/archivist/answering/evidence_dossier.py
[compiler]: ../../backend/src/archivist/answering/evidence_compiler.py
[authoring]: ../../backend/src/archivist/answering/authored_response.py
[costs]: ../../backend/src/archivist/data_access/costs.py
[public-sources]: ../../backend/src/archivist/api/public_sources.py
[development-sources]: ../../backend/src/archivist/api/development_sources.py
[progressive]: ../../backend/src/archivist/api/progressive_delivery.py
[ndjson]: ../../frontend/src/api/ndjson.ts
[turn-card]: ../../frontend/src/conversation/components/ConversationTurnCard.tsx
[text-panel]: ../../frontend/src/sources/CitedTextPanel.tsx
[citation-text]: ../../frontend/src/sources/CitationText.tsx


## Development and public exposure

| Boundary | Development app | Public app |
| --- | --- | --- |
| Complete question route | `/api/projects/{project_id}/question` | `/api/projects/current/question` |
| Project choice | Project-addressed operations, including existing private tools | Configured built-in corpus |
| Request fields | Development model, including caller-supplied result count | Narrower public model; unexpected fields forbidden and result count server-owned |
| Source response | Full passage records and display groups | Bounded excerpts and edition-qualified locations |

The progressive counterparts append `/progressive`. Startup reads
`ExposureSettings.from_env` in [exposure_profile.py](../../backend/src/archivist/config/exposure_profile.py).
Changing a browser option changes the request sent to an already-running server; it does not
rewrite the environment or recreate that server's app. Client-side history limits and the API's
maximum accepted history are also separate rules. Inspect each side when tracing a limit.

## Which path am I reading?

| Path | Where it branches and how to recognize it |
| --- | --- |
| Current built-in RAG (`retrieval-authored-v5`, optionally `retrieval-authored-outline-v1`) | The service calls `run_retrieved_answer` directly. Generated manuscript answers receive a verified contents outline when available, alongside ordinary passages. Older records call the workflow `_run_application_compiled_answer`; historical adapters retain their contracts. |
| Direct product help | Recognized early in the service and answered locally before corpus loading or spending. |
| Chapter count (`manuscript-structure-v2`) | After step 10, count numbered chapters in the verified contents outline. Skip steps 11-27 and rejoin the result/release path at 28. No retrieval or provider call; see below. |
| Prepared answers (`prepared-answer-v2`) | An enabled service short path that verifies the approved manifest hash and exact cited text before releasing fixed prose. Missing, duplicated, or changed sources fail without a paid fallback. |
| Narrow character conversation | A branch inside the current workflow before manuscript retrieval; its persona reply is not manuscript evidence. |
| Progressive delivery | An alternative transport through `streamAnswer` and `api/progressive_delivery.py`, rather than a new evidence source. |
| Full context | A separately gated, default-disabled experiment with its own workflow. |
| Custom projects and historical RAG policies | Separate dispatch conditions in the coordinator. `rag_pipeline.py` includes an older workflow and shared types/checks still used by current code. |

Progressive delivery sends JSON event lines with stages, eligible checked passages, heartbeats,
and a terminal result or safe error. [api/ndjson.ts](../../frontend/src/api/ndjson.ts) buffers network
chunks and decodes each line into a JSON value; `api/client.ts` checks its protocol fields and
handles events. `conversation/behavior/answerDelivery.ts` holds the reader's delivery preference and elapsed-time labels.
The hook updates temporary state until that terminal response.
A browser disconnect does not cancel the answer worker; public concurrency slots remain held
until both worker and stream finish. See [answer delivery](answer_delivery.md) for this separate trace.

## Chapter-count branch

This branch answers **"How many chapters does the manuscript have?"** through the same browser
request and API routes as other questions. It uses contents entries checked against imported
documents instead of inferring a total from a few retrieved passages. It adds no endpoint.

```text
Validated API request
  -> answer_options: recognize a provider-free chapter-count request
  -> web_project: coordinate the answer
  -> answer_materials: load the runtime manifest and check corpus identity (step 10)
       -> book_outline: reconstruct contents and verify titles/order/chapter coverage
            -> chapter_inventory: recognize and order Chapter N: document records
  -> manuscript_structure: prepare a count or limitation from the verification result
  -> web_project: wrap the outcome in AnswerModeResult (step 28)
  -> API: attach a structural reference and serialize (steps 29-30)
  -> existing browser display (steps 31-34)
```

The division of responsibilities is a common backend pattern:

- **The API boundary** validates the incoming JSON and applies request policy. The shared
  classifier in [answer_options.py](../../backend/src/archivist/api/answer_options.py) lets both
  interfaces skip provider spending checks. Public rate/concurrency controls and request
  telemetry still apply. A free answer does not mean an unrestricted endpoint.
- **The service layer** coordinates operations. [web_project.py][service] uses the manifest
  returned by [answer_materials.py](../../backend/src/archivist/services/answer_materials.py),
  whose path selection respects the configured runtime data root. It does not reopen a
  hard-coded fixture. The existing loader still opens the local search collection and reads
  prepared passages to perform integrity checks, even though this branch does not search them.
- **The verification and answering rules** accept data and return data. Neither
  [book_outline.py](../../backend/src/archivist/documents/book_outline.py) nor
  [manuscript_structure.py](../../backend/src/archivist/answering/manuscript_structure.py)
  reads files, handles HTTP, or constructs a model client. That makes their behavior testable
  with invented records. `ChapterCountAnswer` carries the local outcome; `AnswerModeResult`
  is the shared envelope the service returns to the API. FastAPI serializes the API dictionary
  into JSON; Progressive delivery carries the same result in its final event.

The recognizer matches a closed set of whole questions, tolerating case, spacing, and terminal
punctuation. Explicit references to "the/this manuscript" or "the/this book" work with history.
Bare "How many chapters are there?", "How many chapters?", and "What is the chapter count?"
match only without history, because earlier conversation might narrow their meaning. Topic
questions, compound requests, chapter lists, page counts, and ambiguous length questions retain
their ordinary route. Custom projects, explicit historical policies, legacy perspectives, and
Full Context also retain their existing dispatch.

The count excludes unnumbered sections and requires a continuous chapter sequence starting at 1.
The imported document convention is case-sensitive `Chapter N:` with a decimal number. Contents
comparison tolerates case, typography, and a reversible legacy punctuation-encoding difference;
stored files are never rewritten. Every contents entry must match one imported document, and
every numbered chapter must appear exactly once in the contents. Duplicate, missing, reordered,
or conflicting records yield an unavailable outline. The result describes the loaded archive;
it does not independently certify every physical edition or establish its page/word totals.

After this branch is selected, both success and failure return locally. Metadata problems yield
`manuscript_structure_unavailable` with fixed explanatory text. Failed corpus integrity retains
`corpus_integrity_failed`: public Complete returns a safe 503, and Progressive ends with an error
frame. It never silently switches to paid RAG. Successful counts cite a `book_structure` source
with a fixed, reader-safe description. Public references expose no filenames, hashes, full
contents payload, or fabricated page locators. The policy is separately identified as
`manuscript-structure-v2`, and diagnostics do not attribute the answer to a model or planner.

The [synthetic tests](../../backend/tests/test_manuscript_structure.py) cover the pure rules,
runtime-manifest selection, ordinary-path preservation, and public/development HTTP responses
under both delivery choices. Provider and retrieval guards fail tests if this route attempts
those operations. These checks establish local behavior, not a deployed corpus identity or
paid answer-quality result.

## How generated answers use the contents

At **step 10**, the loader also calls `verify_book_outline`. It reconstructs contents paragraphs
from chunks whose hashes match the selected runtime manifest, checks overlapping paragraphs for
agreement, and validates the entries against that manifest's documents. Original Markdown is
not required in a deployed bundle. The outline is bounded to 128 sections and 30,000 characters;
an unsupported layout fails verification instead of producing guessed metadata. Tab/dot-leader
page labels are stripped and never promoted to verified page locators.

At **step 22**, `run_retrieved_answer` attaches the outline beside the passage units for generated
modes. It consumes no retrieval slot and needs no new embedding. The contents stays in the
retrieval skip list. The writer can therefore see the book's organization even when its selected
passages do not include the last chapter. Social dialogue, historical adapters, Full Context,
and direct Essential excerpts retain their existing behavior. Missing contents does not prevent
ordinary passage-based answers; it does prevent a verified local count.

At **steps 24–26**, the optional `retrieval-authored-outline-v1` contract uses input schema `/3`
and authored-answer schema `/2`. A `structure` run must cite the outline ID; a `grounded` run must
cite passage IDs. A title can establish a chapter's name or position, not its argument or a
historical claim. Local validation checks these support types and resolves source numbers;
it does not prove that the model's wording is true. Original passage-only calls retain their
v5 schemas/prompts, and historical evaluations remain unchanged.

At **steps 27–34**, cited structural evidence becomes a `book_structure` source after the
passage sources. Public release rechecks the manifest/edition identity. Both browser profiles
open a labeled **Contents outline** card when that citation is clicked. An unused outline is
not listed as a cited source. A failed writing attempt falls back to ordinary direct passages
without a structural reference. An outline-only authored answer can be released without
inventing a passage or page locator.

Public payloads containing a structural reference use `archivist.public_sources/2`; passage-only
payloads retain `/1`. Development references still include their ordinary passage groups.

The backend pattern is **load → verify → use → disclose**: file access belongs to the service,
consistency rules belong to the document module, answering rules consume the verified result,
and the API decides what the browser may receive. See the
[synthetic integration checks](../../backend/tests/test_book_structure_answers.py).

## Code, runtime data, and evidence

Source files describe operations. Private documents, prepared passages, search indexes, and usage
databases are their inputs and records. `config/paths.py` locates the checkout root, with existing
`ARCHIVIST_DATA_ROOT` overrides where supported. The [project map](project_structure.md) explains
the archive data and preparation modules; their existence adds no public upload surface.

Offline tests check deterministic behavior and boundaries. Evaluations measure a declared
candidate under a particular protocol. Neither a readable file layout nor a passing refactor
proves current production behavior or transfers old measurements to a new policy or corpus.
Use the [history index](../history/README.md) for preserved results and their limits.
