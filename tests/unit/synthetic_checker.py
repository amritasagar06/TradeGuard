"""A small, test-only consistency checker for generated data.

It works from the ground-truth fields alone and never sees the labels, so it can
confirm that clean shipments are consistent and planted errors are real. It is
not the reconciliation engine (Day 7): it assumes matching line order and
well-formed values.
"""

from datetime import date
from decimal import Decimal

REQUIRED = {
    "purchase_order": {"po_number", "po_date", "seller_name", "buyer_name", "currency"},
    "commercial_invoice": {
        "invoice_number", "invoice_date", "seller_name", "buyer_name",
        "po_reference", "currency", "grand_total",
    },
    "packing_list": {"po_reference", "package_count", "gross_weight"},
    "bill_of_lading": {
        "bl_number", "shipper_name", "consignee_name", "goods_description",
        "package_count", "gross_weight", "on_board_date",
    },
}  # fmt: skip


class Doc:
    def __init__(self, record: dict) -> None:
        self.values: dict[str, str] = {}
        rows: dict[int, dict[str, str]] = {}
        for field in record["fields"]:
            if field["section"] == "line":
                row = rows.setdefault(field["line_number"], {})
                row[field["field_name"]] = field["value"]
            else:
                self.values[field["field_name"]] = field["value"]
        self.lines = [rows[number] for number in sorted(rows)]

    def column(self, name: str) -> list[str]:
        return [line[name] for line in self.lines]


def arithmetic_ok(doc: Doc) -> bool:
    lines_ok = all(
        Decimal(x["quantity"]) * Decimal(x["unit_price"]) == Decimal(x["line_total"])
        for x in doc.lines
    )
    subtotal = sum(Decimal(v) for v in doc.column("line_total"))
    charges = sum(Decimal(doc.values[n]) for n in ("freight", "insurance", "tax"))
    return (
        lines_ok
        and subtotal == Decimal(doc.values["subtotal"])
        and subtotal + charges == Decimal(doc.values["grand_total"])
    )


def mismatches(records: list[dict]) -> set[str]:
    docs = {r["document_type"]: Doc(r) for r in records}
    po, ci = docs["purchase_order"], docs["commercial_invoice"]
    pl, bl = docs["packing_list"], docs["bill_of_lading"]
    found = set()

    if any(REQUIRED[name] - doc.values.keys() for name, doc in docs.items()):
        found.add("missing_required_fields")
    if not po.column("sku") == ci.column("sku") == pl.column("sku"):
        found.add("product_identifier")
    if not po.column("quantity") == ci.column("quantity") == pl.column("quantity"):
        found.add("quantity")

    ci_currency = ci.values.get("currency", "").replace("US$", "USD")
    if ci_currency and ci_currency != po.values["currency"]:
        found.add("currency")
    comparable = ci_currency == po.values["currency"]
    if comparable and po.column("unit_price") != ci.column("unit_price"):
        found.add("unit_price")
    if not (arithmetic_ok(po) and arithmetic_ok(ci)) or (
        comparable and po.values["grand_total"] != ci.values["grand_total"]
    ):
        found.add("total_value")

    on_board = bl.values.get("on_board_date")
    ordered = [po.values["po_date"], ci.values["invoice_date"],
               pl.values["packing_date"]]  # fmt: skip
    if ordered != sorted(ordered) or (
        on_board
        and not (
            date.fromisoformat(pl.values["packing_date"])
            <= date.fromisoformat(on_board)
            <= date.fromisoformat(po.values["latest_shipment_date"])
        )
    ):
        found.add("date")

    packed_count = pl.values.get("package_count")
    if packed_count and packed_count != bl.values["package_count"]:
        found.add("weight_package_count")
    if "gross_weight" in pl.values:
        packed = Decimal(pl.values["gross_weight"])
        shipped = Decimal(bl.values["gross_weight"])
        if bl.values["weight_unit"] == "lb":
            shipped *= Decimal("0.45359237")
        if abs(packed - shipped) > packed * Decimal("0.005"):
            found.add("weight_package_count")
    return found
