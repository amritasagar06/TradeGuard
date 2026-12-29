# Architecture (planned)

Built so far: the database schema, synthetic documents, public-data ingestion,
and upload, validation and parsing. Everything after "Parse" in the flow below is
still a design.

## Data flow

```text
Upload -> Validate file -> Parse (Docling) -> Extract fields (LLM)
       -> Validate schema (Pydantic) -> Reconcile (Python) ---+
Public reference data -> ETL -> Risk scoring (stats / ML) ----+-> Case
Case -> Investigation (LangGraph) -> MCP tools and RAG -> Cited report
     -> Human review -> Recorded decision -> Audit history
```

## Separation of responsibilities

| Part | Does | Must not |
|---|---|---|
| Deterministic checks | Arithmetic, matching, dates, tolerances | Guess missing values |
| Statistical / ML scoring | Ranks how unusual a record is | Call an anomaly fraud |
| LLM extraction and explanation | Turns text into typed fields, drafts explanations | Calculate, or decide |
| Agent orchestration | Runs a bounded sequence of evidence-gathering steps | Loop without limit or change scores |
| MCP (Model Context Protocol) | Offers small, typed, read-only tools | Expose shell, SQL or filesystem access |
| RAG (retrieval-augmented generation) | Finds passages in curated sources and cites them | Give legal conclusions |
| Human reviewer | Approves, rejects or edits | Be bypassed |

## Why this split

- Rules that have one correct answer belong in code, where tests can prove them.
- A score says "unusual", which differs from "inconsistent with another document".
- LLM output is untrusted until validated, and documents may contain text that
  tries to instruct the model.
- A fixed pipeline does not need an agent. The agent is used only to choose
  which evidence to gather.

## Alternatives considered

| Alternative | Why not |
|---|---|
| One LLM reads all documents and reports problems | Arithmetic and results are not reliably repeatable |
| Rules only | No historical context or evidence gathering |
| Agent runs every step | Harder to test and bound than ordinary code |

## Planned repository layout

Directories are added on the day they get real content.

```text
app/         api, ingestion, documents, extraction, reconciliation, features,
             models, agent, mcp, rag, review, audit, observability
mcp_servers/ trade_reference, shipment_records, product_reference
frontend/    data/    models/    evals/    migrations/
deploy/      monitoring/    tests/    docs/
```
