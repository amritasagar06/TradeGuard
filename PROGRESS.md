# Progress

## Day 2: data model and PostgreSQL (awaiting CI, 2026-12-28)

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
