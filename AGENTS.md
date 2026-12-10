# AGENTS.md — Archivist Standing Rules

These rules apply across every brief in this project, independent of any single brief's scope. Check them before starting implementation on any brief.

## What Archivist is

Archivist is a **retrieval-augmented question-answering system over one long-form historical manuscript**. It is not a general document-QA tool; *A Big History of Virginia* is the corpus it is built for and evaluated against. But nothing in the retrieval or generation machinery may branch on that fact — anything that would break on a different manuscript of the same shape is a bug.

The distinction that matters, because it is the one most likely to erode: **the system is optimized for a known corpus and its plumbing is corpus-agnostic.** Optimizing for the corpus means tuning retrieval parameters, chunking, and prompts against measured behavior on this book. It does not mean typing "Virginia," "Powhatan," or a chapter name into engine code. If you find yourself special-casing a person, place, or chapter, that is scenario logic leaking into the engine — log it.

The corpus is also the moat. Rigorous evaluation depends on knowing the source material well enough to state what a correct answer is; that is only possible because the project owner wrote the book. A generic ingest-anything tool would forfeit exactly that.

## Current priorities and answer surfaces

The optional verified-contents extension is `retrieval-authored-outline-v1`. After corpus
preflight, reconstruct contents from manifest-bound chunks and compare its entries with imported
documents. Generated built-in RAG modes receive section titles/order/types alongside passages;
`structure` runs cite that outline, while `grounded` runs require historical passage IDs.
The extension uses authored input `/3`, answer `/2`, and `retrieval-authored-outline-renderer-v1`;
without a verified outline, ordinary passage answering retains v5. Contents remains excluded
from passage retrieval and direct Essential excerpts. Explicit chapter-count requests use
`manuscript-structure-v2`, locally, with no model call or paid fallback on verification failure.
Public references disclose a closed `book_structure` description, not private paths or page
locators. Runtime identity `/6` reports the optional capability separately from base v5; each
answer identifies its actual policy. Do not relabel sealed v5/earlier results or relax their
measurement runners to accept this new contract. Local tests are not live quality evidence.

The base `retrieval-authored-v5` policy introduced adaptive answer length: the existing local
`QuestionPlan` decides whether a question carries
`BROAD_SYNTHESIS`; ordinary generated answers target 500-700 reader-visible answer tokens, while
broad generated answers target 900-1,100. These ranges are advisory rather than local minimums:
partial, insufficient, refused, or naturally concise answers may be shorter, and the model must
never pad, repeat, or invent material to fill a range. The corresponding Structured Outputs
headroom is 1,800 output tokens for ordinary turns and 2,400 for broad turns. The shared 35-second
provider allowance, eight-second embedding cap, thirty-second authoring cap, one-call/no-retry
rule, retrieval, dossier, validation, and fallback contracts are unchanged.

The completed V26 records, terminal v3 timeout-diagnostic cohort, and sealed v4 evaluation remain
immutable historical evidence. The earlier Edwin Sandys smoke measured the superseded
`application-compiled-v1` cue selector and cannot support a v5 claim. The separate fixed three-
question `product-latency-smoke-v1` is complete and sealed: 3/3 Professional answers were authored
with zero fallbacks or retries, `$0.177749880` recorded cost, and end-to-end wall times of 19.772
seconds minimum, 21.967 median, and 26.105 maximum. Ordinary turns measured 19.772 and 21.967
seconds and the broad turn 26.105; their answer-generation stages were 17.399, 18.929, and 25.449
seconds respectively. This is a small diagnostic sample rather than a p95, SLA, quality score, or
general latency claim. The next narrow measurement is the separately versioned six-attempt
`product-fast-latency-comparison-v1`, pairing Standard and OpenAI Fast for the same three questions.
Its live run has not started and requires a new exact `$12.00` authorization; the missing acceptable-
cost promotion threshold remains `owner_pending`. The objective is not "the answers
look good." Retrieval, faithfulness, citation, abstention, release reliability, latency, and spend
must be measured, bounded, reproducible, and have their failures written down. A system with
mediocre but characterized numbers is better evidence than a system with excellent-looking answers
and no defensible measurement.

As of 2026-08-09, the 37 retained owner-controlled held-out questions and their owner-adjudicated
annotations are formally locked against frozen V26 candidate
`8d3c6c9c0e7175ff6bd248ee3e9f2863793f700e`. H020, H039, and H040 are intentionally absent.
Historical Claude drafting is disclosed retrospectively under provenance v4; the repository must
not claim that it was prospectively blinded or fully hash-captured. The predeclared retrieval-only
benchmark and the first descriptive answer-quality baseline are complete. Recovery-04 preserves
all 37 V26 answer artifacts: 35 completed/released answers and two generation-side technical-error
artifacts. The earlier H003 local-release incident remains preserved through its audited sibling
migration, with no provider replay and 36 exact observations in the 37-item generation-latency
scope. Canonical measurement made exactly one `gpt-5.6-terra` attempt for every answer and no item
was retried or repaired. Ten attempts produced usable decompositions; 27 are disclosed technical
measurement failures—26 `exact_span_mismatch` and H029's one `incomplete_response`. Those 27 are
failures of the Terra decomposition instrument, not findings that V26 failed 27 answers.

The completed baseline contains 198 sources, 251 citation references, and 41 claims from the ten
schema-valid decompositions. Two of those ten belong to generation-error artifacts and contain zero
claims, so claim-derived metrics cover eight substantive releases. Its immediately available
mechanical results are citation resolvability
251/251 (1.000), malformed citations 0/250, citation completeness 34/41 (0.829), cited-source to
gold-location match 23/34 (0.676), and gold-location retrieval coverage 75/428 (0.175). Answer-level
citation syntax measures retain their full applicable denominators; claim- and decomposition-
dependent measures use only those eight substantively decomposed releases. Semantic answer-quality
measures remain pending by design, so this is a complete descriptive baseline rather than a complete semantic
scorecard. The closed ledger has 125 priced events, zero unpriced events, and `$7.02298147` in
recorded spend, safely below the authorized `$20.00` cap.

The first production-performance cohort is also complete. Against deployed wrapper commit
`e71d9b79a60a894cb38451c37e0d43b7f9149fa9`, it attempted exactly 33 fresh
Essential/Complete/RAG first turns with no retries or replacements. Twenty-nine were valid public
response-contract completions and four failed (12.1212%); instrumentation failures were zero.
Server p50/p95 were 54.393/113.801 seconds over the 29 successful completions. Usage closed at
500,164 tokens, 80 priced and zero unpriced events, and `$4.90594694`. The four failures were
fail-closed generation-contract rejections after successful planning and direct-answer evidence
selection: two `missing_unit_requirement_id`, one `obligation_role_mismatch`, and one
`unsupported_requirement_has_unit`. Never retry, replace, or overwrite this cohort. Repair those
relationships with synthetic cases, then use a separately versioned cohort for any comparison.

