# Archivist history and preserved evidence

**Purpose:** Explain what earlier documents represent and connect their old paths to today's code.
**Status:** Maintained navigation around historical records. Original claims apply to their stated
candidate, corpus, and date; this index does not establish current production state.

## Original briefs and decisions

| Record | How to read it |
| --- | --- |
| [Brief 0](briefs/B0_project_brief.md) | Original goals and project framing; later decisions may supersede it. |
| [Brief 1](briefs/B1_unify_answer_mode.md) | The original shared-retrieval refactoring brief. |
| [Evidence-planned RAG](designs/rag_next_optimization_design.md) | The V1–V26 development design, superseded as the product default. |
| [Full-context strategy](designs/full_context_answer_strategy_design.md) | Original design for the implemented, default-disabled experiment. |
| [Public demo](designs/public_demo_design.md) | Original disclosure/edition design and dated implementation observations. |
| [V27 latency optimization](designs/latency_optimization.md) | An unpromoted, superseded experiment; its proposed paid comparison was not run. |
| [Gold-set authoring](protocols/gold_set_authoring.md) | Protocol used while preparing the subsequently locked and evaluated set. |
| [Persona evaluation](protocols/persona_evaluation.md) | The closed v3 plan; its paid commands are not an active work plan. |

## Notes, writing, and README history

| Record | How to read it |
| --- | --- |
| [Development journal](BLOGNOTES.md) | Ongoing dated journal; older entries remain statements about their own time. |
| [Project notes](notes/project_notes.md) | A retained project snapshot, including old uses of “current.” |
| [Previous README product/maintenance notes](notes/readme_product_snapshot_2026-11-28.md) | Detailed product, deployment, corpus, and verification descriptions extracted during organization. |
| [Roadmap before consolidation — November 29](notes/roadmap_snapshot_2026-11-29.md) | Full completed refactoring checkpoints, earlier workstream sequence, evaluation accounts, and publication criteria. “Next” refers to the recorded checkpoint. |
| [Structure guide before consolidation — November 29](notes/project_structure_snapshot_2026-11-29.md) | Detailed migration rationale and per-step test counts; use the maintained project map for today's reading path. |
| [Evaluation/production history](reports/evaluation_history.md) | The detailed results, commands, limitations, and recovery chronology formerly in the root README. |
| [Evaluation article draft](writing/blog_archivist_evaluation_draft.md) | Unpublished narrative; not the source of truth for a measurement. |

## Evaluation records, protocols, and preserved artifacts

These now have homes according to their purpose. Artifact and canonical prompt contents were
preserved exactly; moved narrative reports only needed relative-link updates. Read the status
here before interpreting original future-tense language or commands. Start with the
[experiment index](reports/evaluations/README.md) for the grouped evaluation documents.

| Record | Status and limits |
| --- | --- |
| [Locked measurement contract](../../EVAL_CONTRACT.md) | Defines the formal measurement rules; not a new task list. |
| [Early informal evaluation](reports/early_manual_evaluation.md) | An early qualitative report with the limitations documented in AGENTS.md; not the formal baseline. |
| [Pilot intake](protocols/gold_set_pilot_intake.md) | Historical development/calibration ledger, permanently ineligible as held-out evidence. |
| [Development cost lineage](../evidence/costs/development_cost_lineage.md) / [JSON](../evidence/costs/development_cost_lineage.json) | Generated historical cost records. |
| [V3 evaluation](reports/evaluations/retrieval-authored-v3/protocol-and-results.md) | Terminal timeout diagnostic; do not resume. |
| [V4 runbook snapshot](reports/evaluations/retrieval-authored-v4/runbook.md) | Original pre-run instructions. Its “no live result” line is historical: the later standing rules record the cohort as completed and sealed. |
| [Product latency smoke](reports/evaluations/product-latency-smoke/protocol-and-results.md) | Completed and sealed three-question diagnostic; not a general latency guarantee. |
| [Production-performance protocol/report](reports/evaluations/production-performance/protocol-and-results.md) | Completed August 11 cohort for its recorded deployed commit. |
| [Production public report](../evidence/production-performance-v1-2026-08-11/public-report.md) / [JSON](../evidence/production-performance-v1-2026-08-11/public-summary.json) | Retained result artifacts for that cohort. |
| [Publication preparation](../evidence/published_first_edition_preparation_2026-11-03.json) / [release preparation](../evidence/published_first_edition_release_2026-11-03.json) | Retained November 3 artifacts; not proof of later production activation. |
| [Canonical annotation prompt](../designs/gold_annotation/prompt.md) | Optional future protocol, not used to establish prospective blinding for the current cohort. |

