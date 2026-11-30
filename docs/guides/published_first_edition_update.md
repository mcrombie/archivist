# Published first-edition corpus preparation — 2026-11-03

> **Purpose and status:** Maintained operating guide. Dated deployment and corpus records apply to their stated checkpoints.
> See the [documentation index](../README.md) to distinguish current guidance from historical evidence.

Status: the owner-authorized embedding run and private bundle verification are complete.
Production activation still requires separate owner authorization. The active July corpus and
live service have not been replaced. No historical
evaluation cohort was rerun, edited, or relabeled. This is a new corpus identity, with no new
answer-quality or latency claim.

## Verified replacement bundle

The authorized operation made exactly ten requests for all 480 chunks using
`text-embedding-3-small`, with automatic retries disabled. Provider-reported usage was 216,614
input tokens. The dedicated ledger records **$0.00433228**, below the **$0.01** authorization,
with ten priced events and zero unpriced events. This is cost calculated from actual reported
usage and the verified standard rate, not an account-invoice reconciliation.

| Release artifact | Value |
|---|---|
| Private archive | `runtime/corpus-staging/published-first-edition-2026/published-first-edition-runtime.tar.gz` |
| Archive bytes | 3,254,926 |
| Archive SHA-256 | `522f0e17c8f4f6d2925bfcbb3162a127a4e7b24b7a7eaca30c716a1f89e4d5de` |
| Completed manifest SHA-256 | `11903e326a883ebb92e221cd738b72e5647f986b7dd62091e52ec62ed5bef9ce` |
| Completed locators SHA-256 | `f77a37bc80e094cfffd703e8e0785a211c7b9cff9bf89e587c9d6ac03aceb380` |
| Chroma collection / vectors | `manuscript` / 480 |
| Vector dimensions / distance | 1,536 / L2 |

The archive was extracted into a fresh verification directory. All 480 persisted vectors match
the float32 hashes of the provider responses; IDs and complete text metadata match the chunks
and manifest, and all 480 locators match the final manifest. Only one collection and the three
intended output files are present. Source documents, PDF, reconstruction provenance, usage
ledger, and unrelated collections are excluded.

The public app passed local `/api/live`, `/api/health`, `/api/config`, and `/api/version` checks
against the extracted release. It reported 480 searchable/embedded chunks and schema 5 with the
correct manifest hash. The prepared overview returned its two published-edition citations with
the existing excerpt limits. Provider-client construction was blocked during this smoke test;
no additional API requests occurred. Final Ruff passed and pytest passed **1,722 tests with one
intentional live-test skip**. The three frontend suites and production build passed in the
preceding provider-free phase; the embedding phase changed no frontend code.

One preservation incident was detected and repaired: importing the interactive integrity module
from the bundle tool opened the legacy local Chroma store and added two `acquire_write`
bookkeeping rows. No corpus table or vector file changed. The original SQLite file was restored
byte-for-byte from the preserved copy. The bundle tool now uses the existing offline index
checks, and a fresh-process regression test rejects any Chroma open during its import. All 119
protected files again match their original hashes. The diagnostic database and first archive
are retained privately; only the archive hash above identifies the final release. Render was
never contacted or changed.

The text-free release evidence is
[`evidence/published_first_edition_release_2026-11-03.json`](../evidence/published_first_edition_release_2026-11-03.json).

## Source and private artifacts

The only textual authority is `Cradle_Revised_Final_Proof_10_26_2026_with_colophon.pdf`:
630 physical pages, 432 × 648 points, 48,027,813 bytes, SHA-256
`72e41e8df4c35455419c16b3433d7f21ebf9420d385e7a322efc2b594430ccf4`.
Preparation rejects any other file before extracting text.

Private working directory: `runtime/corpus-staging/published-first-edition-2026/`.

- `previous/`: preserved manuscript, complete local Chroma store (including unrelated collections),
  chunks, July manifest and locators, and the existing runtime archive.
- `preserved_identity.json`: pre-change commit and hashes of active corpus/index and historical
  fixtures/evidence. Parent commit: `22a7cda4bf1daa9d77b2f1bdff6f21fff6990465`.