The v3 Professional cohort is terminally closed as a timeout diagnostic rather than a quality
cohort. It attempted all 37 generations exactly once: 30 authored responses and seven Essential
fallbacks. It stopped after 14 held-out decomposition attempts, ran zero rubric calls, and recorded
`$1.591521500`; its provider-free closure made zero calls. Never resume, retry, or overwrite it.

The redesigned decomposition instrument and its separately versioned v4 cohort are complete and
sealed. The V26 instrument's 27/37 technical-failure rate still sharply limits how far the earlier
claim-derived metrics can be interpreted. Never change, repair, or rerun that completed baseline to
improve its denominators, and never treat the 27 instrument failures as empty claim sets or
candidate-answer failures. A later low-priority calibration or semantic supplement may add
faithfulness and abstention results without overwriting the baseline. Once an H-item is run, never
change the gold set or V26 in response to its result; any later system or instrument change opens a
new cohort rather than repairing this one in place.

The product has nevertheless moved beyond the original two-phase description. Reader-facing
appearance and interpretive modes are implemented and public; they are no longer forbidden work.
Index Assistant Mode remains deferred and requires its own measurement before repair or promotion.
Do not mistake a shipped reader feature for completion of the evaluation.

Archivist currently documents these answer-policy families, including superseded product paths:

- **`retrieval-authored-v5`.** This is the default for current built-in RAG. For manuscript and
  historical questions, Archivist retains the v1 evidence path: it resolves
  high-confidence ordinary follow-ups locally, makes one `text-embedding-3-small` query-embedding
  request, and runs the shared dense/BM25 reciprocal-rank-fusion retrieval and context finalizer.
  It packages four to eight finalized units in retrieval order, targeting about 2,500 estimated
  evidence tokens with a hard 4,500-token evidence ceiling. Whole chunks are preferred; only a
  range of complete paragraphs may be used when the hard ceiling requires shortening. Essential
  makes no prose-generation call, but it is not providerless because it uses the shared embedding
  request. Every registered generated mode -- currently Professional, Pretty Pink Princess,
  Baleful Black Baron, and Ruthless Red Realist -- adds exactly one no-retry `gpt-5.6-sol`
  authored-response call with low reasoning and medium verbosity. The already-built local
  `QuestionPlan` selects one of two answer-length profiles: absence of `BROAD_SYNTHESIS` means an
  ordinary target of 500-700 reader-visible answer tokens with 1,800 Structured Outputs tokens of
  API headroom; presence of that trait means a broad target of 900-1,100 reader-visible answer
  tokens with 2,400 tokens of API headroom. The targets cover answer and follow-up prose, not JSON
  syntax, support IDs, or locally rendered citations. They are advisory: concise special
  dispositions may be shorter, and neither profile permits padding, repetition, or unsupported
  content. The embedding and authoring operations share one 35-second provider
  deadline: retrieval receives at most eight seconds and authoring receives at most thirty seconds
  of whatever time remains; exhausted headroom returns direct Essential evidence rather than
  starting another call. The model may freely synthesize within the selected length guidance. It returns typed
  grounded and persona runs plus one to three in-character follow-up questions. The provider-visible
  input/output schemas are `archivist.authored_response_input/2` and
  `archivist.retrieval_authored_answer/1`; rendering remains `retrieval-authored-renderer-v1`.
  The v5 input shape records the closed length profile; the output and renderer shapes remain
  unchanged. The
  schema exposes grounded and persona runs as mutually exclusive object variants: every grounded
  run requires at least one opaque dossier-unit ID, while persona runs cannot carry support IDs.
  Local code validates grounded IDs and maps them to `[Source N]`. Timeout, transport failure,
  provider exception or refusal, structured-output rejection, or local contract-validation failure
  is recorded with a text-free diagnostic code and falls back to direct Essential evidence without a
  retry. An accepted generated-mode fallback remains a successful cited answer, but the browser
  must identify it with the nonfatal **Essential fallback** notice: “Archivist could not complete
  the {Mode label} AI response, so it returned Essential's direct manuscript evidence instead.”
  Ordinary Essential and successfully authored answers show no such notice. These five modes and
  linked appearances are the only current UI/API choices; dormant
  definitions and assets are compatibility-only.
  Before corpus loading or any spend gate, `product-help-v1` recognizes a closed set of direct
  questions about Archivist itself, including “What do you do?”, “What can you do?”, and “How can
  you help me?”. It returns fixed application-owned copy in every reader mode, makes no embedding
  or generation call, exposes no sources, and does not depend on the corpus being ready. Explicit
  product wording may match after earlier turns; the deictic “How does this work?” and “How do I
  use this?” forms match only without conversation history. After exact phrase matching, a bounded
  optimal-string-alignment matcher tolerates up to three mistyped tokens across a same-shape short
  question. Each token may differ by one insertion, deletion, substitution, or adjacent
  transposition; a same-letter scramble such as `hlpe` for `help` may cost two edits. A two-edit
  fallback covers a single merged or split token, and punctuation/case/spacing noise is normalized. Only the closest
  canonical phrase may win, and explicit semantic collision guards protect high-risk
  meaning-changing forms such as `did`, `his`, `our`, `word`, and `archivism`. This remains a
  typographical recognizer, not a semantic intent classifier: rare very-close real-word phrases
  may receive the truthful product-help answer. That recall bias is deliberate because a false
  negative otherwise incurs provider work and displays irrelevant manuscript fallback copy. Longer historical,
  manuscript, compound, multiline, and contextual near-misses remain on their normal grounded path. This shell route is
  part of the current application-compiled RAG product; explicit Full Context, V26/V27, custom,
  and legacy dispatch remain unchanged.
  Before any manuscript retrieval, a narrow local router may recognize a social or personal
  question in any registered generated mode. This registry-derived rule includes Professional,
  Pretty Pink Princess, Baleful Black Baron, and Ruthless Red Realist now and automatically covers
  a future mode when it registers both authored-response and character-conversation instructions.
  Essential has no generated-mode contract and is excluded. The branch sends only the
  conversational question and character instructions to exactly one compact, no-retry
  `gpt-5.6-sol` call with a 12-second timeout. It sends no manuscript text, retrieved evidence, dossier, or embedding
  request; it returns no manuscript citation and must end with one or more in-character questions
  that lead the reader back into *Cradle of the Empire*. A provider, refusal, or structural failure
  on this branch returns deterministic application-owned dialogue for the selected character,
  never Essential evidence. It must not become a general factual-chat route: historical,
  manuscript, or mixed factual questions continue through retrieval and the grounded dossier.
  Its input/output schemas remain `archivist.character_conversation_input/1` and
  `archivist.character_conversation_answer/1`, and its renderer remains
  `character-conversation-renderer-v1`; `character-conversation-v3` retains the generalized routing
  contract and adds narrowly anchored present-time greeting forms such as “How are you now?”
  without changing the wire shape. Sealed v4 social evidence remains identified as v2.
