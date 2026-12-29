# Progress

Days are numbered as in the guide from this entry on.

## Guide Day 5: upload and parsing (passing on owner's Docker, awaiting CI, 2026-12-29)

Built: `app/documents/`, the upload endpoint, a request size limit, migration
0002, a shipment seed command, tests, Docker and CI changes.

| Where | Result |
|---|---|
| Linux development workspace, Python 3.14.6, PostgreSQL 16 | 113 passed, 12 parser tests skipped; full pipeline run with stand-in models |
| Owner's Windows, Python 3.14.11 | Ruff passed; 80 tests passed, 41 skipped (before the last two fixes) |
| Owner's Docker, first real-model run | 12 parser tests and 4 uploads failed: `rtree` missing |
| Owner's Docker, after adding `convert-core` | 29 integration tests and 4 uploads passed; 8 of 12 parser tests passed |
| Owner's Docker, with the completeness check | 29 integration tests, 12 parser tests and 4 uploads passed |
| GitHub Actions | not yet run |

The 4 parser failures: three compact layouts lost everything below the heading,
and one classic invoice hit the 60-second limit. The `SHP-0002` records uploaded
before the completeness check were cleared by resetting the local database.

In the final parser run, 11 documents used Docling's result and one classic
invoice used the PDF's text layer.

## Guide Day 3: public-data ingestion (real run passed, 2026-12-29)

Built: `app/ingestion/`, tests and `docs/public-data.md`. Owner's real run
accepted 4828 rows (68 series, 2021-01 to 2026-11) with nothing rejected. Commit
`data/manifests/`. The value unit still needs confirming on the dataset page.

## Carried over

- CI run #6 on commit `90a1639` passed (owner's report), and `day-3` is merged
  into `main`. This replaces the "not yet run" notes below.
- Guide Day 4 asks for at least 100 shipments; the owner generated 120 with
  `--scale 3`. The 40-shipment set stays the working set.

### Next day prerequisites (guide Day 6, structured extraction)

- CI green on `day-4`.
- Ollama installed, and enough free RAM for a small local model.

## Day 3: synthetic shipments and PDFs (2026-12-29)

Built: `app/synthetic/`, 40 seeded shipments with 160 PDFs, ground truth,
manifest, splits and tests. Details in `docs/synthetic-data.md`.

Files: `app/synthetic/`, `tests/unit/test_synthetic.py`,
`tests/unit/synthetic_checker.py`, `docs/synthetic-data.md`, `pyproject.toml`,
`.gitignore`, README and decisions.

| Where | Result |
|---|---|
| Linux development workspace, Python 3.14.6 | 38 tests passed, 16 database tests skipped; Ruff passed |
| Owner's Windows computer, Python 3.14.11 | 38 tests passed, 16 database tests skipped; Ruff and format checks passed; 40 shipments and 160 PDFs generated |
| GitHub Actions | not yet run |

### Known issues

- Day 2's CI result has not been confirmed in this log.
- Database tests were not rerun; no database code changed.
- Identical PDF bytes on Windows and Linux are unverified.

### Next day prerequisites (public-data ingestion)

- Day 3 passing on Windows and in CI.
- A public trade-data source chosen, with its licence or terms checked.

## Day 2: data model and PostgreSQL (CI covered by run #6, 2026-12-28)

Built: six tables and the first migration, two database roles, data-access
functions, `/health` and `/ready`, Docker Compose stack and tests.

Files: `app/config.py`, `app/api/`, `app/db/`, `migrations/`, `alembic.ini`,
`deploy/compose/init/`, `docker-compose.yml`, `Dockerfile`, `.dockerignore`,
`.env.example`, `pyproject.toml`, `ci.yml`, `tests/`, README and decisions.

| Where | Result |
|---|---|
| Linux development workspace, Python 3.14.6, PostgreSQL 16 | 35 tests passed; Ruff passed |
| Owner's computer, Compose, PostgreSQL 18 | stack started healthy; `/health` and `/ready` passed |
| Owner's computer, test container, Python 3.14.11 | 16 database tests passed |
| Owner's Windows, Python 3.14.11 | 19 passed, 16 database tests skipped as designed |
| GitHub Actions | not yet run |

### Known issues

- The CI database job has not run yet.
- A finding's sources are tied to its shipment by application code only.

### Day 3 prerequisites

- Day 2 passing in CI.
- A public trade-data source chosen, with its licence or terms checked.

## Day 1: foundation (complete, 2026-12-28)

Built: problem brief, eight discrepancy definitions, planned architecture, agent
rules, Python tooling, foundation tests and CI workflow. Commit `6f00645`.

### Results

| Where | Python | Result |
|---|---|---|
| Owner's Windows computer | 3.14.11 | Ruff and format checks passed; 15 tests passed |
| Linux development workspace | 3.14.6 | Ruff and format checks passed; 15 tests passed |
| GitHub Actions run #1 | 3.14 | `ubuntu-latest` and `windows-latest` jobs passed |

Commands, from the repository root: `ruff check .`, `ruff format --check .` and
`pytest`, each run with `.venv\Scripts\python.exe -m` on Windows.

### Known issues

- The user workflow and pain points are unvalidated assumptions.
- Discrepancy tolerances are starting values, to be justified on Day 7.
- The guide's Day 7 list omits some of the eight categories.
- The public repository has no licence file.

## Day 2 prerequisites

- Docker installed and running on the owner's computer (verified 2026-12-28).
