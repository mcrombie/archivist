# Product and maintenance notes retained from the README

> **Purpose and status:** Historical snapshot extracted on 2026-11-28, not freshly verified
> production state. Relative links have been adjusted; the dated claims and commands are retained.
> Start with the [current system overview](../../architecture/system_overview.md) for learning.

## Release and corpus checkpoints

Published-edition maintenance (2026-11-03): the October 26 first-edition PDF has been prepared
and verified in isolated private staging: 28 documents, 480 eligible chunks, and 627 footnotes.
The full embedding run completed for $0.00433228 under the authorized $0.01 cap, and the matching
private bundle passed verification. The active July corpus remains in place; production activation
still requires separate approval. See [preparation, verification, and rollback](../../guides/published_first_edition_update.md).
Preparation tools use `uv sync --project backend --group corpus`; ordinary application dependencies are unchanged.

The source tree described below implements `retrieval-authored-v5`. Production deploys are manual;
on 2026-08-14 Render deployed commit `1679073d51ff6bfe961d3e91771d063366166595`, and both the
canonical and fallback services reported runtime identity schema 4, that exact commit, and the v5
policy. The provider-free health, configuration, exposure, request-boundary, rate-limit, and
frontend-label release checks passed. Provider-backed live answer checks remain separately
authorized work and have not run for this deployment.

Archivist is not a manuscript-upload service, a general-purpose chatbot, or an unrestricted source
browser. The public application never exposes its private manuscript, vector store, full retrieved
chunks, internal traces, or arbitrary file paths.

## Product description

The built-in RAG product now defaults to `retrieval-authored-v5` over **481
retrieval-eligible chunks**. Archivist resolves high-confidence ordinary follow-ups locally, makes
one `text-embedding-3-small` query-embedding request, and uses the shared dense/BM25
reciprocal-rank-fusion retriever and context finalizer. It packages four to eight evidence units,
targeting about 2,500 estimated evidence tokens with a hard 4,500-token evidence ceiling. Whole
chunks are preferred; only complete paragraph ranges may be used when the hard ceiling requires
shortening. The chunks cover the Introduction, geological formation, Prologue,
Chapters 1–20, Epilogue, Afterword, and Appendices A–D. Front matter, the table of contents,
acknowledgments, illustration notes, bibliography, printed index, and credits are excluded from
retrieval.

The reader experience includes:

- a permanent first-page explanation of what Archivist is, what it searches, and how Perspectives
  affect a reading, plus a skippable first-visit spotlight tour with replay and, after tour
  completion, a deferred Sources explanation beside the first source-bearing answer;
- provider-free answers to a closed set of direct product questions such as “What do you do?” and
  “How can you help me?”, available in every Perspective without searching the manuscript;
- a one-page, multi-turn conversation with contextual follow-up resolution;
- local follow-up resolution, hybrid dense/BM25 retrieval, rich evidence-dossier compilation, and
  inline source citations;
- **5 reader-selectable modes**: Professional, Essential, Pretty Pink Princess, Baleful Black
  Baron, and Ruthless Red Realist; every displayed current/turn Perspective label opens the shared
  chooser, while completed answers retain the perspective that produced them;
- **5 mode-linked visual appearances**; dormant appearance assets are hidden compatibility data;
- Professional as the new-visitor default and Essential as the neutral evidence-first baseline for
  API, CLI, and evaluation callers that omit a mode;
- **Complete answer** as the fail-closed default delivery mode;
- **Progressive response** as an experimental advanced setting that may reveal locally checked,
  cited evidence from the same request before the canonical answer finishes validation;
- typeset-PDF page locators and tightly bounded excerpts in the public demo; and
- local cost estimates and budget controls for development.