- **`retrieval-authored-v4`.** This is the immediately preceding fixed-length policy and the
  identity of its sealed evaluation. It used the same retrieval, dossier, Sol settings, strict
  output schema, 35/8/30-second boundaries, 1,800-token output ceiling for every question, shared
  client, and no-retry contract. Preserve its adapter, artifacts, and results as v4 evidence; do
  not relabel or regenerate them under v5.
- **`retrieval-authored-v3`.** This is the predecessor to v4. It used the
  same Sol prompt, strict `/1` schemas, 1,800-token ceiling, single client, and no-retry contract,
  but shared a 25-second provider deadline and capped authoring at twenty seconds. Its terminal
  diagnostic cohort observed 30 authored responses and seven Essential fallbacks across 37
  one-attempt generations; decomposition stopped after 14 attempts and rubric/persona scoring did
  not begin. Those observations remain v3 evidence and are not v4 performance claims.
- **`retrieval-authored-v2`.** This is the immediately preceding character-conversation candidate.
  It preserved the v1 historical/manuscript path and added `character-conversation-v1` only for
  Pretty Pink Princess and Baleful Black Baron. Professional still sent a personal question through
  retrieval, and future generated modes would have required another hard-coded route edit. Its
  offline checks and ad hoc observations remain attached to v2; they are not v3 evidence.
- **`retrieval-authored-v1`.** This is the immediately preceding authored-response candidate. Its
  historical/manuscript design remains preserved as historical/manual candidate evidence, but it
  has no pre-retrieval character-social branch and is not the default or a selectable API policy. Its
  ad hoc manual observations and offline checks remain attached to v1; they are not v2 latency,
  quality, or reliability evidence.
- **`application-compiled-v1`.** This is the superseded 2026-08-12 cue-selector design. Preserve
  its narrow smoke and documentation as historical evidence, but do not describe its three
  32-word cards, zero-provider Essential path, or locally authored cue prose as current behavior.
- **`evidence-planned-v26` and V27 compatibility policies.** Frozen V26 remains immutable, callable
  only by an explicit development/evaluation policy, and continues to identify its completed
  cohorts. V27 compact remains an unpromoted historical experiment. Its former reader-facing
  selector is removed. Neither policy is the current product default.
- **`full-context-v2`.** This separately versioned experiment supplies the complete eligible corpus
  and intentionally bypasses query planning, ranking, retrieval, neighbour expansion, and the RAG
  evidence-obligation contract. It shares corpus-integrity, conversation, cost, mode-style,
  citation-remapping, and public-disclosure boundaries where those concepts apply. It is disabled
  by default and must remain behind the server-side full-context flags; the public flag cannot
  enable it unless the general flag is also enabled. Essential is incompatible with this generative
  scope and API requests combining Essential with Full Context are rejected. Never mix its results
  into a retrieval cohort.

## The layers

In decreasing order of fixedness. Changes to a lower number are more expensive and more dangerous.

1. **The measurement contract (`EVAL_CONTRACT.md`).** Run identity and cohorts, the corpus contract, the gold-set schema, and the exact definitions of recall@k, citation accuracy, faithfulness, and abstention.

   This is the experimental control, and it plays the role invariants play in a simulation project. **Implement the definitions exactly as written; never adjust one to make a number come out better.** Only the project owner may change them, and any change must be logged in `DEFECTS.md` as a contract change and treated as invalidating every earlier run for comparison. If a result only holds because a metric definition moved, the result is worthless.

   Sections settle on their own clocks. §§1–5 — run identity, the corpus contract, the gold-set schema, retrieval recall, citation accuracy — are settleable at the desk and are locked. §6 faithfulness and §7 abstention are drafted but **not yet settled**, because judge agreement and threshold placement can only be answered by a later calibration exercise. That work begins only after all 37 baseline answers and canonical decompositions are preserved, and its pending state cannot delay the baseline. The sections lock once calibration has answered what only runs can answer. There is no category of formal metric that stays permanently adjustable.

2. **The system under test.** The current Essential retrieval-authored path, any generated-prose
   mode and its model configuration, the frozen V26 candidate when reproducing its cohort, and any
   separately declared experimental arm. Freely changeable — that is the point — but every
   behavioral change either opens a new run cohort or is a defect, and which one it is must be
   stated (see Run identity and cohorts). A reader mode's interpretive prompt is behavior, not mere
   presentation.

3. **Presentation.** Citation rendering, source disclosure, layout, animation, and appearance CSS.
   Pure presentation changes must not alter what the model sees. If one moves an Essential metric,
   the boundary has been violated and that is a defect.

## The gold set is not a target

**Never edit a gold entry after seeing what the system produced for it.**

This is the single easiest way to destroy the project's value and it will feel reasonable every time. The system returns an answer that disagrees with the gold answer; on inspection the gold answer looks arguably too strict, or the "known location" looks arguably incomplete, and widening it turns a failure into a pass. Sometimes the gold entry really is wrong — the corpus is 594 pages and the author is human. The rule is not "gold entries are infallible." The rule is about **provenance and timing**:

| | Situation | Verdict |
|---|---|---|
| **Legitimate** | A gold entry is found to be factually wrong about the manuscript, independent of any system output — the cited chunk genuinely does not contain the claim | Correct it. Log the correction in `DEFECTS.md`, bump the gold-set version, and treat prior runs as a different cohort. |
| **Not legitimate** | A gold entry is widened, softened, or relocated *because* a run failed it | Tuning to the test. Do not. Log the impulse instead. |

The test is whether the correction would have been made had the run passed. If the answer is no, it is not a correction.

The same applies to metric definitions. "Recall@k should probably count a neighbouring chunk as a hit" may well be true — but decided *after* seeing a bad recall number, it is indistinguishable from moving the goalposts. Raise it, log it, change it deliberately as a contract change, and re-baseline.

**Never send an `H###` held-out item to Archivist, its retriever, planner, answer model, judge, or a
system-informed annotation workflow before the final gold set and provenance sidecar are locked.**
An H-item may be inspected directly against the private corpus for owner adjudication, but it may
not become development data. If an H-item is exposed accidentally, record the contamination and
replace or reclassify it under the contract; do not quietly keep it held out.