- `prepared-04/`: final unembedded publication candidate. `manuscript/` has 28 chaptered documents;
  `output/` has chunks, corpus manifest, text-free edition locators, and private paragraph/page
  provenance. The stage also retains classified source lines, reconstruction events, and reports.
- `prepared-05/`: independent repeat preparation for byte-for-byte reproducibility checks.
- `embedding-run-01/`: completed, authorized index and final manifest/locators, dedicated usage
  ledger, request intents, and text-free provider receipts with private vector hashes. The original
  unembedded stage is retained. Never replay `run_authorized_embedding.py` or reuse this run ID.
- `bundle-verification-02/`: extracted final archive used for offline readback and public-app smoke
  checks; it is a disposable validation copy, not the production target.
- Earlier `inspection-*` and `prepared-*` directories are retained diagnostic iterations.

All these directories are ignored by Git. Only code, synthetic tests, a text-free reconstruction
decision ledger, and documentation belong in Git. Neither the PDF nor extracted passages, vectors,
private reports containing source lines, or runtime archives belong in Git or a public release.

## Extraction contract and checks

The adapter is deliberately bound to this one PDF and PyMuPDF 1.28.0. It uses the outline for section
starts, visible headings for title wording, geometry and indentation for paragraphs, font sizes
and separator rules for footnotes, and image positions for captions. It removes running heads and
page numbers. Footnotes appear at their reference as `[Footnote N: …]`, following the existing DOCX
corpus convention. One note continues onto the next page; both pages are included in provenance.
No editorial corrections or modernizations are made.

Line-ending hyphens are joined or retained only with an unbroken spelling in the same PDF or a
source-bound reviewed decision. URL continuations require review. The 714 explicit decisions in
`fixtures/published_pdf_review.json` identify the exact adjacent source lines by hash, action,
basis, and physical page. This is assistant review, not owner adjudication. The full private
contexts remain in the stage. Changed, unused, invalid, or unresolved decisions fail preparation.
The explicit decisions comprise 341 discretionary-hyphen joins, 136 retained hyphens, and 237
URL-wrap joins. All were rechecked for exact source-line identity before embedding; none remains
unverified or unresolved in the ledger.
The other 2,269 reconstruction decisions have same-PDF spelling evidence. These checks remove
unresolved mechanical cases; the ledger remains available for inspecting the typography-dependent
decisions. They do not assert independent human proofreading of every sentence.

The retrieval scope is unchanged: Introduction, Prologue, Chapters 1–20, Epilogue, Afterword, and
Appendices A–D. The former standalone geological-formation document is absent. Geological content
actually printed in the Introduction and Prologue remains. The 22 captions within substantive
sections remain eligible, as they were in the old corpus. Physical pages 1–10 and 510–630 are
excluded, including bibliography, illustration documentation, index, colophon, and other excluded
front/back matter. Blank pages within the retained range add no text.

The existing four-paragraph/one-paragraph-overlap chunker and its rhetorical boundary handling
are unchanged. Preparation produces:

| Check | Result |
|---|---:|
| Substantive documents | 28 |
| Reconstructed paragraphs | 1,434 |
| Eligible chunks | 480 |
| Footnotes, each with one definition and reference | 627 (2–628) |
| Accounted substantive source lines | 14,491 |
| Physical pages checked for complete raw glyph accounting | 499 |
| Source-bound page locators | 480 |
| Reconstruction decisions / unresolved | 2,983 / 0 |
| Byte-identical files in repeat preparation | 35 |
| Provider calls / embedded records | 0 / 0 |

Chunks SHA-256:
`d0f5abef87de521f11458011d317a27eaaf4a9367ce227a95f9771338c1b959d`.
The verifier accounts for every substantive line exactly once, reconstructs each paragraph and
footnote from recorded decisions, checks glyph preservation against raw PDF spans, and checks
each chunk against its paragraph range. All new/revised text comes from this verified source;
the old DOCX contributes no replacement wording. Every paragraph is covered by the chunker.

The baseline comparison finds 20 exact unchanged chunk texts, 460 new or text-different chunk
texts, and 461 old-only chunk texts. These are byte/text identity counts, not counts of substantive
editorial changes: wrapping, paragraph boundaries, and notes can change a chunk hash. The three
old standalone geology chunks and that document identity are absent from the candidate. All 119
protected active-corpus/index and historical-evidence files retain their pre-change hashes.

