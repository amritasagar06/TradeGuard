"""Document upload endpoint."""

import logging
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.documents.errors import UploadError
from app.documents.service import Upload

logger = logging.getLogger(__name__)
router = APIRouter()

DocumentType = Literal[
    "purchase_order", "commercial_invoice", "packing_list", "bill_of_lading"
]


class DocumentResponse(BaseModel):
    document_id: uuid.UUID
    shipment_reference: str
    document_type: str
    parser_status: Literal["parsed", "failed"]
    parser_error: str | None
    page_count: int | None
    text_source: Literal["docling", "pdf_text_layer"] | None
    sha256: str
    size_bytes: int


# A plain `def`, so FastAPI runs the slow parsing in a thread and /health
# keeps answering.
@router.post(
    "/shipments/{reference}/documents",
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Unknown shipment"},
        409: {"description": "Already uploaded and parsed"},
        413: {"description": "File too large"},
        415: {"description": "Not a PDF"},
        503: {"description": "Parser busy or database unavailable"},
    },
)
def upload_document(
    reference: str,
    request: Request,
    document_type: Annotated[DocumentType, Form()],
    file: Annotated[UploadFile, File()],
) -> DocumentResponse:
    """Store one PDF for a shipment and parse it.

    A 201 means the document was recorded. Check `parser_status`: a PDF that is
    encrypted or damaged is recorded as `failed` with a `parser_error` code.
    """
    service = request.app.state.intake
    # Read one byte more than allowed, which is enough to know it is too big.
    data = file.file.read(service.settings.max_bytes + 1)
    upload = Upload(
        reference=reference,
        document_type=document_type,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
    )
    try:
        outcome = service.ingest(upload)
    except SQLAlchemyError as error:
        logger.error("upload failed: database %s", type(error).__name__)
        raise UploadError(
            503, "database_unavailable", "The database is unavailable."
        ) from error
    except OSError as error:
        logger.error("upload failed: storage %s", type(error).__name__)
        raise UploadError(
            503, "storage_unavailable", "The file could not be saved."
        ) from error
    return DocumentResponse.model_validate(outcome, from_attributes=True)
