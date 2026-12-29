# Public trade data

| Item | Value |
|---|---|
| Dataset | Merchandise Trade By Commodity Section, (At Current Prices), Monthly |
| Publisher | Singapore Department of Statistics, on data.gov.sg |
| Dataset ID | `d_c11c0b0de3184d7c2a4e6edbdb19c2d5` |
| Licence | [Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence) |
| Extract | Months from 2021-01 (change with `--from`) |

The licence allows use and redistribution and requires a visible source notice.
The command writes that notice into the manifest and quality report.

## Run

```powershell
.\.venv\Scripts\python.exe -m app.ingestion
```

To repeat a run exactly, use the saved file:

```powershell
.\.venv\Scripts\python.exe -m app.ingestion --input data\raw\trade\<hash>.csv --retrieved-on <date>
```

Commit the two files in `data/manifests/`. Raw and processed data stay out of Git.

## How bad data is handled

| Case | Action |
|---|---|
| Blank, `na`, `-` | Skipped, counted as missing |
| Not a number, or negative | Skipped, counted, with an example |
| Same group, series and month, same value | One copy kept, counted |
| Same key, different values | Both dropped, counted |
| Unknown column | Ignored, listed |
| No series column or no month columns | The run stops and writes nothing |
| Series added or removed since last run | Listed in the report |

## What it does not show

These are national monthly totals by broad commodity section. They are not
shipment, invoice, company or unit-price data and cannot label anything as
anomalous or fraudulent. The `value` unit appears to be thousands of Singapore
dollars (so far only a third-party mirror says this), so confirm it on the SingStat table M451001 before
any use. Because there are no quantities, this dataset cannot support
unit-value comparisons on Day 8; that needs a different source.