## External and paid operations require authorization

No API call, embedding request, hosted-model query, external upload, paid evaluation, live smoke
test, or other network operation that can disclose private material or incur cost is authorized by
an implementation request alone. Obtain explicit owner authorization for the specific operation,
scope, data, and reasonable cost ceiling before starting it. An earlier authorization does not
silently cover a later cohort, retry, or expanded corpus.

Offline inspection, linting, unit tests, builds, and local deterministic audits are safe defaults.
Never convert an offline verification command into a live call by supplying credentials or enabling
network-backed fixtures without saying so first. Automatic paid retries are forbidden.

## Wanting to skip the measurement is data

The project's recurring failure mode is documented and expected: **exciting work crowds out the tedious high-leverage work.** New reader modes, visual polish, and speculative retrieval changes are all more enjoyable than adjudicating a held-out cohort with known answers and running a harness.

Concretely, this has already happened once. A generic multi-project upload-and-index stack exists in `backend/src/archivist/api/web_api.py` and `backend/src/archivist/services/web_project.py` — an architecturally satisfying generalization that was built while the evaluation was not. That is not a criticism of the code; it is the pattern, in evidence, in this repository.

If you find yourself wanting to improve retrieval before it has been measured, that impulse is not a licence — but it is information. Write down what you wanted to change and why in the brief's completion notes. That list is the raw material for the post-baseline briefs, which respond to measured weaknesses rather than guessed ones. A change made before the baseline exists cannot be shown to have helped.

## One retrieval core

There is exactly **one** implementation of each retrieval primitive — BM25 ranking, distance
filtering, neighbour expansion, context finalization, and context building. The
retrieval-authored path uses the shared dense retriever, BM25 ranker, reciprocal-rank fusion, and
context finalizer; explicit V26/V27 policies use their existing shared retrieval core. A
mode-specific variation is a parameter on a shared function, never a second copy of it.

Prior to Brief 1 there were three partial copies (`retrieval.py`, `web_project.py`, `query.py`). The
duplication was drift, not design, and it will re-form the moment a mode asks for "just a small
variation." Log any new duplicate as a defect.

`full-context-v2` is the deliberate exception to the *use* of retrieval, not an alternate
implementation of it. Because that strategy supplies the entire eligible corpus, retrieval
ranking and expansion have no referent and are intentionally bypassed. Do not force it through RAG
primitives merely to make the architectures look alike, and do not let it grow duplicate RAG
primitives.

**Transferability is demonstrated by corpus-agnostic plumbing and shared retrieval primitives, not
by a public upload-anything surface.**

## The citation contract

**In the historical/manuscript branch of `retrieval-authored-v5`, the generated modes own their
prose and local code owns citation resolution.** The model may synthesize and paraphrase the
dossier rather than copy fixed excerpts.
It must classify each output run as grounded or persona material and attach existing opaque
evidence-unit IDs to every grounded run. This is also a provider-visible, mutually exclusive schema
choice rather than a rule introduced only after parsing: the grounded variant requires a nonempty
support-ID list and the persona variant permits no support IDs. Local validation rejects unknown IDs, forged citation
labels, links, HTML, malformed structure, and extended manuscript copying, then maps valid IDs to
mechanically assigned `[Source N]` citations. This proves that the referenced dossier units exist;
it does **not** mechanically prove that each sentence is semantically entailed by those units or
that the model classified every sentence correctly. Never describe local ID resolution as a
faithfulness or semantic-entailment judge. Essential displays locally compiled direct evidence
from the same retrieval result. The v5 character-social branch is deliberately outside this
citation contract: it receives no evidence and may emit only fictional persona conversation plus
manuscript-leading questions, not uncited historical claims. Explicit v1/V26/V27 retrieval-backed
generation retains its historical model-facing
`[Source N]` contract. The separately versioned `full-context-v2` experiment instead returns stable
chunk IDs in its structured claim payload; local validation resolves those IDs against the exact
supplied corpus and mechanically renders the same compact `[Source N]` presentation. The UI never
invents, parses, or renumbers citations.

Human-readable citations — `Chapter 4 Cradle of the Empire (1601 – 1622), ¶49–52` — are **presentation**. They are attached to each source in the API payload and rendered by the frontend by substitution. They never appear in the prompt.

The reason is measurement, not taste. `[Source 3]` resolves to exactly one chunk, which makes citation accuracy a mechanical check. A prose label must be parsed back out of generated text, where it can be truncated, paraphrased, or malformed — so label-formatting failures would mix into the grounding numbers as a confound, and a metric that cannot separate two failure modes cannot direct a fix.

## Run identity and cohorts

A question does not identify a run, and neither does a date. Every eval run records, and reproduction requires, all of:

**corpus manifest hash · gold-set version and hash · prompt version hash · generator model identity · judge model identity · retrieval parameters · commit hash · `working_tree` · `dirty_fingerprint` · dependency-lock hash**

Runs of record require a **clean working tree**. A dirty run is permitted — exploration is the normal case — and records `"working_tree": "dirty"` plus `dirty_fingerprint`: SHA-256 over `git diff HEAD` concatenated with the contents of every untracked non-ignored file, in `git status --porcelain` order. Untracked content belongs in the fingerprint because a new source file otherwise changes behaviour while leaving the fingerprint unchanged. **A dirty run may never be cited as a run of record**, and may never appear in `docs/history/reports/early_manual_evaluation.md`.

**Prefer immutable dated model snapshots and never invent one.** When the provider exposes a dated
snapshot, request and record it. OpenAI's catalog currently exposes only the canonical current-
snapshot identifiers `gpt-5.6-sol` and `gpt-5.6-terra`, with no immutable dated variants. The first
answer-quality cohort may therefore use those exact identifiers only while binding the committed
provider-catalog observation, recording both requested and provider-returned IDs for every paid
operation, preserving role-specific settings and response IDs, and stating that provider-side
weights may change behind those names. A returned identifier that differs from the predeclared
catalog identifier invalidates the cohort. The generator and judge remain different predeclared
identifiers; a future dated snapshot opens a new cohort.

**Two different things invalidate a comparison, and they are not the same:**

| | Changed | Consequence |
|---|---|---|
| **Contract change** | a definition in `EVAL_CONTRACT.md`, or a gold entry | earlier runs invalid as evidence about system quality; log in `DEFECTS.md` |
| **New cohort** | prompt text, model identity or settings, `n_results`, `MAX_PRIMARY_DISTANCE`, `MAX_FINAL_SOURCES`, chunking parameters, the corpus snapshot | earlier runs stay valid; they belong to a different cohort |

