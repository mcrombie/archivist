# How Archivist works

**Purpose:** Follow a user's question through the application and back to the screen.
**Status:** Maintained reading guide for the checked-out code, not a claim about the live
deployment's commit, configuration, or corpus. Use the [project map](project_structure.md) to
find files by responsibility and the [roadmap](../../ROADMAP.md) for remaining work.

## The browser and the server

The frontend is a React application written in TypeScript. It displays controls, holds the
question draft and conversation state, and sends requests. `frontend/src/main.tsx` starts React;
[App.tsx](../../frontend/src/App.tsx) loads app configuration, checks readiness, and selects the
screen. The question's submit handler now lives in `chat/ConversationScreen.tsx`.

The backend is a Python application using FastAPI. It receives HTTP requests, enforces its own
rules, selects archive material, and coordinates answering. Its source is under
`backend/src/archivist/`. The browser and server exchange data; they do not share a JavaScript
object or React state.

## Follow one submitted question

Read this route first: an ordinary manuscript question, the built-in `current` project, RAG,
and Complete delivery. RAG means retrieving relevant passages before preparing an answer.
Professional and Complete are the new-reader defaults; an available saved delivery preference
can select progressive delivery. Alternate paths are distinguished below.

```text
ConversationComposer → ConversationScreen.handleFormSubmit
    → useConversation.submitQuestion → runTurn
    → api/client.requestAnswer
        ↓ JSON over HTTP
development_routes OR public_routes (server-selected at startup)
    → validate request, check runtime policy
    → web_project.answer_project_question_result
        → answer_materials: load/check corpus
        → conversation_context: resolve follow-up when applicable
        → retrieved_answer_workflow: retrieve → evidence → answer
    → development/public source presentation and response checks
        ↓ JSON over HTTP
api/client → useConversation: update turn state
    → ConversationScreen → ConversationTurnCard: answer and sources on screen
```

### 1. From the form to conversation state

[ConversationComposer.tsx](../../frontend/src/chat/ConversationComposer.tsx) submits through its
`onSubmit` prop, a callback supplied by
[ConversationScreen.tsx](../../frontend/src/chat/ConversationScreen.tsx). The page's `handleFormSubmit` calls
`event.preventDefault()` to stop the browser's normal form navigation, then awaits
`submitQuestion(question)`. Preventing that default action is separate from asynchronous execution.

In [useConversation.ts](../../frontend/src/chat/useConversation.ts), `submitQuestion` trims outer
whitespace and stops for a blank question or an already-pending request. It captures the question,
recent completed history, and answer settings, creates a pending turn, clears the input, and calls
`runTurn`. Clearing the displayed draft does not erase the captured question. The snapshot also
keeps that turn's settings stable if the reader changes future-answer settings while waiting.

### 2. From JavaScript to an HTTP request

For Complete delivery, `runTurn` calls `requestAnswer` in
[api/client.ts](../../frontend/src/api/client.ts). `questionRequestBody` builds the fields and
`JSON.stringify` serializes the data as JSON text. The client posts to
`/api/projects/${projectId}/question`; for this example the path ends in `/current/question`.

The client adapts the body for public exposure, including narrower history and omitting
development-only fields such as `n_results` and `allow_over_budget`. These browser choices help
send a compatible request. The backend independently decides what it accepts.

### 3. From HTTP to a validated server call

[web_api.py](../../backend/src/archivist/api/web_api.py) selects the app using server startup
configuration. Read the applicable handler in
[development_routes.py](../../backend/src/archivist/api/development_routes.py) or
[public_routes.py](../../backend/src/archivist/api/public_routes.py), then follow its call to
`_run_development_question` or `_run_public_question`.

[request_models.py](../../backend/src/archivist/api/request_models.py) defines accepted fields,
types, defaults, and validation. The route applies runtime checks such as allowed options and
spend controls; the public app also has public-specific protections and disclosure requirements.
A well-shaped request is not automatically permitted to run. The successful route calls
`answer_project_question_result` with the accepted arguments.

### 4. From a service call to the selected answer workflow

