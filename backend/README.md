# Archivist backend

**Purpose:** Run and inspect the Python side of Archivist. **Status:** Current checkout guide;
commands and offline checks do not establish what is deployed.

`backend/` contains Python source, tests, scripts, and dependency configuration. The importable
application package is `src/archivist/`. The extra directory gives imports an explicit application
name, such as `from archivist.services import web_project`.

| Package | Its job |
| --- | --- |
| `api/` | Receive requests, validate fields, enforce development/public boundaries, and deliver responses. |
| `services/` | Coordinate archive operations and choose the answer workflow using configured paths and clients. |
| `answering/` | Assemble evidence, run answer strategies, check contracts, and prepare answer/reporting records. |
| `retrieval/` | Search and rank passages and select context. |
| `documents/` and `data_access/` | Prepare documents; locate, read, and save archive data. |
| `config/`, `modes/`, `cli/`, and `evaluation/` | Configure the application, define reader modes, expose command-line tools, and measure declared candidates. |

For a specific file, use the [task-to-file map](../docs/architecture/project_structure.md#a-task-to-file-map).
For reading order, follow the [question's round trip](../docs/architecture/system_overview.md#follow-one-submitted-question).
The [boundary explanation](../docs/architecture/project_structure.md#how-the-responsibilities-fit-together)
explains why coordination, data access, and answering live in different packages.

## Setup and checks

From the **repository root**:

```powershell
uv sync --project backend --frozen
uv run --project backend uvicorn archivist.api.web_api:app --app-dir backend/src --reload
```

The first command creates `backend/.venv`. An existing root `.venv` is left in place; virtual
environments contain absolute paths and should be recreated rather than moved. To reuse that
existing environment for this terminal session, set this before running `uv`:

```powershell
$env:UV_PROJECT_ENVIRONMENT = (Resolve-Path .venv).Path
```

Run the offline checks from the repository root:

```powershell
uv run --project backend ruff check backend/src backend/tests backend/scripts
uv run --project backend pytest backend/tests
```

The explicit test path matters when running from the repository root. From inside `backend/`,
`uv run pytest` also discovers the suite through `pyproject.toml`.

Operational scripts bootstrap their own import path. For example, the following only displays
the validator's command-line help:

```powershell
uv run --project backend python backend/scripts/validate_gold_set.py --help
```

For a Python shell or a module invocation, expose the source directory first:

```powershell
$env:PYTHONPATH = (Resolve-Path backend/src).Path
uv run --project backend python
```

Then imports have explicit names, such as `from archivist.services import web_project`.
Uvicorn's `--app-dir`, pytest's configuration, and the operational scripts already provide this
import path for their respective entry points. This remains a checkout-based uv project;
the layout migration does not introduce a distribution build or change dependencies.

`.env`, private manuscript material, `output/`, `chroma_db/`, `projects/`, and `runtime/` stay at
the repository root. Existing `ARCHIVIST_DATA_ROOT` overrides keep their existing meaning.
The shared root calculation is in `src/archivist/config/paths.py`.
