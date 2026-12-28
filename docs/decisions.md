# Decision log

## 2026-12-28 (Day 1)

| # | Decision | Reason |
|---|---|---|
| 1 | Eight discrepancy categories | Day 1 brief; also meets the guide's "at least six" |
| 2 | `problem-brief.md` is the requirements document | Avoids two overlapping files |
| 3 | Python 3.14 only | In bugfix support, and Docling lists support for it |
| 4 | `venv` and `pip` | Built in and easy to learn; uv and Poetry add another tool |
| 5 | Exact pins for Ruff 0.17.8 and pytest 9.2.0 | Same results locally and in CI |
| 6 | No empty placeholder directories | Added when they have real content |
| 7 | CI runs on Ubuntu and Windows | The owner develops on Windows |
| 8 | No Makefile or Compose file yet | Not needed until later days |

## 2026-12-28 (Day 2)

| # | Decision | Reason |
|---|---|---|
| 9 | PostgreSQL 18 image, volume at `/var/lib/postgresql` | Location the official image expects from 18 on |
| 10 | Separate owner and app database roles | The API cannot delete rows, edit audit events or change tables |
| 11 | Text columns with `CHECK` rules, not PostgreSQL enums | Easier to change in a later migration |
| 12 | Hand-written Alembic migration, with a drift test | Readable, and still checked against the models |
| 13 | `finding_sources` link table | A finding can rest on several extracted fields |
| 14 | Synchronous SQLAlchemy and endpoints | Simpler to learn and enough for this load |
| 15 | No database port published to Windows | Less exposure and no clash with a local PostgreSQL |
| 16 | Test database is a separate in-memory container | Tests cannot touch development data |
| 17 | `httpx2` for the test client | Starlette deprecates `httpx` there |
| 18 | Risk assessment, investigation run and human decision tables deferred | Deviates from the guide's Day 2 list; added with their features (Days 9, 13, 14) |
| 19 | Day 1 secret test now allows `change-me` placeholders only | `.env.example` must name the password variables |

Documentation consulted: Docker Compose, "Control startup and shutdown order";
PostgreSQL Docker Official Image page; SQLAlchemy 2.1 PostgreSQL dialect.

## Open items

- Day 7 lists only some checks; it must implement all eight categories.
- The repository is public and has no licence file. The owner has not chosen one.
- The database does not itself check that a finding's sources belong to its shipment;
  `repository.add_finding` checks it.
