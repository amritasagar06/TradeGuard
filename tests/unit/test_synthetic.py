"""Acceptance tests for the synthetic data generator."""

import json
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader
from synthetic_checker import mismatches

from app.synthetic.__main__ import main
from app.synthetic.dataset import generate
from app.synthetic.models import DOCUMENT_TYPES, FINDING_CATEGORIES
from app.synthetic.write import write_dataset

SEED = 20261228


def build(output: Path, seed: int = SEED, day: date = date(2026, 12, 28)) -> dict:
    return write_dataset(
        generate(seed), output, seed=seed, scale=1, generation_date=day
    )


def load(root: Path, name: str):
    return json.loads((root / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    output = tmp_path_factory.mktemp("synthetic") / "v1"
    build(output)
    return output


@pytest.fixture(scope="module")
def records(root: Path) -> dict[str, list[dict]]:
    """Ground-truth field records grouped by shipment."""
    grouped: dict[str, list[dict]] = {}
    for record in load(root, "ground_truth/fields.json"):
        grouped.setdefault(record["shipment_id"], []).append(record)
    return grouped


@pytest.fixture(scope="module")
def labels(root: Path) -> dict[str, dict]:
    return {x["shipment_id"]: x for x in load(root, "ground_truth/labels.json")}


def page_text(path: Path) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(path).pages)


def test_forty_shipments_each_have_the_four_documents(root, records) -> None:
    assert len(records) == 40
    for documents in records.values():
        assert sorted(d["document_type"] for d in documents) == sorted(DOCUMENT_TYPES)
    assert len(list(root.rglob("*.pdf"))) == 160


def test_references_are_unique_and_resolve(root, records, labels) -> None:
    documents = [d for group in records.values() for d in group]
    assert len({d["document_id"] for d in documents}) == 160
    assert labels.keys() == records.keys()
    listed = {(root / d["path"]) for d in documents}
    assert listed == set(root.rglob("*.pdf"))
    for document in documents:
        split = labels[document["shipment_id"]]["split"]
        assert document["path"].startswith(f"inputs/{split}/{document['shipment_id']}/")


def test_split_sizes_and_no_leakage(root, labels) -> None:
    splits = load(root, "splits.json")
    assert {k: len(v) for k, v in splits.items()} == {
        "train": 15, "validation": 10, "test": 15,
    }  # fmt: skip
    every_id = [i for ids in splits.values() for i in ids]
    assert len(every_id) == len(set(every_id)) == 40
    for split, ids in splits.items():
        folders = {p.name for p in (root / "inputs" / split).iterdir()}
        assert folders == set(ids)


def test_label_distribution(labels) -> None:
    clean = Counter(x["split"] for x in labels.values() if x["is_clean"])
    assert clean == {"train": 7, "validation": 2, "test": 7}
    for split in ("train", "validation", "test"):
        planted = [
            x["planted"]["category"]
            for x in labels.values()
            if x["split"] == split and not x["is_clean"]
        ]
        assert sorted(planted) == sorted(FINDING_CATEGORIES)


def test_checker_finds_exactly_the_labelled_mismatches(records, labels) -> None:
    for shipment_id, documents in records.items():
        expected = {f["category"] for f in labels[shipment_id]["expected_findings"]}
        assert mismatches(documents) == expected, shipment_id


@pytest.mark.parametrize("seed", [1, 7, 99, 12345])
def test_cases_stay_correct_with_other_seeds(seed: int, tmp_path: Path) -> None:
    build(tmp_path / "other", seed=seed)
    grouped: dict[str, list[dict]] = {}
    for record in load(tmp_path / "other", "ground_truth/fields.json"):
        grouped.setdefault(record["shipment_id"], []).append(record)
    for label in load(tmp_path / "other", "ground_truth/labels.json"):
        expected = {f["category"] for f in label["expected_findings"]}
        assert mismatches(grouped[label["shipment_id"]]) == expected


def test_every_ground_truth_value_is_printed_on_its_page(root, records) -> None:
    for documents in records.values():
        for document in documents:
            text = page_text(root / document["path"])
            for field in document["fields"]:
                assert field["printed_text"] in text, (document["path"], field)


def test_documents_do_not_reveal_labels(root) -> None:
    forbidden = ("discrepan", "planted", "mismatch", "ground truth", "lookalike")
    for path in root.rglob("*.pdf"):
        reader = PdfReader(path)
        visible = page_text(path) + " ".join(str(v) for v in reader.metadata.values())
        assert not [word for word in forbidden if word in visible.lower()], path
        assert "SYNTHETIC SAMPLE" in visible


def test_inputs_folder_holds_only_pdfs(root) -> None:
    files = [p for p in (root / "inputs").rglob("*") if p.is_file()]
    assert {p.suffix for p in files} == {".pdf"}


def test_layouts_vary_evenly_in_every_split(root, records, labels) -> None:
    used = Counter(
        (labels[d["shipment_id"]]["split"], d["document_type"], d["style"])
        for group in records.values()
        for d in group
    )
    assert len(used) == 3 * 4 * 3  # every split, type and style
    assert all(3 <= count <= 5 for count in used.values())


def test_same_seed_gives_identical_files(root, tmp_path: Path) -> None:
    again = build(tmp_path / "again")
    assert again == load(root, "manifest.json")
    for name, digest in again["files_sha256"].items():
        assert (root / name).is_file(), name
        assert len(digest) == 64


def test_generation_date_changes_only_the_manifest_date(root, tmp_path: Path) -> None:
    later = build(tmp_path / "later", day=date(2027, 1, 1))
    original = load(root, "manifest.json")
    assert later.pop("generation_date") != original.pop("generation_date")
    assert later == original


def test_a_different_seed_gives_different_data() -> None:
    assert generate(1) != generate(2)


def test_scale_multiplies_the_case_mix() -> None:
    shipments = generate(SEED, scale=3)
    assert len(shipments) == 120
    assert sum(s.plant is None for s in shipments) == 48
    with pytest.raises(ValueError):
        generate(SEED, scale=0)


def test_command_line_protects_existing_folders(tmp_path: Path, capsys) -> None:
    other = tmp_path / "keep"
    other.mkdir()
    (other / "notes.txt").write_text("mine", encoding="utf-8")
    assert main(["--output", str(other)]) == 1
    assert main(["--output", str(other), "--force"]) == 1
    assert (other / "notes.txt").read_text(encoding="utf-8") == "mine"

    output = tmp_path / "data"
    assert main(["--output", str(output)]) == 0
    assert main(["--output", str(output)]) == 1
    assert main(["--output", str(output), "--force"]) == 0
    assert "40 shipments and 160 PDFs" in capsys.readouterr().out


HELD_OUT = [
    "SHP-0005", "SHP-0010", "SHP-0013", "SHP-0015", "SHP-0019",
    "SHP-0020", "SHP-0021", "SHP-0023", "SHP-0024", "SHP-0025",
    "SHP-0026", "SHP-0028", "SHP-0029", "SHP-0038", "SHP-0039",
]  # fmt: skip


def test_held_out_shipments_have_not_changed(root) -> None:
    """If this fails, the evaluation set moved: bump the generator version."""
    assert load(root, "splits.json")["test"] == HELD_OUT
