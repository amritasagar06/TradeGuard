"""Write PDFs, ground truth, splits and the manifest to disk.

<output>/inputs/<split>/<shipment>/*.pdf   what the application may read
<output>/ground_truth/*.json               answers, for evaluation only
<output>/splits.json, manifest.json
"""

import hashlib
import json
import shutil
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import date
from importlib.metadata import version
from pathlib import Path
from random import Random

from app.synthetic import GENERATOR_VERSION
from app.synthetic.dataset import SPLITS
from app.synthetic.layouts import STYLES
from app.synthetic.models import DOCUMENT_TYPES, FINDING_CATEGORIES, Shipment
from app.synthetic.render import render_pdf

ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "tradeguard/synthetic")


def document_id(seed: int, shipment_id: str, document_type: str) -> str:
    return str(uuid.uuid5(ID_NAMESPACE, f"{seed}/{shipment_id}/{document_type}"))


def assign_styles(shipments: list[Shipment], seed: int) -> dict[tuple[str, str], str]:
    """Spread the three styles evenly over each split and document type.

    Labels are not looked at, so a style cannot hint at the answer.
    """
    chosen = {}
    for split in SPLITS:
        ids = [s.shipment_id for s in shipments if s.split == split]
        for document_type in DOCUMENT_TYPES:
            names = [list(STYLES)[i % len(STYLES)] for i in range(len(ids))]
            Random(f"{seed}:style:{split}:{document_type}").shuffle(names)
            for shipment_id, name in zip(ids, names, strict=True):
                chosen[shipment_id, document_type] = name
    return chosen


def _write_json(path: Path, data: object) -> None:
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _label(shipment: Shipment) -> dict:
    plant = shipment.plant
    expected = []
    if plant:
        expected = [{"category": plant.category, "role": "primary"}] + [
            {"category": c, "role": "consequential"} for c in plant.consequential
        ]
    return {
        "shipment_id": shipment.shipment_id,
        "split": shipment.split,
        "is_clean": plant is None,
        "planted": asdict(plant) if plant else None,
        "expected_findings": expected,
        "lookalikes": list(shipment.lookalikes),
    }


def prepare_output(output: Path, force: bool) -> None:
    """Never delete a folder that this generator did not create."""
    if output.exists() and any(output.iterdir()):
        if not force:
            raise FileExistsError(f"{output} is not empty; use --force to replace it")
        if not (output / "manifest.json").is_file():
            raise FileExistsError(f"{output} has no manifest.json; not deleting it")
        shutil.rmtree(output)
    (output / "ground_truth").mkdir(parents=True, exist_ok=True)


def write_dataset(
    shipments: list[Shipment],
    output: Path,
    *,
    seed: int,
    scale: int,
    generation_date: date,
    force: bool = False,
) -> dict:
    prepare_output(output, force)
    styles = assign_styles(shipments, seed)
    records, file_hashes = [], {}

    for shipment in shipments:
        folder = output / "inputs" / shipment.split / shipment.shipment_id
        folder.mkdir(parents=True)
        for document_type in DOCUMENT_TYPES:
            path = folder / f"{document_type}.pdf"
            style = STYLES[styles[shipment.shipment_id, document_type]]
            fields = render_pdf(shipment.documents[document_type], style, path)
            relative = path.relative_to(output).as_posix()
            file_hashes[relative] = _sha256(path)
            records.append(
                {
                    "shipment_id": shipment.shipment_id,
                    "document_id": document_id(
                        seed, shipment.shipment_id, document_type
                    ),
                    "document_type": document_type,
                    "path": relative,
                    "style": style.name,
                    "fields": [asdict(f) for f in fields],
                }
            )

    splits = {
        split: [s.shipment_id for s in shipments if s.split == split]
        for split in SPLITS
    }
    labels = [_label(s) for s in shipments]
    _write_json(output / "ground_truth" / "fields.json", records)
    _write_json(output / "ground_truth" / "labels.json", labels)
    _write_json(output / "splits.json", splits)
    for name in ("ground_truth/fields.json", "ground_truth/labels.json", "splits.json"):
        file_hashes[name] = _sha256(output / name)

    planted = Counter(s.plant.category for s in shipments if s.plant)
    manifest = {
        "synthetic_only": True,
        "notice": "Invented data. No real companies, shipments or documents.",
        "generator_version": GENERATOR_VERSION,
        "reportlab_version": version("reportlab"),
        "seed": seed,
        "scale": scale,
        "generation_date": generation_date.isoformat(),
        "counts": {
            "shipments": len(shipments),
            "documents": len(records),
            "clean": sum(s.plant is None for s in shipments),
            "by_category": {c: planted[c] for c in FINDING_CATEGORIES},
            "by_split": {k: len(v) for k, v in splits.items()},
        },
        "schema": {
            "fields.json": [
                "shipment_id",
                "document_id",
                "document_type",
                "path",
                "style",
                "fields[section, field_name, line_number, value, printed_text]",
            ],
            "labels.json": [
                "shipment_id",
                "split",
                "is_clean",
                "planted",
                "expected_findings",
                "lookalikes",
            ],
            "splits.json": ["split name -> shipment IDs"],
        },  # fmt: skip
        "files_sha256": file_hashes,
    }
    _write_json(output / "manifest.json", manifest)
    return manifest
