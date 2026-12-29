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

## 2026-12-29 (Day 3)

| # | Decision | Reason |
|---|---|---|
| 20 | Generator built on Day 3; public-data ingestion moves to Day 4 | Owner's choice. The guide has the reverse order; neither depends on the other |
| 21 | 40 shipments, not the guide's "at least 100" | Owner's choice; `--scale 3` gives 120 |
| 22 | ReportLab 5.2.0 (BSD) with `invariant`; pypdf 7.4.2 (BSD) in tests | Small and repeatable. `fpdf2` also works but is LGPL |
| 23 | Splits of 15, 10 and 15, each with every category once | 15 held out, as required |
| 24 | Truth and pages come from the same formatted values | They cannot drift apart |
| 25 | A separate test-only checker verifies labels | Catches a planter that changes nothing or too much; it is not the Day 7 engine |

Sources consulted: ReportLab `Canvas` source (`invariant` argument) and PyPI
metadata for ReportLab and pypdf.

## 2026-12-29 (guide Days 3 and 5)

| # | Decision | Reason |
|---|---|---|
| 26 | SingStat monthly trade from data.gov.sg, not UN Comtrade | Clear open licence that permits redistribution, no key |
| 27 | Standard-library `csv` for ingestion, not Pandas | 68 source rows; Pandas arrives with feature work |
| 28 | Processed trade data stays in files, not PostgreSQL | Nothing reads it until Day 8 |
| 29 | `docling-slim[format-pdf,models-local,convert-core]` 2.159.2 as the `parser` extra | No OCR or office formats; unit tests run without PyTorch |
| 37 | Pin `opencv-python-headless` 5.1.0.95 | The table model imports `cv2`; the slim package omits it |
| 38 | Add the `convert-core` extra | Layout post-processing needs `rtree`; the first real parser run failed without it |
| 30 | CPU PyTorch and models baked into the Docker image | No GPU download, and parsing works offline |
| 31 | Parse inside the API process, one document at a time | Simple and memory bounded; a worker process would isolate crashes better |
| 32 | PDFium pre-check before Docling | Fast, specific reasons for encrypted, damaged and image-only files |
| 33 | OCR off | All project documents have a text layer |
| 34 | A partial parse counts as failed (replaced by 39) | A missing line item must not look like a complete document |
| 35 | Failed uploads may be replaced; parsed ones may not | Allows retry without silently changing evidence |
| 36 | Request size is limited before the form is parsed | FastAPI reads the whole body before the endpoint runs |
| 39 | If Docling times out or loses words the PDF holds, keep the PDF's own text and mark `text_source` | Real models returned only the heading for three compact layouts and timed out on one; a lost line item must never look complete |

Sources consulted: Docling installation, advanced options and FAQ pages;
docling-slim on PyPI; the installed Docling 2.159.2 signatures; FastAPI "Request
Files"; data.gov.sg download API guide and Open Data Licence.

## Open items

- Day 7 lists only some checks; it must implement all eight categories.
- The repository is public and has no licence file. The owner has not chosen one.
- The database does not itself check that a finding's sources belong to its shipment;
  `repository.add_finding` checks it.
