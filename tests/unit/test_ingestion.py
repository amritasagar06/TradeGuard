"""Ingestion checks on a small invented table. No network is used."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.ingestion import download
from app.ingestion.__main__ import main
from app.ingestion.trade import SchemaError, series_changes, transform

# Invented numbers in the shape of the source file.
SAMPLE = """DataSeries,2026Feb,2026Jan,2020Dec
"Total Merchandise Trade, (At Current Prices)",300,200,100
Food & Live Animals,30,na,10
"Total Merchandise Imports, (At Current Prices)",150,100,50
  Food & Live Animals,15,abc,5
Chemicals,-1,8,4
"""


def values(observations) -> dict:
    return {(o.group.split(",")[0], o.series, o.month): o.value for o in observations}


def test_rows_are_grouped_and_bad_cells_counted() -> None:
    observations, report = transform(SAMPLE, "2021-01")
    found = values(observations)
    trade = ("Total Merchandise Trade", "Food & Live Animals", "2026-02")
    imports = ("Total Merchandise Imports", "Food & Live Animals", "2026-02")
    assert found[trade] == Decimal("30")
    assert found[imports] == Decimal("15")
    assert (report.missing, report.not_numeric, report.negative) == (1, 1, 1)
    assert report.accepted == len(observations) == 7
    assert report.before_start == 5


def test_conflicting_duplicates_are_both_dropped() -> None:
    text = "DataSeries,2026Jan\nTotal A,1\nFood,2\nFood,3\nFood,2\n"
    observations, report = transform(text, "2021-01")
    assert [o.series for o in observations] == ["Total A"]
    assert (report.duplicate_conflicting, report.duplicate_identical) == (1, 1)


def test_a_row_before_any_total_is_rejected() -> None:
    _, report = transform("DataSeries,2026Jan\nFood,2\nTotal A,1\n", "2021-01")
    assert report.rows_without_group == 1


@pytest.mark.parametrize(
    "text",
    ["", "DataSeries,2026Jan\n", "Name,2026Jan\nx,1\n", "DataSeries,value\nx,1\n"],
)
def test_an_unexpected_shape_stops_the_run(text: str) -> None:
    with pytest.raises(SchemaError):
        transform(text, "2021-01")


def test_series_changes_are_detected() -> None:
    assert series_changes(["a", "b"], ["b", "c"]) == {
        "added": ["c"],
        "removed": ["a"],
    }


def run(tmp_path: Path, text: str) -> int:
    source = tmp_path / "in.csv"
    source.write_text(text, encoding="utf-8")
    return main(
        ["--input", str(source), "--data", str(tmp_path), "--retrieved-on",
         "2026-12-29"]
    )  # fmt: skip


def test_the_command_is_repeatable_and_records_provenance(tmp_path: Path) -> None:
    assert run(tmp_path, SAMPLE) == 0
    output = tmp_path / "processed" / "trade_monthly.csv"
    first = output.read_bytes()
    assert run(tmp_path, SAMPLE) == 0
    assert output.read_bytes() == first

    manifest = json.loads(
        (tmp_path / "manifests" / "trade_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["retrieved_on"] == date(2026, 12, 29).isoformat()
    assert "Open Data Licence" in manifest["attribution"]
    assert (tmp_path / "manifests" / "trade_quality.md").is_file()


def test_a_bad_file_writes_nothing(tmp_path: Path) -> None:
    assert run(tmp_path, "wrong,file\n1,2\n") == 1
    assert not (tmp_path / "processed").exists()


def test_download_uses_the_two_step_api(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake(url: str) -> bytes:
        calls.append(url.rsplit("/", 1)[-1])
        if url.endswith("poll-download"):
            return b'{"data": {"url": "https://files.example/x.csv"}}'
        return b"{}" if url.endswith("initiate-download") else b"csv"

    monkeypatch.setattr(download, "_read", fake)
    assert download.download_csv("d_test") == b"csv"
    assert calls == ["initiate-download", "poll-download", "x.csv"]


def test_download_refuses_plain_http() -> None:
    with pytest.raises(download.DownloadError):
        download._read("http://example.invalid/file.csv")
