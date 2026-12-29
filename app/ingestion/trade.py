"""Turn the wide SingStat CSV into one checked row per group, series and month.

The source has one row per series and one column per month:

    DataSeries,2026Aug,2026Jul,...
    Total Merchandise Trade ...,156915985,167718472,...
    Food & Live Animals,1968714,2142104,...

The same commodity name appears under several totals (trade, imports, exports),
so each row is given a "group": the latest "Total ..." row above it.

These are national monthly totals. They say nothing about any one shipment.
"""

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

MONTHS = (
    "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
)  # fmt: skip
MONTH_HEADER = re.compile(r"^(\d{4})[ _-]?([A-Za-z]{3})$")
MISSING_MARKERS = {"", "na", "n.a.", "-", "nil"}
OUTPUT_COLUMNS = ("group", "series", "month", "value")


class SchemaError(ValueError):
    """The file does not look like the expected table."""


@dataclass
class QualityReport:
    source_rows: int = 0
    month_columns: int = 0
    accepted: int = 0
    missing: int = 0
    not_numeric: int = 0
    negative: int = 0
    before_start: int = 0
    duplicate_identical: int = 0
    duplicate_conflicting: int = 0
    rows_without_group: int = 0
    rows_without_name: int = 0
    unexpected_columns: list[str] = field(default_factory=list)
    series: list[str] = field(default_factory=list)  # "group | series"
    examples: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Observation:
    group: str
    series: str
    month: str  # YYYY-MM
    value: Decimal


def month_of(header: str) -> str | None:
    match = MONTH_HEADER.match(header.strip())
    if not match or match[2].lower() not in MONTHS:
        return None
    return f"{match[1]}-{MONTHS.index(match[2].lower()) + 1:02d}"


def _find_columns(header: list[str]) -> tuple[dict[int, str], list[str]]:
    if not header or "series" not in header[0].lower():
        raise SchemaError("the first column should hold the data series names")
    months: dict[int, str] = {}
    unexpected = []
    for index, name in enumerate(header[1:], start=1):
        month = month_of(name)
        if month:
            months[index] = month
        else:
            unexpected.append(name)
    if not months:
        raise SchemaError("no month columns such as 2026Aug were found")
    if len(set(months.values())) != len(months):
        raise SchemaError("a month appears in more than one column")
    return months, unexpected


def transform(text: str, start_month: str) -> tuple[list[Observation], QualityReport]:
    """Return accepted observations from `start_month` onwards, and what was wrong."""
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    if len(rows) < 2:
        raise SchemaError("the file has no data rows")
    months, unexpected = _find_columns(rows[0])
    report = QualityReport(
        source_rows=len(rows) - 1,
        month_columns=len(months),
        unexpected_columns=unexpected,
    )
    seen: dict[tuple[str, str, str], Decimal] = {}
    conflicted: set[tuple[str, str, str]] = set()
    group = None

    def note(problem: str) -> None:
        if len(report.examples) < 10:
            report.examples.append(problem)

    for number, row in enumerate(rows[1:], start=2):
        series = " ".join(row[0].split()) if row else ""
        if not series:
            report.rows_without_name += 1
            note(f"line {number}: blank series name")
            continue
        if series.lower().startswith("total "):
            group = series
        if group is None:
            report.rows_without_group += 1
            note(f"line {number}: no 'Total' row above {series!r}")
            continue
        label = f"{group} | {series}"
        if label not in report.series:
            report.series.append(label)
        for index, month in months.items():
            if month < start_month:
                report.before_start += 1
                continue
            raw = row[index].strip() if index < len(row) else ""
            if raw.lower() in MISSING_MARKERS:
                report.missing += 1
                continue
            try:
                value = Decimal(raw.replace(",", ""))
            except InvalidOperation:
                value = None
            if value is None or not value.is_finite():
                report.not_numeric += 1
                note(f"line {number}, {month}: not a number")
                continue
            if value < 0:
                report.negative += 1
                note(f"line {number}, {month}: negative value")
                continue
            key = (group, series, month)
            if key not in seen:
                seen[key] = value
            elif seen[key] == value:
                report.duplicate_identical += 1
            else:
                report.duplicate_conflicting += 1
                conflicted.add(key)
                note(f"line {number}, {month}: conflicts with an earlier row")

    # A key with two different values cannot be trusted, so neither is kept.
    observations = [
        Observation(*key, value)
        for key, value in sorted(seen.items())
        if key not in conflicted
    ]
    report.accepted = len(observations)
    return observations, report


def to_csv(observations: list[Observation]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(OUTPUT_COLUMNS)
    writer.writerows((o.group, o.series, o.month, str(o.value)) for o in observations)
    return buffer.getvalue()


def series_changes(previous: list[str], current: list[str]) -> dict[str, list[str]]:
    """Which series appeared or disappeared since the last run."""
    before, after = Counter(previous), Counter(current)
    return {
        "added": sorted((after - before).elements()),
        "removed": sorted((before - after).elements()),
    }
