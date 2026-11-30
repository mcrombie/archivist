# Historical evaluation accounts

**Purpose:** Find the plan, outcome, and limitations of a particular experiment.
**Status:** Navigation around historical records; these documents describe their recorded
versions and dates, not necessarily the code or service running today.

## Start with the right kind of evaluation

The [early manual review](../early_manual_evaluation.md), formerly `docs/evaluation.md`, records
informal observations. It is not the later locked, 37-question gold-standard evaluation.
The [evaluation history](../evaluation_history.md) explains that formal baseline and its
limitations; the [measurement contract](../../../../EVAL_CONTRACT.md) defines its rules.
Locked inputs remain in the repository's `fixtures/` directory, and private run records remain
in `runtime/`. Neither was moved into this documentation tree.

## Experiments

| Folder | Document and recorded status |
| --- | --- |
| `retrieval-authored-v3/` | [Protocol and results](retrieval-authored-v3/protocol-and-results.md): terminal timeout diagnostic. The incomplete quality evaluation must not be interpreted as a completed quality score. |
| `retrieval-authored-v4/` | [Original runbook](retrieval-authored-v4/runbook.md): a pre-run snapshot whose "no live result" status was superseded. The [standing rules](../../../../AGENTS.md#current-priorities-and-answer-surfaces) record the later completed, sealed cohort. |
| `production-performance/` | [Protocol and results](production-performance/protocol-and-results.md): completed August 11, 2026, for the specified deployed commit. Its [public report](../../../evidence/production-performance-v1-2026-08-11/public-report.md) and [summary data](../../../evidence/production-performance-v1-2026-08-11/public-summary.json) are retained separately as artifacts. |
| `product-latency-smoke/` | [Protocol and results](product-latency-smoke/protocol-and-results.md): completed and sealed August 14, 2026. Three observations describe that small diagnostic, not a general latency guarantee. |

Each folder groups one experiment's human-written account. Generated measurement files belong
in [evidence](../../../evidence/README.md). Keeping those roles separate makes it easier to find
an explanation without confusing it with an original output file.

The reports preserve their observations and historical command examples; relative links were
updated when the files moved. Use the [history path map](../../README.md#translating-old-source-references)
to locate today's related code. Historical commands are records, not current instructions to
repeat a run. The pending [Fast latency comparison](../../../designs/product_fast_latency_comparison.md)
belongs in designs because its live run has not started.
