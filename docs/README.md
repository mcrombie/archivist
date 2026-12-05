# Archivist documentation

**Purpose:** Help you find the right explanation without confusing an old plan with the current
application. **Status:** Maintained navigation for the checked-out repository.

For learning, start with the [question's round trip](architecture/system_overview.md#follow-one-submitted-question), then the
[project structure and task-to-file map](architecture/project_structure.md). The [roadmap](../ROADMAP.md) tracks remaining work; completed migration accounts live in
[history](history/README.md#notes-writing-and-readme-history). Current source
and startup configuration describe this checkout; the live service must be checked separately.

## How to read the status labels

| Label | What it means |
| --- | --- |
| Maintained guide/reference | Use it to understand or operate the current checkout. Dated observations still refer to their dates. |
| Pending proposal | A planned experiment or decision, not implemented behavior or authorization to execute it. |
| Historical design/protocol | A record of what was proposed or done at a particular checkpoint. Its commands can be obsolete. |
| Development journal/writing draft | Narrative and working notes, not a current setup guide or a sealed measurement. |
| Preserved evidence | A recorded result, locked input, or contract. Its identity and limitations must remain intact. |

## Guides: doing a task

Run local command examples from the repository root unless the guide explicitly changes directories.

| Document | Purpose and status |
| --- | --- |
| [Root quickstart](../README.MD#local-setup) | Current installation and backend launch commands. |
| [Backend guide](../backend/README.md) | Current Python environment, package, and test commands. |
| [Web UI](guides/web_ui.md) | Current browser development/build instructions. |
| [Public deployment](guides/public_deployment.md) | Operating guide; embedded deployment observations are dated checkpoints. |
| [Published first-edition update](guides/published_first_edition_update.md) | Preparation/rollback guide with a recorded November 3 staging result; not fresh production verification. |
| [File introductions](guides/file_introductions.md) | The convention for readable plain-language and technical source-file explanations. |

## Architecture: understanding the system

| Document | Purpose |
| --- | --- |
| [System overview and question trail](architecture/system_overview.md) | A 34-checkpoint tutorial matching the source comments, including branches and returns to the UI. |
| [Project structure](architecture/project_structure.md) | Directory tree and task-to-file lookup. |
| [Project and personal skills](architecture/project_structure.md#project-skills-and-personal-skills) | Repository workflows under `.agents/skills/` and reusable personal skills outside the checkout. |
| [Frontend components](architecture/frontend_components.md) | Find each React component and understand state, props, and callbacks. |
| [Answer delivery](architecture/answer_delivery.md) | Complete and progressive responses over the HTTP boundary. |
| [Reader modes](architecture/archivist_modes.md) | Mode choices, prompts, and the separation between interpretation and evidence. |
| [Reader onboarding](architecture/reader_onboarding.md) | The orientation UI, persistence, and accessibility contract. |
| [Cost tracking](architecture/cost_tracking.md) | Usage records, estimates, and budget controls. |

## Designs: work that is still proposed

The [design index](designs/README.md) lists the pending Fast latency comparison and the optional
future annotation workflow. It states what is pending and points to the original constraints.
A document being in `designs/` does not itself authorize implementation, spending, or deployment.
Implemented and superseded design records belong in history rather than the active work list.

## History and evidence: understanding earlier decisions

The [history index](history/README.md) groups original briefs, superseded designs, old protocols,
project notes, writing, and completed evaluation records. It includes an old-to-new source-path
map for reading the original code references.

The `docs/` root contains this README and five purpose directories:

```text
docs/
├── README.md
├── architecture/     How the current code works
├── guides/           How to run and maintain it
├── designs/          Pending proposals and optional future workflows
├── history/          Dated decisions, protocols, and evaluation accounts
└── evidence/         Generated measurement, cost, and preparation artifacts
```

The [historical evaluation index](history/reports/evaluations/README.md) groups the V3, V4,
production-performance, and latency-smoke documents by experiment. The
[early manual evaluation](history/reports/early_manual_evaluation.md) is a separate informal
review, not the locked gold-standard baseline. The [evidence index](evidence/README.md) locates
generated reports and the archived cost lineage.

The [canonical annotation prompt](designs/gold_annotation/prompt.md) belongs to an optional future
workflow. Its contents were preserved exactly and its preparation tool now uses its new location.
The locked contract and fixtures remain outside `docs/` at their existing repository locations.
Historical records can still say “current” or “next” about their own checkpoint; the indexes
explain those dates and dispositions. There are no top-level compatibility pointer pages.

## Maintaining this organization

Update guides when commands or code locations change. Give new proposals an explicit status.
When a proposal is implemented or superseded, record its disposition and link to current guidance.
Update relative links when moving ordinary prose. Preserve dated commands and claims in history;
explain their modern equivalents in the index. Relocating a document does not authorize changing
its recorded results or a sealed artifact's contents. Update live references and navigation links;
leave historical identity fields and frozen Git-path allowlists attached to their original runs.
Ordinary synthetic test fixtures are distinct from locked evaluation inputs and can evolve with
the tests they support.
