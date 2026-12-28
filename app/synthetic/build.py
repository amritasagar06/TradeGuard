"""Build one internally consistent (clean) shipment from a random generator."""

from datetime import date, timedelta
from decimal import Decimal
from random import Random

from app.synthetic.models import Document, Line, money

LB_IN_KG = Decimal("0.45359237")

# Every company is invented.
BUYERS = [
    "Fictional Harbour Trading Pte Ltd",
    "Sample Orchid Imports Pte Ltd",
    "Demo Lantern Distribution Ltd",
    "Placeholder Bay Supplies Ltd",
]
SELLERS = [
    "Invented Valley Manufacturing Co",
    "Mock River Industrial Co",
    "Testbed Components Ltd",
    "Specimen Peak Exports Ltd",
]
# family name -> items of (SKU, description, reworded description, price, kg each)
FAMILIES = {
    "Plumbing fittings": [
        ("VAL-050", "Brass valve 50 mm", "50mm brass valve", "4.50", "0.60"),
        ("VAL-080", "Brass valve 80 mm", "80mm brass valve", "7.20", "1.10"),
        ("ELB-025", "Copper elbow 25 mm", "25mm copper elbow", "1.35", "0.15"),
        ("TEE-032", "Steel tee 32 mm", "32mm steel tee", "2.80", "0.40"),
        ("CPL-040", "PVC coupling 40 mm", "40mm PVC coupling", "0.95", "0.10"),
    ],
    "Electrical accessories": [
        ("CBL-003", "USB cable 3 m", "3m USB cable", "1.80", "0.08"),
        ("PLG-013", "Fused plug 13 A", "13A fused plug", "0.75", "0.07"),
        ("SKT-002", "Twin wall socket", "Wall socket, twin", "3.40", "0.25"),
        ("LMP-009", "LED lamp 9 W", "9W LED lamp", "1.60", "0.09"),
        ("SWT-001", "Single wall switch", "Wall switch, single", "1.15", "0.12"),
    ],
    "Kitchenware": [
        ("PAN-024", "Frying pan 24 cm", "24cm frying pan", "8.90", "0.80"),
        ("POT-018", "Sauce pot 18 cm", "18cm sauce pot", "10.50", "1.20"),
        ("KNF-020", "Chef knife 20 cm", "20cm chef knife", "6.25", "0.20"),
        ("BRD-035", "Cutting board 35 cm", "35cm cutting board", "3.70", "0.90"),
        ("LDL-001", "Steel soup ladle", "Soup ladle, steel", "2.10", "0.18"),
    ],
}


def set_amounts(document: Document) -> None:
    """Recalculate line totals and document totals from quantities and prices."""
    for line in document.lines:
        v = line.values
        v["line_total"] = money(v["quantity"] * v["unit_price"])
    totals = document.totals
    totals["subtotal"] = money(
        sum(line.values["line_total"] for line in document.lines)
    )
    totals["grand_total"] = money(
        totals["subtotal"] + totals["freight"] + totals["insurance"] + totals["tax"]
    )