The manifest records PDF identity, review hash, extractor version, code hashes with normalized
checkout newlines, and the existing ingest settings. Its `ingest_commit` records the working
tree's parent HEAD; the additional preparation-code hashes identify the actual implementation
under review. Reproduction requires the same source, code, review decisions, dependency versions,
and parent commit; a later commit intentionally changes manifest provenance.

Printed labels are verified independently through pypdf's PDF page labels: physical 11–13 are
xi–xiii; physical 15 is printed 1; Arabic labels are physical page minus 14. Representative visual
checks cover the Prologue, early/middle/final chapters, Epilogue, Afterword, and all four appendices.
The existing prepared overview remains supported by Introduction chunks `05_Introduction_001`
and `05_Introduction_002`; its citations resolve and its paraphrase passes the public overlap
guard. It required no answer or mode change.

## Reproduce without provider calls

Install the optional preparation dependencies with `uv sync --project backend --group corpus`. Set `$pdf` to the
authoritative local PDF and choose fresh stage directories. A verified `cl100k_base` tokenizer
cache must already exist; token accounting refuses to download implicitly. If needed, initialize
the cache once with `tiktoken.get_encoding('cl100k_base')` after setting `TIKTOKEN_CACHE_DIR`.
That downloads only public tokenizer data, sends no manuscript text, and incurs no API charge.

```powershell
$stage = 'runtime/corpus-staging/published-first-edition-2026/prepared-new'
$env:TIKTOKEN_CACHE_DIR = (Resolve-Path 'runtime/corpus-staging/published-first-edition-2026/tokenizer-cache').Path
uv run --project backend --group corpus python backend/scripts/prepare_published_corpus.py $pdf --target $stage
uv run --project backend --group corpus python backend/scripts/build_edition_locators.py $pdf `
  --chunks "$stage/output/chunks.json" --manifest "$stage/output/corpus_manifest.json" `
  --provenance "$stage/output/page_provenance.private.json" --output "$stage/output/edition_locators.json"
uv run --project backend --group corpus python backend/scripts/verify_published_corpus.py $pdf $stage `
  --repeat 'runtime/corpus-staging/published-first-edition-2026/repeat-new'
```

The complete offline sequence remains the one in `AGENTS.md`: Ruff, pytest, frontend delivery and
modes tests, and the frontend build. The onboarding suite was also run. Full pytest validation
uses a separate Git worktree with a copy of the preserved corpus/index because Chroma may write
when opened. Windows sandbox restrictions required normal-permission test processes for pytest
temporary directories and esbuild child processes. No API key or live-test opt-in is required.

Final results: Ruff passed; **1,721 pytest tests passed, one live test intentionally skipped**;
`test:delivery`, `test:modes`, `test:onboarding`, and the frontend production build passed.
The seven pytest warnings are framework deprecations. The text-free preparation summary is in
[`evidence/published_first_edition_preparation_2026-11-03.json`](../evidence/published_first_edition_preparation_2026-11-03.json).

## Completed embedding operation and reproduction boundary

Use complete re-embedding with the existing `text-embedding-3-small`, 1,536 dimensions, L2,
`manuscript` collection, and batches of 50. No cross-edition vector reuse was added.

| Planned input | Value |
|---|---:|
| Eligible chunks | 480 |
| Exact local `cl100k_base` input-token count, including chunk overlap | 216,614 |
| Largest chunk | 938 tokens |
| Requests | 10 |
| Automatic retries | 0 |
| Price per million input tokens | $0.02 |
| Estimated complete run cost | $0.00433228 |
| Owner-authorized run ceiling | $0.01 |
| Recorded cost from actual provider usage | $0.00433228 |

The price is the standard embedding rate in the [OpenAI pricing documentation](https://developers.openai.com/api/docs/pricing),
checked for this preparation. Reconfirm it when authorizing a later run. Ordinary batches here are
requests with multiple inputs, not the asynchronous Batch API. The builder requires an explicit
positive `--max-cost-usd`, checks the entire token plan before creating a provider client, and
disables SDK retries. The authorized execution additionally applied the existing strict request
cost scope across the entire operation, checking conservatively projected cost before each call
and recording actual usage before admitting the next. Its guard rejected any changed model,
input batch, additional request argument, or replay. It also retained the existing monthly-budget
gate in a dedicated $0.01 ledger. A failed
or interrupted run must not be silently repeated; reconcile recorded usage before a new approval.

**The authorized run is already complete; the commands below are a procedure, not permission to
repeat it. Any new paid run requires a new authorization.** Copy the
prepared stage to a fresh `embedding-run-01/` first, preserving the unembedded original. Use a
dedicated private usage database through `ARCHIVIST_USAGE_DB` and retain it with the run.

```powershell
$run = 'runtime/corpus-staging/published-first-edition-2026/embedding-run-01'
uv run --project backend --group corpus python backend/scripts/build_staged_index.py "$run/output/chunks.json" `
  "$run/output/corpus_manifest.json" "$run/chroma_db" --batch-size 50 --max-cost-usd 0.01
```

