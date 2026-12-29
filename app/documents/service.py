"""The upload workflow: check, store, record, parse, record again.

Logs carry IDs and error codes only, never filenames or document text.
"""

import hashlib
import json
import logging
import threading
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import UploadSettings
from app.db import repository
from app.db.models import AuditEvent, Document
from app.documents import validation
from app.documents.errors import UploadError
from app.documents.parser import (
    DocumentParser,
    ParsedDocument,
    ParseError,
    inspect_pdf,
)
from app.documents.storage import Storage

logger = logging.getLogger(__name__)

ACTOR = "api"  # There are no user accounts until Day 15.


@dataclass(frozen=True)
class Upload:
    reference: str
    document_type: str
    filename: str | None
    content_type: str | None
    data: bytes


@dataclass(frozen=True)
class Outcome:
    document_id: uuid.UUID
    shipment_reference: str
    document_type: str
    parser_status: str
    parser_error: str | None
    page_count: int | None
    text_source: str | None
    sha256: str
    size_bytes: int


class IntakeService:
    def __init__(
        self, engine: Engine, parser: DocumentParser, settings: UploadSettings
    ) -> None:
        self.engine = engine
        self.parser = parser
        self.settings = settings
        self.storage = Storage(settings.directory)
        # One document at a time: parsing is memory hungry.
        self._lock = threading.Lock()

    def ingest(self, upload: Upload) -> Outcome:
        reference = validation.check_reference(upload.reference)
        name = validation.display_name(upload.filename)
        validation.check_file(
            name, upload.content_type, upload.data, self.settings.max_bytes
        )
        if not self._lock.acquire(timeout=self.settings.busy_wait_seconds):
            raise UploadError(
                503, "parser_busy", "Another document is being parsed. Try again."
            )
        try:
            document_id = self._record_upload(reference, name, upload)
            parsed, pages, error = self._parse(document_id)
            return self._record_result(document_id, reference, parsed, pages, error)
        finally:
            self._lock.release()

    def _record_upload(self, reference: str, name: str, upload: Upload) -> uuid.UUID:
        digest = hashlib.sha256(upload.data).hexdigest()
        try:
            with Session(self.engine) as session, session.begin():
                shipment = repository.get_shipment(session, reference)
                if shipment is None:
                    raise UploadError(
                        404, "shipment_not_found", "No shipment has that ID."
                    )
                document = session.scalar(
                    select(Document).where(
                        Document.shipment_id == shipment.id,
                        Document.document_type == upload.document_type,
                    )
                )
                if document is None:
                    document = Document(
                        id=uuid.uuid4(),
                        shipment_id=shipment.id,
                        document_type=upload.document_type,
                    )
                    session.add(document)
                elif document.parser_status == "parsed":
                    raise UploadError(
                        409,
                        "document_exists",
                        "This shipment already has a parsed document of this type.",
                    )
                # A failed or interrupted document may be replaced.
                document.original_filename = name
                document.sha256 = digest
                document.size_bytes = len(upload.data)
                document.parser_status = "pending"
                document.parser_error = None
                document.parser_version = None
                document.page_count = None
                session.flush()
                self.storage.delete(document.id, ".json")
                self.storage.write(document.id, ".pdf", upload.data)
                self._audit(
                    session,
                    shipment.id,
                    "document_uploaded",
                    {"document_id": str(document.id), "sha256": digest},
                )
                return document.id
        except IntegrityError as error:
            raise UploadError(
                409, "document_exists", "This document is already being uploaded."
            ) from error

    def _parse(
        self, document_id: uuid.UUID
    ) -> tuple[ParsedDocument | None, int | None, str | None]:
        path = self.storage.path_for(document_id, ".pdf")
        pages = None
        try:
            pages = inspect_pdf(path, self.settings.max_pages)
            parsed = self.parser.parse(path)
            output = {
                "parser_version": parsed.parser_version,
                "text_source": parsed.text_source,
                "markdown": parsed.markdown,
                "structured": parsed.structured,
            }
            try:
                self.storage.write(
                    document_id, ".json", json.dumps(output).encode("utf-8")
                )
            except OSError as error:
                raise ParseError("storage_error") from error
        except ParseError as error:
            logger.warning("parse failed: document=%s code=%s", document_id, error.code)
            return None, pages, error.code
        except Exception as error:  # A parser bug must not take down the request.
            # The type only: messages and tracebacks can quote document content.
            logger.error(
                "parser crashed: document=%s type=%s",
                document_id,
                type(error).__name__,
            )
            return None, pages, "parser_error"
        return parsed, pages, None

    def _record_result(
        self,
        document_id: uuid.UUID,
        reference: str,
        parsed: ParsedDocument | None,
        pages: int | None,
        error: str | None,
    ) -> Outcome:
        with Session(self.engine) as session, session.begin():
            document = session.get_one(Document, document_id)
            document.parser_status = "failed" if error else "parsed"
            document.parser_error = error
            document.parser_version = parsed.parser_version if parsed else None
            document.page_count = pages
            source = parsed.text_source if parsed and not error else None
            self._audit(
                session,
                document.shipment_id,
                "document_parse_failed" if error else "document_parsed",
                {
                    "document_id": str(document_id),
                    "error": error,
                    "text_source": source,
                },
            )
            return Outcome(
                document_id=document_id,
                shipment_reference=reference,
                document_type=document.document_type,
                parser_status=document.parser_status,
                parser_error=error,
                page_count=pages,
                text_source=source,
                sha256=document.sha256,
                size_bytes=document.size_bytes,
            )

    def _audit(
        self,
        session: Session,
        shipment_id: uuid.UUID,
        event_type: str,
        details: dict[str, Any],
    ) -> None:
        session.add(
            AuditEvent(
                shipment_id=shipment_id,
                event_type=event_type,
                actor=ACTOR,
                details=details,
            )
        )
