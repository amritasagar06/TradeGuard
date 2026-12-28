"""Three page styles and the text written for each field.

`printed_fields` decides how every value is written. The PDF and the ground
truth both use its output, so the truth records exactly what is on the page.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.synthetic.models import Document, Value

TOTALS_ORDER = (
    "subtotal", "freight", "insurance", "tax", "grand_total", "package_count",
    "package_type", "net_weight", "gross_weight", "weight_unit",
)  # fmt: skip


@dataclass(frozen=True)
class Style:
    name: str
    font: str
    bold: str
    date_format: str
    thousands: bool
    header_columns: int
    grid: bool
    labels: dict[str, str]
    line_order: tuple[str, ...]


COMMON_ORDER = (
    "sku", "description", "quantity", "unit", "unit_price", "price_basis",
    "line_total", "net_weight", "gross_weight",
)  # fmt: skip

CLASSIC_LABELS = {
    "po_number": "PO Number", "po_date": "PO Date", "invoice_number": "Invoice Number",
    "invoice_date": "Invoice Date", "packing_list_number": "Packing List Number",
    "packing_date": "Packing Date", "bl_number": "B/L Number",
    "po_reference": "PO Reference", "invoice_reference": "Invoice Reference",
    "seller_name": "Seller", "buyer_name": "Buyer", "shipper_name": "Shipper",
    "consignee_name": "Consignee", "currency": "Currency", "incoterm": "Incoterm",
    "latest_shipment_date": "Latest Shipment Date",
    "on_board_date": "Shipped on Board Date",
    "goods_description": "Description of Goods", "sku": "SKU",
    "description": "Description", "quantity": "Quantity", "unit": "Unit",
    "unit_price": "Unit Price", "price_basis": "Per", "line_total": "Line Total",
    "net_weight": "Net Weight", "gross_weight": "Gross Weight",
    "subtotal": "Subtotal", "freight": "Freight", "insurance": "Insurance",
    "tax": "Tax", "grand_total": "Grand Total", "package_count": "Number of Packages",
    "package_type": "Package Type", "weight_unit": "Weight Unit",
}  # fmt: skip

MODERN_LABELS = CLASSIC_LABELS | {
    "po_number": "Order No.", "po_date": "Order Date", "invoice_number": "Invoice No.",
    "invoice_date": "Issued On", "po_reference": "Your Order No.",
    "seller_name": "Supplier", "buyer_name": "Customer",
    "latest_shipment_date": "Ship No Later Than", "on_board_date": "On Board",
    "sku": "Item Code", "quantity": "Qty", "unit": "UOM", "unit_price": "Price",
    "line_total": "Amount", "grand_total": "Total Due",
    "package_count": "Total Packages",
}  # fmt: skip

COMPACT_LABELS = CLASSIC_LABELS | {
    "po_number": "Purchase Order Ref", "po_date": "Dated",
    "invoice_number": "Inv Ref", "invoice_date": "Inv Date",
    "po_reference": "Order Ref", "seller_name": "From", "buyer_name": "To",
    "incoterm": "Delivery Terms", "latest_shipment_date": "Latest Dispatch",
    "on_board_date": "Laden on Board", "sku": "Part No.", "quantity": "Units",
    "unit_price": "Rate", "line_total": "Value", "gross_weight": "Gross Wt",
    "net_weight": "Net Wt", "grand_total": "Total Amount",
    "package_count": "Pkgs",
}  # fmt: skip

STYLES = {
    "classic": Style(
        "classic", "Helvetica", "Helvetica-Bold", "%Y-%m-%d", False, 1, True,
        CLASSIC_LABELS, COMMON_ORDER,
    ),
    "modern": Style(
        "modern", "Times-Roman", "Times-Bold", "%d %b %Y", True, 2, False,
        MODERN_LABELS,
        ("description", "sku", "quantity", "unit", "unit_price", "price_basis",
         "line_total", "net_weight", "gross_weight"),
    ),
    "compact": Style(
        "compact", "Courier", "Courier-Bold", "%B %d, %Y", False, 1, True,
        COMPACT_LABELS,
        ("sku", "quantity", "unit", "description", "price_basis", "unit_price",
         "line_total", "gross_weight", "net_weight"),
    ),
}  # fmt: skip


@dataclass(frozen=True)
class PrintedField:
    section: str  # "header", "line" or "totals"
    field_name: str
    line_number: int | None
    value: str  # Normalised: ISO dates, no thousands separators.
    printed_text: str


def format_value(value: Value, style: Style) -> str:
    if isinstance(value, date):
        return value.strftime(style.date_format)
    if isinstance(value, int | Decimal) and style.thousands:
        return f"{value:,}"
    return str(value)


def normalise(value: Value) -> str:
    return value.isoformat() if isinstance(value, date) else str(value)


def printed_fields(document: Document, style: Style) -> list[PrintedField]:
    def one(section: str, name: str, number: int | None, value: Value):
        text = format_value(value, style)
        return PrintedField(section, name, number, normalise(value), text)

    fields = [one("header", n, None, v) for n, v in document.header.items()]
    for number, line in enumerate(document.lines, start=1):
        fields += [
            one("line", n, number, line.values[n])
            for n in style.line_order
            if n in line.values
        ]
    totals = document.totals
    fields += [one("totals", n, None, totals[n]) for n in TOTALS_ORDER if n in totals]
    return fields