def build_documents(rng: Random, number: int) -> dict[str, Document]:
    family = rng.choice(sorted(FAMILIES))
    items = rng.sample(FAMILIES[family], rng.randint(2, 4))
    buyer, seller = rng.choice(BUYERS), rng.choice(SELLERS)

    po_date = date(2026, 1, 5) + timedelta(days=rng.randrange(240))
    latest = po_date + timedelta(days=rng.randint(30, 45))
    invoice_date = po_date + timedelta(days=rng.randint(10, 20))
    packing_date = invoice_date + timedelta(days=rng.randint(0, 2))
    on_board = packing_date + timedelta(days=rng.randint(1, 7))

    incoterm = rng.choice(["FOB", "CIF"])
    currency = rng.choice(["USD", "USD", "EUR", "SGD"])
    charges = {"freight": Decimal("0.00"), "insurance": Decimal("0.00")}
    if incoterm == "CIF":
        charges = {
            "freight": money(Decimal(rng.randint(80, 400))),
            "insurance": money(Decimal(rng.randint(10, 60))),
        }

    po_number = f"PO-{number:05d}"
    invoice_number = f"INV-{number + 7000:05d}"

    priced, packed = [], []
    packages, net_total, gross_total = 0, Decimal(0), Decimal(0)
    for sku, description, _, price, unit_kg in items:
        quantity = rng.randint(2, 30) * 20
        common = {
            "sku": sku,
            "description": description,
            "quantity": quantity,
            "unit": "pcs",
        }
        priced.append({**common, "unit_price": money(Decimal(price)), "price_basis": 1})
        cartons = -(-quantity // 50)  # ceiling division: up to 50 pieces per carton
        net = money(quantity * Decimal(unit_kg))
        gross = money(net + cartons * Decimal("0.75"))
        packed.append({**common, "net_weight": net, "gross_weight": gross})
        packages += cartons
        net_total += net
        gross_total += gross

    parties = {"seller_name": seller, "buyer_name": buyer}

    po = Document(
        "purchase_order",
        header={
            "po_number": po_number,
            "po_date": po_date,
            **parties,
            "currency": currency,
            "incoterm": incoterm,
            "latest_shipment_date": latest,
        },
        lines=[Line(dict(v)) for v in priced],
        totals={**charges, "tax": Decimal("0.00")},
    )
    invoice = Document(
        "commercial_invoice",
        header={
            "invoice_number": invoice_number,
            "invoice_date": invoice_date,
            "po_reference": po_number,
            **parties,
            "currency": currency,
            "incoterm": incoterm,
        },
        lines=[Line(dict(v)) for v in priced],
        totals={**charges, "tax": Decimal("0.00")},
    )
    set_amounts(po)
    set_amounts(invoice)

    packing = Document(
        "packing_list",
        header={
            "packing_list_number": f"PL-{number + 3000:05d}",
            "packing_date": packing_date,
            "po_reference": po_number,
            "invoice_reference": invoice_number,
            **parties,
        },
        lines=[Line(v) for v in packed],
        totals={
            "package_count": packages,
            "package_type": "cartons",
            "net_weight": money(net_total),
            "gross_weight": money(gross_total),
            "weight_unit": "kg",
        },
    )
    lading = Document(
        "bill_of_lading",
        header={
            "bl_number": f"BL-{number + 9000:05d}",
            "shipper_name": seller,
            "consignee_name": buyer,
            "po_reference": po_number,
            "on_board_date": on_board,
            "goods_description": family,
        },
        totals={
            "package_count": packages,
            "package_type": "cartons",
            "gross_weight": money(gross_total),
            "weight_unit": "kg",
        },
    )
    return {d.document_type: d for d in (po, invoice, packing, lading)}


def reworded_description(sku: str) -> str:
    for items in FAMILIES.values():
        for item_sku, _, reworded, _, _ in items:
            if item_sku == sku:
                return reworded
    raise KeyError(sku)


def other_sku(sku: str) -> str:
    """A different SKU from the same family: a believable wrong identifier."""
    for items in FAMILIES.values():
        skus = [item[0] for item in items]
        if sku in skus:
            return skus[(skus.index(sku) + 1) % len(skus)]
    raise KeyError(sku)


# Harmless differences. Each one changes how something is written, not what it means.
def use_currency_symbol(documents: dict[str, Document]) -> bool:
    header = documents["commercial_invoice"].header
    if header.get("currency") != "USD":
        return False
    header["currency"] = "US$"
    return True


def reword_descriptions(documents: dict[str, Document]) -> bool:
    for line in documents["commercial_invoice"].lines:
        line.values["description"] = reworded_description(line.values["sku"])
    return True


def weigh_in_pounds(documents: dict[str, Document]) -> bool:
    totals = documents["bill_of_lading"].totals
    pounds = totals["gross_weight"] / LB_IN_KG
    totals["gross_weight"] = pounds.quantize(Decimal("0.1"))
    totals["weight_unit"] = "lb"
    return True


LOOKALIKES = {
    "currency_symbol": use_currency_symbol,
    "reworded_description": reword_descriptions,
    "weight_in_pounds": weigh_in_pounds,
}
