# Preserved output files

**Purpose:** Locate retained files produced by measurements, cost reporting, and publication
preparation. **Status:** An index of historical artifacts, not a fresh measurement or a record
of what is deployed today.

| Location | What it contains |
| --- | --- |
| `production-performance-v1-2026-08-11/` | The [public report](production-performance-v1-2026-08-11/public-report.md) and [JSON summary](production-performance-v1-2026-08-11/public-summary.json) from the completed production-performance cohort. |
| `costs/` | The archived development cost lineage as a [readable report](costs/development_cost_lineage.md) and [JSON data](costs/development_cost_lineage.json). These are recorded development costs, not current account spending. |
| [Publication preparation](published_first_edition_preparation_2026-11-03.json) | The retained November 3, 2026 preparation artifact for the published edition. |
| [Release preparation](published_first_edition_release_2026-11-03.json) | The retained November 3, 2026 release-preparation artifact; preparation does not establish later production activation. |

The files' contents are preserved exactly. Folder cleanup must not recalculate their numbers,
rewrite their identities, or replace them with newer output. A new report needs its own output
location. The [cost-tracking guide](../architecture/cost_tracking.md) demonstrates that distinction.

For the reasoning behind an experiment and interpretation of its results, start with the
[historical evaluation accounts](../history/reports/evaluations/README.md). The
[publication update guide](../guides/published_first_edition_update.md) explains the preparation
workflow. Locked evaluation inputs remain under `fixtures/`, and private completed run records
remain under `runtime/`; this folder is not a copy of every evaluation input or output.
