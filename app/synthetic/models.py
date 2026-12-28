"""Plain data records for one synthetic shipment.

A `Shipment` holds the four documents as typed values. PDF layouts and ground
truth are both produced from these records, so they cannot drift apart.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.db.models import DOCUMENT_TYPES, FINDING_CATEGORIES

__all__ = [
    "DOCUMENT_TYPES",
    "FINDING_CATEGORIES",
    "Value",
    "Line",
    "Document",
    "Plant",
    "Shipment",
    "money",
]

Value = str | int | Decimal | date
CENT = Decimal("0.01")


def money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT)


@dataclass
class Line:
    """One item row. A document uses only the values that apply to it."""

    values: dict[str, Value]


@dataclass
class Document:
    document_type: str
    header: dict[str, Value]
    lines: list[Line] = field(default_factory=list)
    totals: dict[str, Value] = field(default_factory=dict)


@dataclass(frozen=True)
class Plant:
    """The deliberately introduced discrepancy (ground truth only)."""

    category: str
    document_type: str
    field_name: str
    line_number: int | None
    clean_value: str
    planted_value: str | None  # None: the field was removed from the document.
    # Other categories that a correct checker will also report as a mismatch.
    consequential: tuple[str, ...] = ()
    # Checks that cannot be completed because of the planted error.
    blocked: tuple[str, ...] = ()


@dataclass
class Shipment:
    shipment_id: str
    split: str
    documents: dict[str, Document]
    plant: Plant | None = None
    # Harmless differences that a checker must not report.
    lookalikes: tuple[str, ...] = ()
