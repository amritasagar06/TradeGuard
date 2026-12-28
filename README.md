# TradeGuard

TradeGuard Intelligence: a portfolio project for evidence-backed review of trade
documents, with a human making every decision.

**Status:** Day 3 of 20. A database schema, an API with health checks and a
synthetic document generator. No document processing or models yet.

All commands are Windows PowerShell, run from the repository root.

## First-time setup

Docker Desktop must be running.

Create `.env` with a different random password on each line. This replaces any
existing `.env`.

```powershell
(Get-Content .env.example) | ForEach-Object { $_ -replace 'change-me', [guid]::NewGuid().ToString('N') } | Set-Content .env
```

## Start and stop

```powershell
docker compose up --build -d --wait   # start the database and API
docker compose down                   # stop; data is kept
```

| Command | Containers | Database data |
|---|---|---|
| `docker compose down` | removed | **kept** in the `tradeguard_pgdata` volume |
| `docker compose down -v` | removed | **permanently deleted** |

The passwords are applied only when the volume is first created. If you change
them in `.env` afterwards, logins fail until you delete the volume with `down -v`.

## Check it works

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health   # status: ok
Invoke-RestMethod http://127.0.0.1:8000/ready    # status: ready
docker compose ps -a                             # db and api healthy, migrate Exited (0)
docker compose exec db psql -U postgres -d tradeguard -c "\dt"   # list tables
```

`/health` only says the API process is running. `/ready` also requires the
database to answer and its schema to match the code, and returns 503 otherwise.
API documentation is at <http://127.0.0.1:8000/docs>.

## Tests

Database tests, against a temporary database held in memory:

```powershell
docker compose --profile test run --rm --build tests
docker compose --profile test down     # remove the test database
```

Note that `--profile test down` also stops the main stack, keeping its data.

Code checks and tests that need no database:

```powershell
py -3.14 -m venv .venv                                  # first time only
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest                    # database tests are skipped
```

## Synthetic data

After installing the development dependencies (above):

```powershell
.\.venv\Scripts\python.exe -m app.synthetic            # writes data\synthetic\v1
.\.venv\Scripts\python.exe -m app.synthetic --force    # replace it
```

See [Synthetic data](docs/synthetic-data.md).

## Data model

```text
shipments 1--* documents 1--* extraction_records
    |                                  |
    1--* findings 1--* finding_sources *--1
    |
    1--* audit_events
```

| Table | One row is | Status field |
|---|---|---|
| `shipments` | a shipment, which is also a review case | `status`: open, in_review, closed |
| `documents` | details of one file, at most one per type | `parser_status`: pending, parsed, failed |
| `extraction_records` | one field read from one document | `status`: extracted, missing, needs_review |
| `findings` | the outcome of one check | `result` and `review_status` |
| `finding_sources` | a field that a finding was based on | none |
| `audit_events` | something that happened | none |

Primary keys are random UUIDs (`finding_sources` uses its pair of links).
Timestamps include a time zone. Foreign keys use `RESTRICT`, so a row that others
depend on cannot be deleted.

The API logs in as `tradeguard_app`, which cannot delete rows, change audit
events or alter tables. Migrations log in as `tradeguard_owner`.

## Documents

- [Problem brief](docs/problem-brief.md)
- [Discrepancy types](docs/discrepancy-types.md)
- [Synthetic data](docs/synthetic-data.md)
- [Architecture](docs/architecture.md)
- [Decisions](docs/decisions.md)
- [Progress](PROGRESS.md)