The builder verifies the persisted IDs, text metadata, vectors and L2 configuration before setting
the staged manifest's embedded count. That changes the manifest hash: retain the pre-embedding
locator file under a diagnostic name and regenerate `output/edition_locators.json` with the same
PDF/provenance and new manifest. Rerun the offline verifier without `--repeat`. Then build:

```powershell
uv run --project backend python backend/scripts/build_public_runtime_bundle.py --source-root $run `
  --output 'runtime/corpus-staging/published-first-edition-2026/published-first-edition-runtime.tar.gz'
```

This copies only the verified `manuscript` collection, chunks, manifest, locators, and bundle
identity. It excludes source documents, PDF, private reconstruction provenance, and other local
collections. The builder refuses an unembedded corpus. The replacement bundle identified above
contains the authorized provider vectors; synthetic test vectors never entered the publication
stage.

## Production activation and rollback — separate approval

1. After successful embedding, preserve the exact source commit, lockfile, completed private
   bundle and SHA-256, final manifest/locator hashes, token usage, and pre-deployment settings.
   Confirm the actual running Render commit and current bundle identity then; the local parent
   commit is not evidence of the live deployment's commit.
2. Obtain separate production approval. Preserve the currently running code and disk contents.
   Confirm enough free space for both editions on the persistent disk.
3. Upload the private archive to a new versioned directory under `/var/data/releases/`, verify
   its SHA-256, and extract there. Do not extract over the active `output/` or `chroma_db/`.
4. Deploy the reviewed compatibility code and point `ARCHIVIST_DATA_ROOT` at that complete release
   directory. Remove an obsolete explicit `ARCHIVIST_EDITION_LOCATORS_PATH` override or point it
   at the same release's `output/edition_locators.json`. Preserve the existing usage ledger by
   explicitly keeping `ARCHIVIST_USAGE_DB` at its current path (normally
   `/var/data/runtime/usage.sqlite3`); switching corpus roots must not reset spend limits.
5. Run provider-free `/api/live`, `/api/health`, `/api/config`, `/api/version`, exposure checks,
   and representative locator checks. Expect 480 embedded/searchable chunks, the final staged
   manifest hash, and `Published First Edition (2026)` citations. A new publication reports
   runtime identity schema 5 with null historical frozen-candidate fields; it makes no July
   evaluation claim. Paid answer smoke tests require their own authorization.
6. On failure, restore the prior deployment commit, data-root and locator settings together and
   restart. Keep the same usage-ledger path. The preserved old release and July manifest/locator
   fixtures remain valid for rollback; do not relabel new data as the old identity. Verify old
   health/config/version before reopening the service.

Embedding and matching-bundle verification have succeeded. Production activation, production
readiness, and any paid answer smoke test remain separate approval gates. Deployment must use
the reviewed compatibility code and locked dependencies, select the matched data-root/locator
pair, preserve the existing usage-ledger path, and confirm disk space and Linux/Render operation.
Those production conditions have not been tested by local readiness checks. Historical quality
and latency results do not measure this new edition. Retrieval ranking, prompts, model/mode
choices, historical gold sets, and measurement definitions were not changed.
