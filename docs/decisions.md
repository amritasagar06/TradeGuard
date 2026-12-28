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

## Open items

- Day 7 lists only some checks; it must implement all eight categories.
- The repository is public and has no licence file. The owner has not chosen one.