Runs are comparable **within** a cohort, never across. Raising `MAX_FINAL_SOURCES` from 8 to 12 opens a cohort; it is not a contract edit, because no definition moved. Redefining what counts as a retrieval hit is a contract edit even if no code changes.

## Non-determinism rules

The success criterion is a before-and-after comparison across code versions, so controlling variance is load-bearing rather than housekeeping.

- **Pin the generator identifier explicitly.** Use an immutable dated snapshot when one exists.
  When the provider exposes only a canonical current-snapshot identifier, the narrow catalog-bound
  exception in Run identity applies and its reproducibility limitation must be reported.
- **The judge model is a separate pinned identity from the generator**, recorded independently. If the two are the same string, a generator upgrade silently moves the judge and every faithfulness delta becomes uninterpretable. They must be able to move independently, and in general the judge should not be the model under test.
- **Set every sampling parameter the API exposes and record it** — temperature, top_p, seed, reasoning effort, verbosity — rather than relying on defaults, which are not stable across snapshots.
- **Residual non-determinism is expected and must be measured, not assumed away.** The first
  complete 37-item run is a descriptive baseline and may report exact denominators while stating
  explicitly that generator spread has not yet been measured. Before any later before/after,
  significance, or production-guarantee claim, repeat one fixed subset **five times unchanged**
  and report that spread alongside the comparison. A change smaller than the measured spread is
  not a result.
- **Judge calls carry no conversation state.** One question per call, no shared history, no batching several gold items into one prompt — batching lets one item's judgement contaminate the next.

The fixed ten-item calibration subset is not a preliminary quality gate or a disposable pilot. It
is drawn from the already preserved 37-item cohort only after every answer and canonical
decomposition exists. Calibration locks how semantic dimensions are scored, not whether the
candidate deserves to run or whether results may be reported. If the automatic judge misses its
predeclared agreement thresholds, use manual scoring for the affected dimensions or report them
pending; judge failure must not alter, delay, rerun, or suppress any of the 37 preserved answers.

“Uninterrupted” forbids behavioral intervention, not exact fail-closed recovery. A provider-free
resume may reuse sealed work after a harness stop. If accepting a valid old artifact requires a
harness correction, keep the source root immutable and migrate into a distinct sibling root under
a sealed audit; inner answer payloads, trace evidence, local early-release outcomes, and usage
events must remain unchanged. Never retry an H-item merely because its answer, abstention, or error
is unfavorable. Disclose recovered items and missing latency observations in the public report.

## Define what you test

Every brief must convert the terms it tests into explicit, computable metrics before it can claim to pass. Prose like "accurate," "grounded," "relevant," "good synthesis," or "strong performance" is not an acceptance criterion.

This is not hypothetical. The current `docs/history/reports/early_manual_evaluation.md` reaches verdicts of exactly that form — "High relevance," "Good synthesis," "Accurate citations," "✅ Strong performance" — across seven hand-picked queries, with no numbers, no denominators, and no gold set. It also asserts citation accuracy while printing only chunk IDs and paragraph ranges, never chunk text, so the claim is not checkable from the document even in principle. That file is the specimen this rule exists to prevent recurring, and Brief 6 replaces it.

If a brief tests a behavior, it states the number: k for recall, the threshold that constitutes a hit, the rubric levels a judge may return, the agreement rate that qualifies a judge for use, the spread below which a delta is noise. A criterion that can't be computed can't fail, and a criterion that can't fail isn't testing anything.

### Development sentinels do not hide the cohort

The repeatedly used practical questions `G001`–`G010` are development data, not held-out gold.
A focused item may run first to prove that a changed parser, allocator, trace, citation mapper, or
other measurement boundary works. It may block the broader development run only on a
**predeclared mechanical invalidity**: wrong frozen identity, dirty tree, unintended call or retry,
invalid trace, broken identifier mapping, or cost-safety stop.

Its answer-quality score is never a promotion veto. Once the focused measurement is mechanically
valid, run the complete unchanged practical cohort and report the difficult item inside that
profile, even when it misses a previously used claim-coverage or target-coverage threshold.
Formal quality gates belong to the owner-designed and owner-adjudicated held-out gold contract, its
scoring lock, and any later predeclared comparison criteria—not to one question repeatedly used to
guide repairs. The first complete 37-item answer cohort is descriptive rather than a pass/fail gate.

## Controlled private corpus boundary

The manuscript is a commercial product. "Private" has several distinct, explicitly controlled
contexts; it does not mean "only on one developer machine":

- **Local private runtime.** Source files, extracted chunks, indexes, annotation drafts, and runtime
  bundles may exist in gitignored local directories for development and evaluation.
- **Private hosted runtime.** The complete retrieval corpus may exist on the private Render service
  and persistent disk required to operate the public demo. The public interface must not expose
  that store as a browseable document service.
- **Owner-authorized external annotation.** A declared question batch and the necessary private
  corpus material may be sent to an external annotation model only after the owner explicitly
  authorizes that provider, data scope, and operation. Follow
  `docs/designs/gold_annotation/prompt.md`; keep the assistant blinded to Archivist outputs and
  development results. This narrow authorization is not permission for any other upload or model
  call.

The present held-out cohort does **not** use that prospective workflow. Parts of its annotations
began as historical Claude drafts whose exact model, surface, raw response record, and prospective
blinding evidence were not captured. Retain the owner-adjudicated annotations, disclose those
limits under `archivist.gold_provenance/4`, and do not reconstruct evidence that does not exist.

The hard boundary rules are:

- **No manuscript text is committed to the repository, ever** — not in fixtures, test data,
  example outputs, docstrings, briefs, or logs. `manuscript/`, `output/`, `projects/`, private
  annotation drafts, vector stores, and runtime bundles stay gitignored.
- **Committed artifacts reference the corpus by identifier and hash, never by content.** Chunk IDs,
  paragraph ranges, document names, edition locators, and SHA-256 digests are the allowed binding
  material.
- **Gold questions, strata, Behavior values, and inclusion decisions are owner-authored without
  candidate output.** Model-drafted annotation prose has no authority until the owner verifies and
  adjudicates every field directly against the private corpus. Any claimed blinding or raw-draft
  provenance must be supported by records created at the time, never inferred later.
- **All accepted gold-set annotations are source-verified and consciously adopted or revised by
  the owner.** Accurate AI-drafted wording need not be performatively paraphrased, but committed
  prose must remain a paraphrase rather than copied manuscript text. Raw drafts remain private and
  gitignored.

