# Problem brief

This is also the Day 1 product requirements document.

## Problem

A shipment is described by several documents: a purchase order (PO), commercial
invoice (CI), packing list (PL) and bill of lading (BL). Someone has to check that
they agree and decide which differences need follow-up.

## Intended user

A trade operations or documentation executive at a small importer, exporter or
freight-forwarding business.

## Current workflow (assumed, not yet observed)

1. Collect the documents from email or shared folders.
2. Read them side by side, sometimes copying values into a spreadsheet.
3. Spot differences in quantities, prices, dates and product details.
4. Ask the supplier or forwarder about anything unclear.
5. Record the outcome, often informally.

## Pain points (assumed)

- Comparing fields by hand is slow and repetitive.
- Differences are easy to miss.
- Simple rules catch obvious mismatches but give no context.
- The reason for a decision is hard to reconstruct later.

## Proposed product

A local, decision-support application that extracts fields from the four
documents, compares them with tested rules, flags unusual values, gathers cited
evidence and records a human decision. An anomaly is a reason to investigate, not
proof of wrongdoing.

## Business-value hypotheses

None of these has been measured.

| Hypothesis | How it could be measured later |
|---|---|
| Less time is spent locating and comparing fields | Timed tasks, manual against assisted |
| Known discrepancies are found more consistently | Recall on planted synthetic cases |
| Review is better prioritised | False-positive rate on clean cases |
| Supplier queries are prepared faster | Timed drafting tasks |
| Decisions are easier to trace | Share of decisions with linked evidence |

No financial saving may be claimed without a defensible baseline.

## Facts

- These are project constraints or properties of the data, not market research.
- The build is a 20-day, local-first, zero-cost portfolio project.
- Shipment records and planted discrepancies will be synthetic.
- Public trade statistics such as UN Comtrade are aggregates. They do not describe
  individual shipments and are not fraud labels.

## Assumptions

- A1: The user receives documents as PDF or text.
- A2: Documents are mainly in English.
- A3: One case is one shipment with at most one document of each of the four types.
- A4: Documents share a reference (for example a PO number) that links them.
- A5: The user has authority to record a review decision.
- A6: Manual comparison takes enough time to be worth assisting.

No user interviews have been done, so A1 to A6 are unvalidated.

## Scope

- The four document types above.
- The eight checks in [discrepancy-types.md](discrepancy-types.md).
- Typed extraction, deterministic reconciliation and statistical anomaly flags.
- Read-only tool integrations and cited retrieval over curated references.
- Human review with an audit history.
- Local container and local Kubernetes (k3d) deployment.

## Exclusions

- Customs filing or declarations.
- Legal, sanctions or tariff-compliance determinations.
- Automatic payment, supplier contact or document submission.
- Real customer documents or personal data.
- Declaring that any person or company committed fraud.
- Production AWS deployment or any paid service.
