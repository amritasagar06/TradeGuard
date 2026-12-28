"""Small data-access functions.

Each takes an open session and does not commit. The caller decides where the
transaction ends, so several writes can succeed or fail together.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Document,
    ExtractionRecord,
    Finding,
    FindingSource,
    Shipment,
)


def add_shipment(session: Session, reference: str) -> Shipment:
    shipment = Shipment(reference=reference)
    session.add(shipment)
    session.flush()  # Send the INSERT now so the database fills in the ID.
    return shipment


def get_shipment(session: Session, reference: str) -> Shipment | None:
    return session.scalar(select(Shipment).where(Shipment.reference == reference))


def add_finding(
    session: Session, finding: Finding, source_ids: Sequence[uuid.UUID]
) -> Finding:
    """Save a finding and its sources, which must belong to the same shipment.

    Foreign keys prove each source exists, but not that it is from this
    shipment, so that rule is checked here.
    """
    wanted = set(source_ids)
    found = session.scalar(
        select(func.count())
        .select_from(ExtractionRecord)
        .join(Document, Document.id == ExtractionRecord.document_id)
        .where(
            ExtractionRecord.id.in_(wanted),
            Document.shipment_id == finding.shipment_id,
        )
    )
    if found != len(wanted):
        raise ValueError("every source must belong to the finding's shipment")
    session.add(finding)
    session.flush()
    session.add_all(
        FindingSource(finding_id=finding.id, extraction_record_id=source_id)
        for source_id in wanted
    )
    session.flush()
    return finding