The [standing rules](../../AGENTS.md#current-priorities-and-answer-surfaces) and
[roadmap](../../ROADMAP.md) record later dispositions without rewriting those earlier records.
Locked inputs in `fixtures/` and private completed run records in `runtime/` remain in place.
No corpus passages or private run outputs have been copied into this documentation.

## Translating old source references

Historical commands refer to the checkout used at the time. The table helps you locate related
code today; it is not permission to replay a historical evaluation with the new code.

| Old reference | Current location |
| --- | --- |
| `frontend/src/App.tsx` | Startup remains there; the conversation is now in `frontend/src/chat/ConversationScreen.tsx`, with child components in feature folders. See the [frontend guide](../architecture/frontend_components.md). |
| `frontend/src/api.ts` | `frontend/src/api/client.ts` |
| `frontend/src/chat/QuestionMode.tsx` | `frontend/src/chat/ConversationScreen.tsx`; `submit`, `askQuestionNow`, and API `askQuestion` are now `handleFormSubmit`, `submitQuestion`, and `requestAnswer`. |
| `frontend/src/projects/` | Earlier UI tools now live under `frontend/src/archive-tools/`, with explicit `Screen` names; see the [frontend naming guide](../architecture/frontend_components.md#names-tell-you-what-kind-of-file-you-are-opening). |
| `frontend/src/appearance/vibes.ts` | `frontend/src/appearance/themes.ts`; runtime theme identifiers are unchanged. |
| `src/web_api.py` | `backend/src/archivist/api/web_api.py` |
| `src/web_project.py` | `backend/src/archivist/services/web_project.py` |
| `src/retrieval.py` | `backend/src/archivist/retrieval/retrieval.py` |
| `src/rag_pipeline.py` | `backend/src/archivist/answering/rag_pipeline.py` |
| `src/public_sources.py` | `backend/src/archivist/api/public_sources.py` |
| `scripts/<name>.py` | `backend/scripts/<name>.py` |
| `tests/<name>.py` | `backend/tests/<name>.py` |
| `pyproject.toml`, `uv.lock` | `backend/pyproject.toml`, `backend/uv.lock` |

Other backend modules keep their filenames inside the responsibility groups listed in the
[project map](../architecture/project_structure.md). Use the [backend guide](../../backend/README.md)
for current launch/import commands. Frozen Git-path allowlists intentionally retain the old paths
for their original commits; they are not filesystem lookup tables for the current application.

The former root `BLOGNOTES.md` is now [the development journal](BLOGNOTES.md), and the root
`B0_project_brief.md` and `B1_unify_answer_mode.md` are now under `docs/history/briefs/`.
Historical references to those names still mean the same documents.

The former `docs/evaluation.md` is [the early manual review](reports/early_manual_evaluation.md).
The former top-level V3/V4, production-performance, and latency-smoke accounts are grouped under
`docs/history/reports/evaluations/`. The generated development cost pair is under
`docs/evidence/costs/`, and the former `docs/gold_annotation_prompt_claude.md` is now
`docs/designs/gold_annotation/prompt.md`. Older manifests and frozen Git allowlists keep their
original strings; the current annotation tool records the new prompt path for newly prepared packets.
