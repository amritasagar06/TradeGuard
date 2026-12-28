# TradeGuard

TradeGuard Intelligence: a portfolio project for evidence-backed review of trade
documents, with a human making every decision.

**Status:** foundation only (Day 1 of 20). No document processing, models or API
exist yet.

## Setup (Windows PowerShell, from the repository root)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Checks

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
```

## Documents

- [Problem brief](docs/problem-brief.md)
- [Discrepancy types](docs/discrepancy-types.md)
- [Architecture](docs/architecture.md)
- [Decisions](docs/decisions.md)
- [Progress](PROGRESS.md)
