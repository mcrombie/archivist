# Archivist

Archivist lets a reader ask questions about *Cradle of the Empire: A Big History of Virginia*
and follow citations back to supporting material. It has a React/TypeScript browser interface
and a Python/FastAPI backend that retrieves passages and prepares an answer.

**Purpose and status:** This is the current checkout's entry point. Dated deployment observations,
past experiments, and completed evaluation results live in the history documentation. This page
does not establish which code or corpus is currently running in production.

Public demo address: [Archivist](https://archivist.mcrombie.com).

The current built-in RAG interface checks the stored table of contents against imported
documents. That verified outline supplies chapter titles, order, and section types to generated
manuscript answers. A narrow set of chapter-count questions, such as **"How many chapters does
the manuscript have?"**, uses the same outline without a model call. Structural citations open
a **Contents outline** reference; historical claims still require passage evidence. The contents
remains excluded from ordinary passage search. Page totals and word counts are not established.
See the
[chapter-count backend walkthrough](docs/architecture/system_overview.md#chapter-count-branch).

## Start here

- [Documentation index](docs/README.md): choose current guidance, a proposal, or a historical record.
- [Trace a question and its answer](docs/architecture/system_overview.md#follow-one-submitted-question):
  34 learning checkpoints with matching source comments, branches, and return paths from the
  React form through Python and back to the screen.
- [Project structure and task-to-file map](docs/architecture/project_structure.md): find a file by
  the responsibility you want to understand.
- [Frontend components](docs/architecture/frontend_components.md): find the React screens and learn
  how `conversation/components/` displays the UI, `conversation/behavior/` manages its state and
  workflow, and API helpers handle requests and streams.
  The naming guide explains `Screen`, `Panel`, and other UI roles, starting at `ConversationScreen.tsx`.
- [Backend commands](backend/README.md): Python setup, imports, tests, and virtual environments.
- [File introduction convention](docs/guides/file_introductions.md): plain-language and technical
  explanations at the top of source files.
- [Project and personal skills](docs/architecture/project_structure.md#project-skills-and-personal-skills):
  find Archivist's shared agent workflows and distinguish them from personal learning tools.

## Local setup

Use Python 3.13, `uv`, Node.js, and npm. The built-in manuscript interface also requires the private
corpus and matching index. Ordinary manuscript retrieval and generated answers require an OpenAI
API key; the offline checks below do not. Source material and credentials stay out of Git.

Run these commands from the repository root:

```powershell
uv sync --project backend --frozen
Set-Location frontend
npm ci
npm run build
Set-Location ..
```

New Python setup creates `backend/.venv`. The [backend guide](backend/README.md) explains how to
reuse an existing root `.venv`; do not move a virtual environment as if it were a source folder.

For local application use, put `OPENAI_API_KEY=your_project_scoped_key` in the root `.env`, then run:

```powershell
uv run --project backend uvicorn archivist.api.web_api:app --app-dir backend/src --reload
```

Open `http://127.0.0.1:8000`. For the frontend development server, see the
[web UI guide](docs/guides/web_ui.md). The development API includes private tools and is intended
for local use. The [deployment guide](docs/guides/public_deployment.md) explains the separate,
restricted public profile; browser settings cannot switch the server's exposure profile.

## Verification

From the repository root:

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

These are offline checks. Live deployment and provider behavior require their own verification.
The [Offline checks workflow](.github/workflows/offline-checks.yml) runs them on pushes and pull
requests using locked dependencies, without a provider key or private manuscript bundle.
Dependency installation needs network access; the checks themselves use local or synthetic data.
The [development journal](docs/history/BLOGNOTES.md) records dated check results.

The reliability pass binds prepared overviews to their approved edition and source text,
matches question limits to the API profile, keeps retrieval failures out of conversation history,
and preserves the original history on retries. Development archive tools enforce the local
budget, reject colliding source names, and publish custom replacement indexes only after a
successful build. See [archive operations](docs/architecture/project_structure.md#two-meanings-of-index).

## Data, deployment, and evaluation

Private files remain at the repository root or under the configured `ARCHIVIST_DATA_ROOT`:
`manuscript/`, `old_manuscript/`, `output/`, `chroma_db/`, `projects/`, and `runtime/`.
The public API returns restricted source references and bounded excerpts; it does not expose the
private document store. See [public deployment](docs/guides/public_deployment.md) and the
[published-edition preparation and rollback guide](docs/guides/published_first_edition_update.md).

Archivist's completed retrieval and answer evaluations are historical evidence about their
recorded candidates. Some semantic measurements remain limited by the evaluation instrument.
The [evaluation history](docs/history/reports/evaluation_history.md) preserves the detailed
results and limitations. Completed cohorts are not rerun or relabeled by a documentation or
source-layout change. The [history index](docs/history/README.md) identifies sealed records and
explains why some retain their original file locations.

## Project controls

- [ROADMAP.md](ROADMAP.md): current learning priorities, remaining work, and its gates.
- [AGENTS.md](AGENTS.md): standing development rules, including explanatory file introductions.
- [DEFECTS.md](DEFECTS.md): defects and contract events.
- [EVAL_CONTRACT.md](EVAL_CONTRACT.md): the locked measurement definitions.
- [Development journal](docs/history/BLOGNOTES.md): the dated account of decisions and results.

## Author

Michael Crombie  
B.S. Computer Science & History, William & Mary
