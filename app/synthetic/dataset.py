"""Decide which shipment is which, then build and alter each one.

Every random choice comes from a generator seeded with text made from the seed,
so one shipment's choices do not shift when another shipment changes.
"""

from random import Random

from app.synthetic.build import LOOKALIKES, build_documents
from app.synthetic.models import FINDING_CATEGORIES, Shipment
from app.synthetic.plant import PLANTERS

DEFAULT_SEED = 20261228

# split -> (plant variant, clean shipments). Each split also gets every category once.
SPLITS = {"train": (0, 7), "validation": (1, 2), "test": (2, 7)}


def planned_cases(scale: int) -> list[tuple[str, str | None, int]]:
    """(split, planted category or None, variant) for every shipment."""
    cases: list[tuple[str, str | None, int]] = []
    for split, (variant, clean) in SPLITS.items():
        labels = [*FINDING_CATEGORIES, *([None] * clean)]
        cases += [(split, label, variant) for label in labels] * scale
    return cases


def generate(seed: int = DEFAULT_SEED, scale: int = 1) -> list[Shipment]:
    """Return 40 x `scale` shipments, ordered by ID."""
    if scale < 1:
        raise ValueError("scale must be at least 1")
    cases = planned_cases(scale)
    # Shuffle so that a shipment's number says nothing about its label or split.
    Random(f"{seed}:order").shuffle(cases)

    shipments = []
    for number, (split, category, variant) in enumerate(cases, start=1):
        shipment_id = f"SHP-{number:04d}"
        rng = Random(f"{seed}:{shipment_id}")
        documents = build_documents(rng, number)
        plant = PLANTERS[category](documents, rng, variant) if category else None

        # Harmless differences appear in clean and discrepant cases alike, so
        # their presence gives nothing away.
        lookalikes = []
        for name, apply in LOOKALIKES.items():
            wanted = rng.random() < 0.3
            clashes = plant is not None and (
                (name == "currency_symbol"
                 and plant.category in ("currency", "missing_required_fields"))
                or (name == "weight_in_pounds"
                    and plant.category
                    in ("weight_package_count", "missing_required_fields"))
            )  # fmt: skip
            if wanted and not clashes and apply(documents):
                lookalikes.append(name)

        shipments.append(
            Shipment(shipment_id, split, documents, plant, tuple(lookalikes))
        )
    return shipments