In current RAG, Essential returns direct cited manuscript evidence and makes **no
prose-generation call**. It is not providerless: the shared hybrid search still makes one query-
embedding request. Every registered generated mode -- currently Professional, Pretty Pink Princess,
Baleful Black Baron, and Ruthless Red Realist -- adds exactly one no-retry `gpt-5.6-sol`
authored-response call with low reasoning and medium verbosity. The existing local `QuestionPlan`
selects an adaptive length profile: ordinary questions target 500-700 reader-visible answer tokens
with a 1,800-token API ceiling; plans carrying `BROAD_SYNTHESIS` target 900-1,100 with a 2,400-token
ceiling. These are advisory targets, not local minimums. Concise partial, insufficient, refusal, or
otherwise complete answers may be shorter, and the model must not pad, repeat, or invent material
to fill a range. The model receives the question, locally resolved turn, and rich dossier; it may
synthesize, paraphrase, and write in the selected character.
Generated modes end with one to three in-character follow-up questions. A timeout, transport or
provider exception, provider refusal, structured-output rejection, or local contract-validation
failure is recorded with a text-free diagnostic code and falls back to direct Essential evidence
without retry. The browser keeps that cited evidence usable but displays a visible, nonfatal notice
headed **Essential fallback**: “Archivist could not complete the {Mode label} AI response, so it
returned Essential's direct manuscript evidence instead.” A valid Princess in-character refusal
remains a generated answer.

Advanced lens, voice, and worldview settings guide framing and prose in generated modes. They do
not apply to Essential and never change retrieval or the underlying dossier. Historical mode
definitions and assets remain only so stored and server compatibility data continue to resolve;
they are not selectable through the current UI or API.

Direct questions about the product itself use `product-help-v1` before corpus loading or any
provider/spend boundary. The route returns one fixed explanation of what Archivist searches, what
questions it supports, how Sources work, and what Perspectives change. It works in every reader
mode, returns no manuscript sources, and makes no provider call. Its classifier compares the whole
question with a closed phrase set using bounded Damerau-style distance: it tolerates one ordinary
edit per token, same-letter scrambles, up to three total edits, limited merged/split-word errors,
and stray punctuation. It chooses only the
nearest canonical phrase and blocks high-risk meaning-changing near-matches such as past-tense,
referential, or historical terms. It intentionally favors a truthful local help answer over an
irrelevant paid RAG fallback when a very-close short phrase remains ambiguous; it is typo recovery,
not general semantic understanding. Longer historical, manuscript, compound, multiline, and
contextual near-misses remain grounded.

Every registered generated mode also recognizes a deliberately narrow set of direct social and
personal questions such as “How are you?” and “How are you now?” before retrieval begins. This includes Professional,
Pretty Pink Princess, Baleful Black Baron, and Ruthless Red Realist now and automatically includes
future modes when they register generated-mode instructions. Essential remains outside the route.
A matching turn uses `character-conversation-v3`: exactly one no-retry `gpt-5.6-sol` call with low reasoning, low
verbosity, a 12-second timeout, and at most 576 output tokens. It sends only the question and selected-character
instructions—not an embedding, manuscript passage, retrieval result, dossier, or conversation
history. The reply is fictional character conversation, carries no citations or historical facts,
and ends with one to three in-character questions that explicitly lead back to the manuscript or
*Cradle of the Empire*. Invalid output, refusal, or provider failure returns a deterministic local
reply in the same character instead of unrelated Essential evidence. Essential, historical
questions, manuscript questions, and mixed social-plus-historical questions continue through
their normal grounded path; this is not a general-purpose chatbot route.

The v5 authored-response policy uses input schema `archivist.authored_response_input/2` to carry
the closed adaptive-length profile. Its output schema remains
`archivist.retrieval_authored_answer/1` and its renderer remains
`retrieval-authored-renderer-v1`. Character conversation likewise retains schemas
`archivist.character_conversation_input/1` and `archivist.character_conversation_answer/1` plus
renderer `character-conversation-renderer-v1`; its v3 policy name records the narrowly expanded
present-time greeting classifier without changing the wire shape. Sealed v4 social results remain
historical `character-conversation-v2` evidence.

