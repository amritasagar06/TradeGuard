# Discrepancy types

Eight initial categories. PO = purchase order, CI = commercial invoice,
PL = packing list, BL = bill of lading. All examples are synthetic.

## Shared rules

- Each check returns `match`, `mismatch`, `needs_review` or `not_checked`.
- `not_checked` means a needed value is absent. It is never treated as a match.
- Numbers are compared with Python `Decimal`, never by a language model.
- Every finding records the source document and field.
- Tolerances here are starting assumptions, to be justified and tested on Day 7.

## 1. Quantity

- **Documents compared:** PO, CI, PL.
- **Fields:** line item identifier, ordered, invoiced and packed quantity, unit of measure.
- **Clean example:** PO 100 pieces, CI 100 pieces, PL 100 pieces.
- **Mismatch example:** PO 100 pieces, CI 100 pieces, PL 90 pieces.
- **Deterministic vs contextual:** Comparison and unit conversion by a fixed table are deterministic and exact. Whether a split shipment explains a difference needs a person.
- **Missing data:** Return `not_checked` for the pair and report the absent field under missing required fields.
- **Possible false positives:** Partial or split shipments, free samples, cartons on one document and pieces on another.

## 2. Unit price

- **Documents compared:** PO, CI.
- **Fields:** line item identifier, unit price, currency, unit of measure, price basis (per 1, per 12, per 1000).
- **Clean example:** PO USD 4.50 per piece, CI USD 4.50 per piece.
- **Mismatch example:** PO USD 4.50 per piece, CI USD 4.95 per piece.
- **Deterministic vs contextual:** Exact Decimal comparison after putting both on the same price basis. A person judges whether an agreed amendment explains it.
- **Missing data:** Return `not_checked`. Do not assume a price basis or currency.
- **Possible false positives:** Agreed price revisions, volume discounts, per-dozen against per-piece pricing.

## 3. Currency

- **Documents compared:** PO, CI.
- **Fields:** document currency, line currency.
- **Clean example:** PO `USD`, CI `US$`, both normalised to USD.
- **Mismatch example:** PO `USD`, CI `SGD`.
- **Deterministic vs contextual:** Comparison of ISO 4217 codes is deterministic. A bare `$` is ambiguous and is marked `needs_review`.
- **Missing data:** Return `not_checked`. Never infer a currency from a company address.
- **Possible false positives:** Contract priced in one currency and agreed to be settled in another.

## 4. Total value

- **Documents compared:** CI against its own lines, and CI against PO.
- **Fields:** line quantity, unit price, line total, discount, freight, insurance, tax, grand total, currency, Incoterm.
- **Clean example:** 100 x USD 4.50 = USD 450.00, and the CI total is USD 450.00.
- **Mismatch example:** 100 x USD 4.50 = USD 450.00, but the CI total is USD 540.00.
- **Deterministic vs contextual:** All arithmetic is deterministic, with rounding to the currency's minor unit and a starting tolerance of one minor unit. Interpreting unexplained charges needs a person.
- **Missing data:** If a component needed for the sum is absent, return `not_checked`. Absent charges are not assumed to be zero unless the document shows the total has none.
- **Possible false positives:** Freight, insurance or tax included on one document only, different Incoterms, line-level rounding.

## 5. Date

- **Documents compared:** PO, CI, PL, BL.
- **Fields:** PO date, latest shipment date, invoice date, packing date, shipped-on-board date.
- **Clean example:** PO 2026-03-01, latest shipment 2026-03-31, on board 2026-03-20.
- **Mismatch example:** Latest shipment 2026-03-31, on board 2026-04-08.
- **Deterministic vs contextual:** Ordering rules are deterministic. Ambiguous forms such as 03/04/2026 are `needs_review`. Whether an extension was agreed needs a person.
- **Missing data:** Return `not_checked` for rules that need the absent date.
- **Possible false positives:** Pro forma invoices dated before the PO, agreed extensions, day and month order.

## 6. Missing required fields

- **Documents compared:** Each of PO, CI, PL and BL on its own.
- **Fields:** starting set. PO: number, date, parties, items, quantity, unit price, currency. CI: number, date, parties, PO reference, items, quantity, unit price, currency, total. PL: PO or invoice reference, items, quantity, package count, gross weight. BL: number, shipper, consignee, goods description, package count, gross weight, shipped-on-board date.
- **Clean example:** A CI containing every field in its set.
- **Mismatch example:** A CI with no currency.
- **Deterministic vs contextual:** Presence and format checks are deterministic. Deciding whether an unusual label means the same field is contextual and marked for review.
- **Missing data:** This check reports it, saying whether the field is absent from the document or could not be extracted.
- **Possible false positives:** Parser or OCR failure, information held in an attachment, fields not needed for a particular trade.

## 7. Product identifier/description

- **Documents compared:** PO, CI, PL, BL.
- **Fields:** SKU or part number, description, HS code where printed.
- **Clean example:** PO and CI both show SKU `VAL-050`, described as `Brass valve 50 mm` and `50mm brass valve`.
- **Mismatch example:** PO shows SKU `VAL-050`, CI shows SKU `VAL-080`.
- **Deterministic vs contextual:** Identifiers are compared exactly after trimming spaces and case. Description similarity is contextual: a model may suggest, a person decides. A matching HS code is not a classification ruling.
- **Missing data:** If identifiers are absent, fall back to descriptions and mark `needs_review`.
- **Possible false positives:** Supplier and buyer part numbers differ, BL uses a general goods description, translations.

## 8. Weight/package count

- **Documents compared:** PL, BL, and CI where stated.
- **Fields:** net weight, gross weight, weight unit, package count, package type.
- **Clean example:** PL 20 cartons and 500 kg gross, BL 20 cartons and 500 kg gross.
- **Mismatch example:** PL 20 cartons and 500 kg gross, BL 18 cartons and 450 kg gross.
- **Deterministic vs contextual:** Counts are exact. Weights are converted deterministically (1 lb = 0.45359237 kg) with a starting tolerance of 0.5%. Mixed package types need a person.
- **Missing data:** Return `not_checked`. Never compare net weight with gross weight.
- **Possible false positives:** Pallets counted on one document and cartons on another, re-weighing, rounding, one BL covering several PLs.
