"""Introduce exactly one known discrepancy into a clean shipment.

`variant` is 0, 1 or 2 (one per split), so each category is planted in three
different ways or places.
"""

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from random import Random

from app.synthetic.build import other_sku, set_amounts
from app.synthetic.models import Document, Plant, money

Documents = dict[str, Document]
Planter = Callable[[Documents, Random, int], Plant]


def _pick_line(rng: Random, document: Document) -> int:
    return rng.randrange(len(document.lines))


def quantity(documents: Documents, rng: Random, variant: int) -> Plant:
    name = ["packing_list", "commercial_invoice", "packing_list"][variant]
    document = documents[name]
    index = _pick_line(rng, document)
    values = document.lines[index].values
    clean = values["quantity"]
    change = rng.choice([5, 10, 20])
    values["quantity"] = (
        clean + change if name == "commercial_invoice" else clean - change
    )
    consequential: tuple[str, ...] = ()
    if name == "commercial_invoice":
        set_amounts(document)  # The invoice still adds up, but differs from the PO.
        consequential = ("total_value",)
    return Plant(
        "quantity", name, "quantity", index + 1,
        str(clean), str(values["quantity"]), consequential,
    )  # fmt: skip


def unit_price(documents: Documents, rng: Random, variant: int) -> Plant:
    document = documents["commercial_invoice"]
    index = _pick_line(rng, document)
    values = document.lines[index].values
    clean = values["unit_price"]
    factor = Decimal(["1.10", "0.95", "1.02"][variant])
    values["unit_price"] = money(clean * factor)
    set_amounts(document)
    return Plant(
        "unit_price", document.document_type, "unit_price", index + 1,
        str(clean), str(values["unit_price"]), ("total_value",),
    )  # fmt: skip


def currency(documents: Documents, rng: Random, variant: int) -> Plant:
    header = documents["commercial_invoice"].header
    clean = header["currency"]
    header["currency"] = rng.choice([c for c in ("USD", "EUR", "SGD") if c != clean])
    # Amounts in different currencies cannot be compared.
    return Plant(
        "currency", "commercial_invoice", "currency", None,
        clean, header["currency"], blocked=("unit_price", "total_value"),
    )  # fmt: skip


def total_value(documents: Documents, rng: Random, variant: int) -> Plant:
    document = documents["commercial_invoice"]
    error = Decimal(["90.00", "0.00", "-10.00"][variant])
    if variant == 1:  # One line total is wrong; everything else is untouched.
        index = _pick_line(rng, document)
        values = document.lines[index].values
        clean = values["line_total"]
        values["line_total"] = clean + Decimal("45.00")
        return Plant(
            "total_value", document.document_type, "line_total", index + 1,
            str(clean), str(values["line_total"]),
        )  # fmt: skip
    clean = document.totals["grand_total"]
    document.totals["grand_total"] = clean + error
    return Plant(
        "total_value", document.document_type, "grand_total", None,
        str(clean), str(clean + error),
    )  # fmt: skip


def shipment_date(documents: Documents, rng: Random, variant: int) -> Plant:
    latest = documents["purchase_order"].header["latest_shipment_date"]
    header = documents["bill_of_lading"].header
    clean = header["on_board_date"]
    header["on_board_date"] = latest + timedelta(days=[8, 3, 1][variant])
    return Plant(
        "date", "bill_of_lading", "on_board_date", None,
        clean.isoformat(), header["on_board_date"].isoformat(),
    )  # fmt: skip


def missing_field(documents: Documents, rng: Random, variant: int) -> Plant:
    name, section, field_name, blocked = [
        ("commercial_invoice", "header", "currency",
         ("currency", "unit_price", "total_value")),
        ("packing_list", "totals", "package_count", ("weight_package_count",)),
        ("bill_of_lading", "header", "on_board_date", ("date",)),
    ][variant]  # fmt: skip
    values = getattr(documents[name], section)
    clean = values.pop(field_name)
    return Plant(
        "missing_required_fields", name, field_name, None,
        str(clean), None, blocked=blocked,
    )  # fmt: skip


def product_identifier(documents: Documents, rng: Random, variant: int) -> Plant:
    name = ["commercial_invoice", "packing_list", "commercial_invoice"][variant]
    document = documents[name]
    index = _pick_line(rng, document)
    values = document.lines[index].values
    clean = values["sku"]
    used = {line.values["sku"] for line in document.lines}
    wrong = other_sku(clean)
    while wrong in used:
        wrong = other_sku(wrong)
        if wrong == clean:  # Every SKU in the family is already on the document.
            wrong = f"{clean}-X"
    values["sku"] = wrong
    return Plant("product_identifier", name, "sku", index + 1, clean, wrong)


def weight_package(documents: Documents, rng: Random, variant: int) -> Plant:
    totals = documents["bill_of_lading"].totals
    field_name = ["package_count", "gross_weight", "package_count"][variant]
    clean = totals[field_name]
    if field_name == "package_count":
        totals[field_name] = clean - rng.choice([1, 2])
    else:
        # About 10% out, far beyond the 0.5% starting tolerance.
        totals[field_name] = money(clean * Decimal("0.90"))
    return Plant(
        "weight_package_count", "bill_of_lading", field_name, None,
        str(clean), str(totals[field_name]),
    )  # fmt: skip


PLANTERS: dict[str, Planter] = {
    "quantity": quantity,
    "unit_price": unit_price,
    "currency": currency,
    "total_value": total_value,
    "date": shipment_date,
    "missing_required_fields": missing_field,
    "product_identifier": product_identifier,
    "weight_package_count": weight_package,
}