For public deployment, responses expose generated prose, edition-qualified locations, and only
tightly bounded cited excerpts—never whole chunks. Arbitrary source browsing and source-file
streaming stay disabled. Server-side exposure profile, rate, concurrency, abuse, quotation, and
spend controls are fail-closed and cannot be selected by the client. Development endpoints that
return full text are not public-deployable.

Reader-facing page citations are edition-specific presentation metadata. Every page or location
must name its edition profile (for example, `Typeset PDF (July 6, 2026), pp. 33-35`), and a new
paperback, hardcover, or ebook profile must bind to its own source hash. Locator changes must not
alter retrieval, source ordering, the `[Source N]` contract, or evaluation results. See
`docs/history/designs/public_demo_design.md`.

## Defect log

Log to `DEFECTS.md` whenever:

- a gold entry or metric definition is suspected of having been changed in response to a result
- a presentation-layer change moved a measured number
- corpus-specific logic has leaked into engine code
- a retrieval primitive has been duplicated rather than parameterized
- a reader mode changed retrieval/evidence behavior, or its result was represented as evidence for
  the Essential evaluation cohort without a declared comparison
- a prose model could attach a valid evidence-card ID or citation to factual text that the
  application did not compile from that card
- `full-context-v2` was silently substituted for retrieval, enabled outside its flags, or mixed into
  a retrieval cohort
- a metric's run-to-run spread exceeds the effect being claimed
- manuscript text has entered a committed file
- an H-item was exposed to Archivist or candidate-informed material before the gold lock
- an external or paid call ran without the owner's explicit authorization
- **the brief itself was underspecified and the implementer had to invent a mechanic**

That last one is not a courtesy entry. **A gap in the brief is a defect**, logged the same as a code fault. On the previous project most defects traced to specification gaps rather than to model output, and that pattern only became visible because they were counted.

Use the entry format at the top of that file.

## Language and tooling

| | Pinned | Why |
|---|---|---|
| Language | **Python 3.13** | Matches the ecosystem baseline used across the owner's projects; supported by every relevant package. |
| Deps & venv | **uv** | One tool for install, virtualenv, resolution, and lockfile. Commit `uv.lock`; its SHA-256 goes in every run identity. |
| Tests | **pytest** | |
| Lint & format | **ruff** | |
| Vector store | **ChromaDB, persistent; HNSW `l2`** | The corpus manifest pins the store contract. |
| Embeddings | **`text-embedding-3-small`** | Current, not deprecated, and re-embedding is expensive — no reason to move. |
| Interactive authored response | **`gpt-5.6-sol`, low reasoning, medium verbosity, exactly one no-retry call; ordinary target 500-700 visible answer tokens / 1,800-token API ceiling; broad target 900-1,100 / 2,400-token ceiling** | Applies to every registered generated mode after one shared query-embedding call: currently Professional, Pretty Pink Princess, Baleful Black Baron, and Ruthless Red Realist. `RouteTrait.BROAD_SYNTHESIS` in the existing `QuestionPlan.traits` selects the broad profile; all other plans use ordinary. Targets are advisory and never justify padding. Essential omits this prose call but still uses the embedding provider. |
| Product help | **Application-owned fixed copy; zero provider calls** | `product-help-v1` answers a closed set of direct capability/how-to questions in every reader mode before corpus loading or spend enforcement. A bounded nearest-phrase Damerau-style matcher tolerates one ordinary edit per token, same-letter scrambles, up to three total edits, and limited spacing noise while guarding meaning-changing near-matches and rejecting appended context. It returns no manuscript sources and never substitutes fictional character biography for product truth. |
| Character conversation | **`gpt-5.6-sol`, low reasoning, low verbosity, 12-second timeout, at most 576 output tokens, exactly one no-retry call** | Applies to narrowly classified social/personal turns in every registered generated mode, including future modes added through that registry. Essential is excluded. It receives no manuscript or evidence, writes no historical claims or citations, and falls back locally in the selected character. |
| Formal generation/judging | **Dated snapshots when exposed; otherwise catalog-bound canonical IDs** | Bind the catalog observation plus requested/returned IDs, report the limitation, and keep generator and judge independent. |

### Distance contract

`fixtures/corpus_manifest.json` pins `store.hnsw_space` to **`l2`**, the embedding model to
`text-embedding-3-small`, the collection name, and the embedded chunk count. Runtime corpus
preflight must reject a collection whose configuration disagrees with that manifest. Changing the
space, embedding model, chunking, or distance threshold opens a new cohort and may require a new
index; never infer or silently substitute those values.

## Repository layout

Python source is grouped under `backend/src/archivist/`; Python tests, operational scripts,
`pyproject.toml`, and `uv.lock` live under `backend/`. Use explicit `archivist.<group>.<module>`
imports. The root `.env`, private data directories, `fixtures/`, and private run records stay
at their existing locations. `archivist.config.paths` owns the checkout-root calculation.
See `docs/architecture/project_structure.md` for the task-to-file map and `backend/README.md` for entry points.

The `data_access/` package owns archive file access, shared folder/collection naming, prepared
passage loading, and the usage ledger. Use `archivist.data_access` imports. Keep file I/O in
`archive_files.py` and shared naming in `archive_names.py`; preserve existing API field names
and runtime data locations when reorganizing source modules.

`services/archive_details.py` owns archive-description loading/saving, the built-in summary,
and listing. Existing `web_project.py` entry points supply configured paths and callbacks;
keep startup configuration there and avoid importing it back into the details module.

`services/archive_setup.py` owns existing upload handling, available-ID selection, book-index
detection, and document preparation. Its service entry points supply the projects directory,
clock, and manifest-saving function. Keep parsing/chunking in the shared document helpers and
embedding separate; this organization does not authorize expanding the deferred upload stack.

`services/search_indexing.py` owns the existing embedding workflow and provider-error messages;
`services/archive_search.py` owns the ordinary and semantic-only archive retrieval entry points.
Keep their service entry-point signatures stable. `web_project.py` supplies configured paths,
the embedding model, client factories, and callbacks without invoking them early. Preserve
batch size, filtering, usage tracking, and trace hashes. Custom index rebuilds use a new
collection and atomically publish `search_collection` only after verifying all passage IDs;
never delete the active collection at the start of a rebuild. Failed builds leave the previous
manifest intact. Readers resolve the active pointer, falling back to the original name for
older archives. Built-in corpus promotion retains its separate identity checks.
Neither module imports the service back into itself. Retrieval primitives stay in the shared
core; the built-in answer pipeline keeps its own preflight/coordination. Do not conflate the
vector search index with book-index entry generation or expand either feature during a move.

