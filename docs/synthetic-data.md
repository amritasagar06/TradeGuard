# Synthetic shipment data

All companies, shipments and documents are invented. Generator version 1.0.0,
default seed 20261228.

## Output

```text
data/synthetic/v1/
  inputs/<split>/<shipment>/   four PDFs: the only thing the application may read
  ground_truth/fields.json     each value printed on each document
  ground_truth/labels.json     planted discrepancy and expected findings
  splits.json                  shipment IDs in each split
  manifest.json                version, seed, date, counts, schema, file hashes
```

The folder is not committed to Git. Anyone can regenerate it.

## Case mix (40 shipments)

| Split | Clean | Discrepant | Total |
|---|---|---|---|
| train | 7 | 8, one per category | 15 |
| validation | 2 | 8, one per category | 10 |
| test (held out) | 7 | 8, one per category | 15 |

`--scale 3` multiplies every number by three, giving 120 shipments, which meets
the guide's "at least 100". The default stays at 40 (decision 21). Changing the
scale changes which shipment IDs are held out, so decide before any tuning.

## Held-out shipments

SHP-0005, 0010, 0013, 0015, 0019, 0020, 0021, 0023, 0024, 0025, 0026, 0028,
0029, 0038 and 0039. Do not read their documents or ground truth while writing
prompts or rules, or while choosing tolerances or models.

## What is planted

| Category | train | validation | test |
|---|---|---|---|
| quantity | packing list line | invoice line | packing list line |
| unit_price | +10% | -5% | +2% |
| currency | invoice currency | invoice currency | invoice currency |
| total_value | grand total too high | one line total wrong | grand total too low |
| date | on board 8 days late | 3 days late | 1 day late |
| missing_required_fields | invoice currency | packing list package count | B/L on-board date |
| product_identifier | invoice SKU | packing list SKU | invoice SKU |
| weight_package_count | B/L package count | B/L gross weight -10% | B/L package count |

In `labels.json`:

- `primary` is the planted error. `consequential` is another mismatch it causes
  (a changed invoice price also changes the total against the order). A checker
  reporting it is correct, not a false alarm.
- `blocked` lists checks that cannot be completed, for example price comparison
  across two currencies.
- `lookalikes` are harmless differences that must not be reported: `US$` for USD,
  reworded descriptions, and B/L weight in pounds.

## Layouts

Three styles (classic, modern, compact) vary field labels, date format, number
format, column order and page orientation. Each of the four document types uses
all three in every split, assigned without looking at labels.

## Reproducibility

The same seed, scale, date, code and library versions give identical files.
This was checked on Linux with Python 3.14.6 and ReportLab 5.2.0. The generation
date appears only in the manifest. Identical bytes across Windows and Linux have
not been verified.

## Limitations

- One held-out example per category is too few for per-category accuracy claims.
- One generator makes every split, so results say nothing about real documents.
- Every PDF is one page of clean digital text: no scans, stamps or handwriting.
- At most one planted error per shipment.
- Line items appear in the same order on every document.
- A planted packing-list quantity does not change that list's weights.
- The bill of lading has a general goods description and no SKUs.
- "Held out" relies on discipline: the seed regenerates the answers.