Ruthless Red Realist uses the existing Ember & Ink appearance and the wire ID `ember_and_ink`.
It reads history through power, leverage, incentives, bargaining positions, credible commitments,
tradeoffs, institutional capacity, and statecraft. Its high-level realist inspiration is loosely
associated with Machiavelli and Henry Kissinger, but no outside work was ingested and the mode may
not impersonate, imitate, quote, or attribute claims to either person. Historical claims still
come only from Archivist's retrieved manuscript dossier.

The composer explains the active **Perspective** above the text field. That label, the header
control, **Current mode** in Settings, and every response's mode badge open the same five-mode
chooser. A selection changes the perspective for future answers only; an existing response keeps
its snapshotted label and retry settings. The collapsed composer control is labeled **Settings**.
Changing any advanced facet or appearance makes the active top and Settings labels exactly
**Custom**. The perspective explanation still names the underlying preset because its
character/influence remains active. An appearance-only override explicitly says the underlying
perspective is unchanged. Completed-turn badges retain the preset plus Custom so their provenance
remains legible even though the badge is actionable.

Progressive response is not chain-of-thought and does not make a second answer-model call. It may
show locally compiled direct evidence in Essential, but generated prose remains terminal because
support-ID validation is not semantic-entailment proof. Stages and heartbeats keep the generated
request legible while the one authored-response call runs. Any provisional evidence is discarded
if the final response fails validation. Complete answer remains the reference behavior.

An experimental `full-context-v2` strategy also exists behind server-side feature flags and
remains disabled on the public deployment. Because Full Context is generative, API requests that
combine it with Essential are rejected. Frozen `evidence-planned-v26` remains immutable and
callable only when a developer explicitly requests that policy. The unpromoted V27 compact policy
is retained as a historical development experiment. Its old reader-facing selector has been
removed; neither V26 nor V27 is the current product default.

## Architecture description

```text
private DOCX and typeset PDF
        |
        v
deterministic preparation, manifest, and edition locators
        |
        v
private Chroma index (481 eligible text-embedding-3-small vectors)
        |
        v
local high-confidence follow-up resolution
        |
        +--> direct product-help question: fixed local answer, no corpus or provider call
        |
        +--> narrow social turn in any registered generated mode: no retrieval or manuscript evidence
        |        one compact no-retry gpt-5.6-sol character call (12-second timeout)
        |        deterministic in-character local fallback on failure
        |        manuscript-leading questions, no citations or historical claims
        |
        v
one text-embedding-3-small query call + dense/BM25 reciprocal-rank fusion
        |
        v
4-8 source-bound dossier units (~2,500 target / 4,500 hard evidence tokens)
        |
        +--> Essential RAG: direct cited evidence, no prose-generation call
        |
        `--> four generated modes: one no-retry gpt-5.6-sol call
                     authors free prose + 1-3 follow-up questions
                     grounded runs name opaque dossier-unit IDs
                     (failure falls back to direct evidence)
        |
        v
local support-ID -> [Source N] mapping + public exposure validation
        |
        +--> development: private diagnostics and full source inspection
        |
        `--> public_demo: page locators and bounded excerpts only
        |
        v
FastAPI service + React/Vite conversation interface
```

Only the four generated-prose modes use `gpt-5.6-sol`, with low reasoning, medium verbosity, and
an explicit output ceiling. Follow-up resolution, BM25/RRF fusion, dossier compilation, Essential
rendering, and citation mapping are local; dense retrieval requires the one embedding request.
Local support-ID validation proves that cited dossier units exist, but it does not prove semantic
entailment or faithfulness. For formal evaluation, Archivist prefers immutable dated snapshots, but
OpenAI's current catalog exposes only the canonical current-snapshot IDs `gpt-5.6-sol` and
`gpt-5.6-terra`, not dated variants. The first answer-quality cohort therefore binds the committed
provider-catalog observation, exact requested and provider-returned IDs, role-specific settings,
and response IDs, while disclosing that provider-side weights may change behind those names. The
generator and judge use different predeclared identifiers; Archivist never manufactures a dated
snapshot name.

