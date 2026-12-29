"""Command line: python -m app.ingestion

Writes (under --data, default "data"):
    raw/trade/<hash>.csv          the file exactly as downloaded (not in Git)
    processed/trade_monthly.csv   checked rows (not in Git)
    manifests/trade_manifest.json where it came from (commit this)
    manifests/trade_quality.md    what was wrong with it (commit this)
"""

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.ingestion.download import DownloadError, download_csv
from app.ingestion.trade import (
    OUTPUT_COLUMNS,
    QualityReport,
    SchemaError,
    series_changes,
    to_csv,
    transform,
)

DATASET_ID = "d_c11c0b0de3184d7c2a4e6edbdb19c2d5"
DATASET_NAME = "Merchandise Trade By Commodity Section, (At Current Prices), Monthly"
DATASET_PAGE = f"https://data.gov.sg/datasets/{DATASET_ID}/view"
LICENCE_URL = "https://data.gov.sg/open-data-licence"


def attribution(retrieved_on: date) -> str:
    return (
        f"Contains information from '{DATASET_NAME}' accessed on "
        f"{retrieved_on.isoformat()} from the Singapore Department of Statistics "
        "which is made available under the terms of the Singapore Open Data "
        f"Licence version 1.0 ({LICENCE_URL})."
    )


def quality_markdown(report: QualityReport, changes: dict, retrieved_on: date) -> str:
    counts = asdict(report)
    lines = [
        "# Trade data quality report",
        "",
        attribution(retrieved_on),
        "",
        "| Check | Count |",
        "|---|---|",
    ]
    lines += [
        f"| {name.replace('_', ' ')} | {value} |"
        for name, value in counts.items()
        if isinstance(value, int)
    ]
    lines += ["", f"Series found: {len(report.series)}", ""]
    for title, items in (
        ("Unexpected columns", report.unexpected_columns),
        ("Series added since the last run", changes["added"]),
        ("Series removed since the last run", changes["removed"]),
        ("Examples of rejected data", report.examples),
    ):
        lines += [f"## {title}", ""]
        lines += [f"- {item}" for item in items] or ["None."]
        lines.append("")
    return "\n".join(lines)


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def run(raw: bytes, data_dir: Path, start_month: str, retrieved_on: date) -> dict:
    observations, report = transform(raw.decode("utf-8-sig"), start_month)
    if not observations:
        raise SchemaError("no usable rows: check the file and --from")

    raw_hash = hashlib.sha256(raw).hexdigest()
    processed = to_csv(observations).encode("utf-8")
    manifest_path = data_dir / "manifests" / "trade_manifest.json"
    previous = None
    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
    changes = (
        series_changes(previous["series"], report.series)
        if previous
        else {"added": [], "removed": []}
    )
    months = sorted({o.month for o in observations})
    manifest = {
        "dataset_id": DATASET_ID,
        "dataset_name": DATASET_NAME,
        "source_page": DATASET_PAGE,
        "publisher": "Singapore Department of Statistics, via data.gov.sg",
        "licence": "Singapore Open Data Licence 1.0",
        "licence_url": LICENCE_URL,
        "attribution": attribution(retrieved_on),
        "retrieved_on": retrieved_on.isoformat(),
        "filters": {"from_month": start_month},
        "month_range": [months[0], months[-1]],
        "fields": {
            OUTPUT_COLUMNS[0]: "the 'Total ...' row the series belongs to",
            OUTPUT_COLUMNS[1]: "series name as published",
            OUTPUT_COLUMNS[2]: "YYYY-MM",
            OUTPUT_COLUMNS[3]: "as published; check the unit on the source page",
        },
        "raw_sha256": raw_hash,
        "processed_sha256": hashlib.sha256(processed).hexdigest(),
        "accepted_rows": report.accepted,
        "series": report.series,
        "limitation": (
            "National monthly totals. Not shipment, invoice or unit-price data."
        ),
    }

    _write(data_dir / "raw" / "trade" / f"{raw_hash[:12]}.csv", raw)
    _write(data_dir / "processed" / "trade_monthly.csv", processed)
    _write(
        manifest_path,
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    )
    _write(
        data_dir / "manifests" / "trade_quality.md",
        quality_markdown(report, changes, retrieved_on).encode("utf-8"),
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.ingestion",
        description="Download and check Singapore monthly trade statistics.",
    )
    parser.add_argument("--input", type=Path, help="use a saved CSV; no download")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--from", dest="start", default="2021-01", metavar="YYYY-MM")
    parser.add_argument(
        "--retrieved-on",
        type=date.fromisoformat,
        default=date.today(),
        help="date the file was downloaded (YYYY-MM-DD)",
    )
    args = parser.parse_args(argv)
    try:
        date.fromisoformat(f"{args.start}-01")
        raw = args.input.read_bytes() if args.input else download_csv(DATASET_ID)
        manifest = run(raw, args.data, args.start, args.retrieved_on)
    except (DownloadError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    first, last = manifest["month_range"]
    print(
        f"Accepted {manifest['accepted_rows']} rows, {len(manifest['series'])} "
        f"series, {first} to {last}"
    )
    print(f"Read {args.data / 'manifests' / 'trade_quality.md'} before using them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