`services/book_index.py` owns candidate terms, existing-book-index lookup, and web entry
generation. Its three `web_project.py` entry points retain their signatures and supply loaders,
semantic search, existing-index search, the provider factory, and tracked response creation.
Keep shared matching/context selection in the retrieval core and prompts/model settings with
their existing owners. Preserve filtering, ordering, limits, conditional existing-index use,
usage operation, and error order. This module does not import the service back into itself;
moving the earlier development tools does not activate or expand Index Assistant Mode.

`services/conversation_context.py` owns bounded history, resolver-input preparation, and the
existing local/provider-backed follow-up resolvers. Keep resolver selection and the placement of
corpus checks in `web_project.py`, and pass the provider client factory without constructing it early. Preserve
the prompt, limits, user-text provenance, no-retry behavior, and cost-error propagation when moving code.

`services/answer_materials.py` loads answer material, gathers trace identities, and calls the
shared corpus checker. It returns `AnswerMaterials`, including a possibly failed integrity
result; that record is not a certificate that checks passed. The standalone readiness operation
retains its missing-manifest exception and avoids the question-only passage-file hash read.
The question path passes missing manifest information to the checker as before. Preserve file
selection, access/error order, object identities, trace fields, and the preflight timing boundary
(checker only). `web_project.py` supplies configured paths/loaders/checker and retains early
answers, progress events, resolver/strategy selection, and provider creation decisions. The new
module does not import the service/API or duplicate integrity rules.

`answering/answer_run_details.py` owns the four generation-report builders. The service imports
the help/prepared builders; the current workflow imports the authored/character builders.
Keep reporting field names/values and metadata fingerprints stable;
strategy, length, validation, and fallback decisions remain with their existing owners. These
helpers describe supplied outcomes and do not independently establish historical accuracy.

`answering/retrieved_answer_workflow.py` owns the current retrieval-authored workflow, including
its narrow character-social branch, answer-length selection, provider deadlines, and fallbacks.
`web_project.py` delegates material loading/checking to `services/answer_materials.py` and retains
resolver/strategy selection, product help, prepared answers, and startup configuration.
It calls `run_retrieved_answer` by its implementation name and supplies the client factory
without invoking it early. Keep the historical `application_compiled` request option unchanged;
an internal function name is distinct from an API field or recorded policy identity.
The workflow uses the shared retrieval core and does not import the service or API. Preserve
cost-stop propagation, one-call/no-retry behavior, source ordering, and progress events. Tests
replace workflow dependencies in their owning module; keep assertions and fake behavior intact.

`api/development_sources.py` owns full-text development source payloads, citation labels, and
display grouping. `development_routes.py` imports its builder directly; `web_project.source_payload`
remains for existing repository callers. Import other presentation helpers from their owner.
Keep the module independent of application setup and preserve
source numbering. Public source disclosure remains in `api/public_sources.py`; do not substitute
the unrestricted development builder on the public path or turn display grouping into retrieval.

`api/web_api.py` remains the server entry point and exposure selector. Development routes,
preflight, and dispatch live in `api/development_routes.py`; public routes, middleware,
readiness, spend/disclosure checks, and request state live in `api/public_routes.py`.
`api/answer_options.py` owns the shared answer predicates, feature flags, mode metadata,
and strategy-availability check. Neither route module imports the other or `web_api`.
Keep development registration order and public fallback order stable. Each public app gets
its own request gate; the existing development app remains a singleton at the entry point.
Retained compatibility imports in `web_api` support known repository callers. New code should
import the owning module; replace/mock dependencies in that owner. Do not restore unused
reexports merely to reproduce the old module's namespace. Keep test assertions intact when
updating replacement locations.

`api/request_models.py` owns incoming request fields, defaults, and validators, keeping the
development/public models distinct. `api/progressive_delivery.py` owns stream framing,
heartbeats, safe errors, timing, retained worker tasks, and gate-lease cleanup. Existing
`web_api` names with repository callers remain available through direct imports. Keep route preflight and disclosure
checks in the respective route modules and exposure selection at the entry point; neither
extracted module imports the application back into itself. Preserve request contracts, ordered stream messages,
the existing timing logger/payload, and release a public slot only after worker and stream
both finish. A browser disconnect must not cancel an already-running answer worker.

Frontend components have individual files grouped by feature. `frontend/src/App.tsx` owns
startup; `frontend/src/conversation/ConversationScreen.tsx` coordinates the page. Within that
feature, `components/` holds its visual pieces and `behavior/` holds conversation state,
request coordination, and supporting rules. `behavior/useConversation.ts` owns the request/retry
lifecycle. Keep shared helpers
near their feature and use direct imports. Earlier tools under `frontend/src/archive-tools/` remain
outside the current App navigation. See `docs/architecture/frontend_components.md`.

Name frontend components for the UI role they render: `*Screen` for a complete view, `*Panel`
for a section, `*Card` for an individual item, and specific names such as `*Button`, `*Banner`,
`*Header`, `*Select`, `*Indicator`, `*Sheet`, or `*Drawer` for smaller pieces. Keep component
exports and filenames aligned. `App.tsx` and `main.tsx` retain their conventional root/startup
names; hooks use `use*`, and non-rendering `.ts` modules use responsibility names without UI
suffixes. Backend modules likewise describe their service, data, or HTTP responsibility.

Use `handle*Submit` for form-event handlers, `submitQuestion` for the conversation action, and
`requestAnswer`/`streamAnswer` for HTTP delivery. The older archive-tool screens live in
`frontend/src/archive-tools/`; `projects/` is reserved for private runtime material and is ignored
by Git. Appearance definitions live in `appearance/themes.ts`, while existing theme IDs,
the `data-vibe` CSS attribute, event strings, request fields, and persisted keys remain stable.

`frontend/src/api/ndjson.ts` decodes progressive HTTP bodies into JSON values. Keep UTF-8 buffering,
line/frame limits, ordered awaited callbacks, cancellation on errors, and reader-lock release
there. `api/client.ts` owns protocol validation and request handling; `conversation/behavior/answerDelivery.ts` owns
the saved delivery preference and waiting-time formatting. The API layer does not import conversation
presentation helpers.

Do not rewrite frozen Git-path allowlists, sealed artifacts, or historical measurements to
make them resemble the new layout. Source hashes change when files/imports move; this tree
must never be relabeled as an unchanged frozen candidate. The existing root virtual environment
may be reused through `UV_PROJECT_ENVIRONMENT`; normal new setup creates `backend/.venv`.

## Offline verification

From the repository root, the current complete offline verification sequence is exactly:

```powershell
uv run --project backend ruff check backend/src backend/tests backend/scripts
uv run --project backend pytest backend/tests
Set-Location frontend
npm run test:delivery
npm run test:modes
npm run test:onboarding
npm run test:settings
npm run test:conversation
npm run build
Set-Location ..
```

