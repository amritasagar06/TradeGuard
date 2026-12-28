"""Draw one document as a small PDF.

This module is given a document and a style, never a label, so the answer cannot
leak onto the page.
"""

from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.synthetic.layouts import PrintedField, Style, printed_fields
from app.synthetic.models import Document

TITLES = {
    "purchase_order": "PURCHASE ORDER",
    "commercial_invoice": "COMMERCIAL INVOICE",
    "packing_list": "PACKING LIST",
    "bill_of_lading": "BILL OF LADING",
}
NOTICE = "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT"


class _InvariantCanvas(Canvas):
    """Leaves out timestamps and random IDs, so equal input gives equal bytes."""

    def __init__(self, *args, **kwargs) -> None:
        kwargs["invariant"] = 1
        super().__init__(*args, **kwargs)


def _table(rows: list[list[str]], style: Style, header_row: bool) -> Table:
    commands = [
        ("FONT", (0, 0), (-1, -1), style.font, 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if header_row:
        commands += [
            ("FONT", (0, 0), (-1, 0), style.bold, 8),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.black),
        ]
    if style.grid:
        commands.append(("GRID", (0, 0), (-1, -1), 0.3, colors.grey))
    elif header_row:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde6f0")))
    return Table(rows, style=TableStyle(commands), hAlign="LEFT", repeatRows=header_row)


def _pairs(fields: list[PrintedField], style: Style, columns: int) -> Table:
    cells = [(f"{style.labels[f.field_name]}:", f.printed_text) for f in fields]
    rows = []
    for start in range(0, len(cells), columns):
        row = [text for cell in cells[start : start + columns] for text in cell]
        rows.append(row + [""] * (columns * 2 - len(row)))
    return _table(rows, style, header_row=False)


def render_pdf(document: Document, style: Style, path: Path) -> list[PrintedField]:
    """Write the PDF and return what was printed on it."""
    fields = printed_fields(document, style)
    header = [f for f in fields if f.section == "header"]
    lines = [f for f in fields if f.section == "line"]
    totals = [f for f in fields if f.section == "totals"]
    title = TITLES[document.document_type]

    story = [
        Paragraph(title, ParagraphStyle("title", fontName=style.bold, fontSize=15)),
        Spacer(1, 14),
        _pairs(header, style, style.header_columns),
        Spacer(1, 12),
    ]
    if lines:
        names = [f.field_name for f in lines if f.line_number == 1]
        rows = [[style.labels[n] for n in names]]
        for number in sorted({f.line_number for f in lines}):
            by_name = {f.field_name: f for f in lines if f.line_number == number}
            rows.append([by_name[n].printed_text for n in names])
        story += [_table(rows, style, header_row=True), Spacer(1, 12)]
    if totals:
        story.append(_pairs(totals, style, 1))

    def footer(canvas: Canvas, _: SimpleDocTemplate) -> None:
        canvas.setFont(style.font, 7)
        canvas.drawString(36, 24, NOTICE)

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4) if style.name == "compact" else A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
        title=title,
        author="TradeGuard synthetic generator",
        subject=NOTICE,
    ).build(
        story, onFirstPage=footer, onLaterPages=footer, canvasmaker=_InvariantCanvas
    )
    path.write_bytes(buffer.getvalue())
    return fields