[services/web_project.py](../../backend/src/archivist/services/web_project.py) coordinates the
answer. For the ordinary built-in manuscript path, it calls
[answer_materials.py](../../backend/src/archivist/services/answer_materials.py) to load the collection,
passages, and corpus identity records and run the shared integrity check. The returned
`AnswerMaterials` record includes the check result; it can report failure.

When integrity passes, the coordinator can use
[conversation_context.py](../../backend/src/archivist/services/conversation_context.py) to interpret
a follow-up using bounded history. Earlier assistant text is not treated as source evidence.
The coordinator then dispatches the selected strategy. This is the point to inspect when asking
which answer path actually runs.

### 5. From the resolved question to evidence and an answer

[answering/retrieved_answer_workflow.py](../../backend/src/archivist/answering/retrieved_answer_workflow.py)
owns `run_retrieved_answer`, the current built-in RAG workflow. Failed integrity stops before
provider access. For an ordinary manuscript question, shared
[retrieval/retrieval.py](../../backend/src/archivist/retrieval/retrieval.py) searches and ranks passages;
the workflow assembles a dossier of selected evidence.

Essential returns direct cited evidence without a prose-generation call, although retrieval still
uses a query-embedding call. Generated modes add one no-retry authoring call. Local code checks
support identifiers and maps them to citations; authoring failures fall back to Essential evidence.
Structural citation checks do not prove that every historical claim is true. The
[mode contract](archivist_modes.md) and [standing policy](../../AGENTS.md#current-priorities-and-answer-surfaces)
own the detailed mode, length, deadline, and fallback rules.

### 6. From the answer back to the reader

The service attaches settings metadata and timings. The route prepares the response and its
source records using [development_sources.py](../../backend/src/archivist/api/development_sources.py)
or [public_sources.py](../../backend/src/archivist/api/public_sources.py). Public responses must
pass their release/disclosure checks and use restricted excerpts and edition-qualified locations.

The HTTP client reads the response. `useConversation` updates the turn's answer, sources, metadata,
and completion state, or records an error. `ConversationScreen` passes that state to
[ConversationTurnCard.tsx](../../frontend/src/chat/ConversationTurnCard.tsx), which composes the answer
and citation/source components. React renders the changed state; Python does not directly redraw
the page. This return half is part of the request lifecycle too.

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
| Current built-in RAG (`retrieval-authored-v5`) | The service calls `run_retrieved_answer` directly. Older records call it `_run_application_compiled_answer`; the historical request flag remains, but the selected policy determines the behavior. |
| Direct product help | Recognized early in the service and answered locally before corpus loading or spending. |
| Prepared answers | An explicitly enabled service short path, not the ordinary retrieval sequence above. |
| Narrow character conversation | A branch inside the current workflow before manuscript retrieval; its persona reply is not manuscript evidence. |
| Progressive delivery | An alternative transport through `streamAnswer` and `api/progressive_delivery.py`, rather than a new evidence source. |
| Full context | A separately gated, default-disabled experiment with its own workflow. |
| Custom projects and historical RAG policies | Separate dispatch conditions in the coordinator. `rag_pipeline.py` includes an older workflow and shared types/checks still used by current code. |

Progressive delivery sends JSON event lines with stages, eligible checked passages, heartbeats,
and a terminal result or safe error. [api/ndjson.ts](../../frontend/src/api/ndjson.ts) buffers network
chunks and decodes each line into a JSON value; `api/client.ts` checks its protocol fields and
handles events. `chat/delivery.ts` holds the reader's delivery preference and elapsed-time labels.
The hook updates temporary state until that terminal response.
A browser disconnect does not cancel the answer worker; public concurrency slots remain held
until both worker and stream finish. See [answer delivery](answer_delivery.md) for this separate trace.

## Code, runtime data, and evidence

Source files describe operations. Private documents, prepared passages, search indexes, and usage
databases are their inputs and records. `config/paths.py` locates the checkout root, with existing
`ARCHIVIST_DATA_ROOT` overrides where supported. The [project map](project_structure.md) explains
the archive data and preparation modules; their existence adds no public upload surface.

Offline tests check deterministic behavior and boundaries. Evaluations measure a declared
candidate under a particular protocol. Neither a readable file layout nor a passing refactor
proves current production behavior or transfers old measurements to a new policy or corpus.
Use the [history index](../history/README.md) for preserved results and their limits.