Lexical search keeps a bounded, process-local cache of immutable token features keyed by exact
chunk text. It recomputes eligibility, corpus statistics, scores, and ranking for every query, so
changing chunk content or the active corpus cannot reuse stale search results. The ledger uses a
versioned, transactional schema migration; ordinary reads of an initialized ledger perform no
schema or data writes.

## Legacy development policies

Omitting `rag_policy_version` uses `retrieval-authored-v5`. The superseded
`retrieval-authored-v1`, `retrieval-authored-v2`, `retrieval-authored-v3`, and
`retrieval-authored-v4` candidates remain historical/manual or sealed evaluation evidence
rather than selectable API policies. A local development API caller may still explicitly request `evidence-planned-v26` or
`evidence-planned-v27` for compatibility and
historical investigation. The browser no longer exposes that selector, and the public request
contract accepts neither field. V26 remains the immutable evaluated candidate; V27 compact was
never promoted. See [`docs/latency_optimization.md`](../designs/latency_optimization.md).

To exercise the hardened public profile locally:

```powershell
$env:ARCHIVIST_EXPOSURE_PROFILE = "public_demo"
$env:ARCHIVIST_PUBLIC_MONTHLY_BUDGET_USD = "10.00"
uv run --project backend uvicorn archivist.api.web_api:app --app-dir backend/src
```

## Private data and deployment

The repository ignores the manuscript, typeset PDF, extracted chunks, Chroma database, runtime
bundles, usage databases, API keys, and generated frontend build. Committed fixtures identify the
corpus and edition mapping by stable IDs and hashes rather than by reproducing book text.

The public service searches the same 481-chunk substantive corpus privately. Its startup-selected
`public_demo` profile removes upload, project, indexing, diagnostic, cost-management, and full-source
routes; sanitizes errors; disables API documentation; fixes retrieval depth server-side; limits
request size, rate, concurrency, and monthly spend; and serves only edition-qualified locations and
short excerpts. Page numbers currently refer specifically to **Typeset PDF (July 6, 2026)**.

Build the gitignored deployment bundle only when preparing or refreshing the Render disk:

```powershell
uv run --project backend python backend/scripts/build_public_runtime_bundle.py
```

Rebuild the committed, text-free edition locator only from the authorized private PDF:

```powershell
uv run --project backend python backend/scripts/build_edition_locators.py `
  "C:\path\to\Cradle_of_the_Empire_FINAL_PDF_revised_0706.pdf"
```

Render hosts the FastAPI service and private runtime disk. `archivist.mcrombie.com` is the canonical
reader URL; the generated `onrender.com` address remains an operational fallback. Deployment,
recovery, environment variables, and smoke checks are documented in
[`docs/public_deployment.md`](../../guides/public_deployment.md).

## Verification checkpoints

Run the offline backend checks:

```powershell
uv run --project backend ruff check backend/src backend/tests backend/scripts
uv run --project backend pytest backend/tests
```

Run the focused frontend suites and production build:

```powershell
Set-Location frontend
npm run test:delivery
npm run test:modes
npm run test:onboarding
npm run build
```

**Layout migration verification ? November 28, 2026:** Ruff passed; **1,725 Python tests passed
and 1 was intentionally skipped**. The existing 1,722 passing tests retain their outcomes; three
new cases verify checkout/data paths from the root, backend, and an unrelated working directory.
The frontend delivery (including cost-summary), mode, and onboarding suites passed, and the
production build emitted the same JavaScript/CSS asset hashes as before the move. The Python
lockfile, prompt resources, fixtures, and retained evidence were preserved. These are local,
offline checks, not a production deployment or a new model/evaluation run.

**Verification snapshot — September 14, 2026:** repository-wide Ruff passed; **1,592 Python tests passed
and 1 was intentionally skipped**; the delivery, mode, and onboarding frontend suites passed; and
the production frontend built successfully. These checks are offline and make no paid OpenAI calls. Live deployment behavior
still requires the release smoke checks in the deployment runbook.
