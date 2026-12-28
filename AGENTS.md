# Rules for coding agents

The project specification is `TradeGuard_Intelligence_20_Day_Guide.md`, held in
the owner's project. If it is unavailable, ask for it.

## Working process

1. Work on one day only. Do not start the next until told `Start Day N`.
2. First inspect the repository, `PROGRESS.md`, `docs/decisions.md`, relevant
   source, tests and Git status. Never assume or blindly overwrite prior work.
3. List the files to inspect. Ask for missing essentials.
4. Present the plan, files, dependencies, cost, risks and acceptance tests.
   Wait for approval before editing or running destructive commands.
5. Commit only after all checks pass and the owner approves.
6. At day end, run checks, show real results and update the logs. Do not mark a
   day complete if any acceptance criterion fails.

## Teaching

- The owner is learning. Use plain language and explain what each part does, why
  it exists, how data flows and what alternatives were considered.
- Give exact Windows PowerShell commands, the working directory and the expected
  result. Mention WSL2 only when required.
- End each day with: what was built, data flow, files changed, commands, results,
  limitations, interview points, three questions and the next start phrase.

## Quality

- Small, typed, maintainable modules. Tests with every feature.
- Never weaken or delete tests to get a green build.
- Check current official documentation for changing APIs. Pin or constrain
  dependencies and avoid unnecessary ones.
- Arithmetic and matching are tested Python. LLMs may extract, explain and draft;
  they must not calculate authoritatively, declare fraud or approve.
- Tools are read-only, narrow, typed and bounded. No unrestricted shell, SQL or
  filesystem access.
- Never invent results, licences, research or deployment status.

## Zero cost and data

- Free, open-source, local-first. No payment card, paid trial or paid resource.
  Warn before anything that could cost money.
- Never commit secrets, real customer documents or data with unclear licensing.
  Use synthetic data and label it.