These commands must not make OpenAI calls or require an API key. Run the smallest focused tests
while iterating, then this complete sequence before handing off a broad backend/frontend change.
Keep the backend suite and frontend build sequential: API tests can serve `frontend/dist/assets`,
which Vite temporarily replaces during a build. Running them together can cause a spurious
missing-assets failure.
The settings, onboarding, and conversation suites mount React in jsdom with mocked API responses
and streams; keep them offline. Stateful
frontend refactors should preserve both existing turn snapshots and future-setting behavior.
If the suite cannot run because of an environment or filesystem failure, report that distinction;
do not describe an unrun check as passing. Live Render/Cloudflare behavior, paid model behavior,
and provider streaming require separately authorized smoke tests and are not proven offline.

## Project skills

Archivist-specific workflows live in `.agents/skills/`, with distinct `archivist-` names.
Use them for matching answer investigations, change verification, or deployment tasks; they
do not make those workflows mandatory for unrelated work. Each skill must work from the
repository without depending on an owner's personal skill installation. Keep standing rules
here and detailed commands in their maintained guides rather than duplicating them in skills.
The skill map and personal/project distinction live in
`docs/architecture/project_structure.md#project-skills-and-personal-skills`.

## Documentation duties

Documentation is organized by purpose and status. Start at `docs/README.md`: current operating
guides live under `docs/guides/`, maintained explanations under `docs/architecture/`, pending
proposals under `docs/designs/`, and dated decisions under `docs/history/`. The development
journal is `docs/history/BLOGNOTES.md`. Keep the `docs/` root limited to its README and purpose
directories; do not accumulate loose reports or compatibility pointer pages there. Human-written
evaluation accounts live under `docs/history/reports/`; generated result/cost files live under
`docs/evidence/`. The optional annotation prompt is `docs/designs/gold_annotation/prompt.md`.
Preserve sealed artifact and canonical prompt contents. An authorized documentation relocation
may move files and rebase narrative Markdown links, while keeping observations, historical
commands, recorded identities, and frozen Git-path allowlists intact. Verify content hashes for
artifacts and prompts, update live consumers, and distinguish their new paths from historical
paths recorded in old manifests. A report about a sealed run is not itself automatically a
hash-bound run artifact; assess that distinction before treating its location as immutable.
When moving ordinary documentation, update relative links and distinguish historical commands
from instructions for the current checkout. Keep the root README focused on current navigation
and setup, with historical measurements linked from the history index.

### Readable source-file introductions

Maintain a short introduction at the top of meaningful handwritten application files, tests,
scripts, stylesheets, and comment-capable configuration files. Add it for new files and update
it when responsibilities change:

- **Plain language:** explain the job the file does, why the application needs it, and where it
  fits in the user's question or another operation. Use familiar words and explain necessary terms.
- **Technical role:** retain the important interfaces, data structures, algorithms, and limits
  that a programmer needs to understand. Describe actual guarantees without overstating them.
- Use a Python module docstring before imports, a leading block comment in TypeScript/React,
  or the appropriate comment syntax for styles/configuration. Preserve shebangs, encoding
  declarations, license notices, and the HTML doctype. JSON and lockfiles need no added header.
  Usually five to twelve lines are enough; preserve useful existing notes and keep the header in
  sync with the code. Describe what tests check and what tools read/write or call externally;
  distinguish historical evaluation tooling from the current product path. Do not replace
  substantive explanations with generic boilerplate.
- Do not modify generated files, canonical prompts, sealed artifacts, or locked contracts just
  to apply this convention. Empty package markers do not need artificial explanations.

See `docs/guides/file_introductions.md` for examples. The owner's learning goal includes technical
understanding; plain language complements the technical explanation rather than removing it.

### Keeping documentation synchronized

Keep documentation synchronized as part of the change, not as a later archaeology project:

- update `README.MD` when setup, public behavior, modes, architecture, or verification commands
  change;
- update `ROADMAP.md` when a milestone changes status, ordering, dependency, or acceptance gate;
- append `docs/history/BLOGNOTES.md` for major development decisions, measurements, launches, reversals, and
  lessons worth preserving for the eventual public account;
- update `DEFECTS.md` for contract changes, contamination, privacy failures, cohort mistakes,
  underspecified mechanics, and resolved defects; and
- update the narrow design or runbook document that owns a changed protocol. Keep `AGENTS.md` for
  durable operating rules rather than daily chronology.

Documentation claims must match code and committed artifacts. Do not copy manuscript text, private
prompts, credentials, or raw external-model drafts into documentation.

## Settled — do not re-litigate

These are decided. A brief may note a consequence, but may not reopen the question.

- **Do not rebuild the code.** It is modular and reasonably clean. The remaining measurement gap is
  not evidence that a rewrite would help; a rebuild produces equally unmeasured code.
- **The completed first baseline is immutable.** The highest-leverage next measurement action is a
  new-cohort decomposition-instrument repair; do not rerun the baseline or tune retrieval against
  its held-out questions.
- **The gold set is the first artifact** and the input to all three measurements.
- **Optimize for this manuscript; keep the plumbing corpus-agnostic.**
- **Answer Mode reaches done without Index Mode.**
- **Frozen V26 Essential is the neutral evaluated retrieval baseline.** Current RAG
  `retrieval-authored-v5` Essential is the direct-evidence product default and omits prose
  generation, but its shared hybrid retrieval makes one embedding call. It has no paid quality or
  performance cohort. Reader-mode or new-policy results do not become evidence for the frozen
  baseline without their own declared cohorts and checks.
- **`full-context-v2` remains a disabled, separately versioned experiment.** It is not a silent
  fallback, retrieval improvement, or substitute evaluation arm. Its generative scope is
  incompatible with Essential and the API rejects that combination.
- **`[Source N]` is the common reader-facing citation contract for evidence-bearing answers.**
  Retrieval-authored answers map model-returned opaque support IDs to it locally; the narrow
  character-social route has no evidence or citations; explicit v1/V26/V27 generation retains its historical model-facing form;
  `full-context-v2` uses validated stable chunk IDs internally and remaps them locally.
  Human-readable labels remain presentation.
- **Perspective changes are prospective.** The header, composer, Settings, and turn mode labels
  reuse one chooser, but selecting from any of them changes only future answers. A turn's displayed
  mode/facets/appearance and retry behavior remain bound to the snapshot that produced it; never
  rewrite historical provenance to mirror the current chooser state.
- **The generic multi-project stack is deferred**, not deleted. Do not extend it incidentally while
  working on the single-corpus product or its evaluation.
