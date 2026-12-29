"""Docling behind the `DocumentParser` interface.

Docling is imported only when the first document is parsed, so the rest of the
application and most tests do not need it installed.
"""

import logging
from importlib.metadata import version
from pathlib import Path
from typing import Any

from app.documents.parser import (
    ParsedDocument,
    ParseError,
    missing_words,
    read_text_layer,
)

logger = logging.getLogger(__name__)


class DoclingParser:
    def __init__(
        self,
        artifacts_path: Path | None,
        timeout_seconds: float,
        max_pages: int,
        max_bytes: int,
        threads: int = 2,
    ) -> None:
        self.artifacts_path = artifacts_path
        self.timeout_seconds = timeout_seconds
        self.max_pages = max_pages
        self.max_bytes = max_bytes
        self.threads = threads
        self._converter: Any = None

    def _build(self) -> Any:
        from docling.datamodel.accelerator_options import AcceleratorOptions
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

        logging.getLogger("docling").setLevel(logging.WARNING)
        options = PdfPipelineOptions(
            artifacts_path=self.artifacts_path,
            do_ocr=False,  # Our documents have a text layer.
            do_table_structure=True,  # Line items are needed on Day 6.
            document_timeout=self.timeout_seconds,
            enable_remote_services=False,  # Documents never leave this machine.
            allow_external_plugins=False,
            accelerator_options=AcceleratorOptions(
                device="cpu", num_threads=self.threads
            ),
            # One page at a time keeps memory use down.
            layout_batch_size=1,
            table_batch_size=1,
        )
        return DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
        )

    def parse(self, path: Path) -> ParsedDocument:
        from docling.datamodel.base_models import ConversionStatus
        from docling_core.types.doc import ContentLayer

        if self._converter is None:
            self._converter = self._build()
        result = self._converter.convert(
            path,
            raises_on_error=False,
            max_num_pages=self.max_pages,
            max_file_size=self.max_bytes,
        )
        if result.status not in (
            ConversionStatus.SUCCESS,
            ConversionStatus.PARTIAL_SUCCESS,
        ):
            raise ParseError("parser_error")
        markdown = result.document.export_to_markdown(
            # Docling can mistake a whole page for a picture, and leaves page
            # footers out by default. Keep the text in both.
            traverse_pictures=True,
            included_content_layers={ContentLayer.BODY, ContentLayer.FURNITURE},
            escape_html=False,
            escape_underscores=False,
        )
        source = "docling"
        text_layer = read_text_layer(path)
        missing = len(missing_words(text_layer, markdown))
        if result.status == ConversionStatus.PARTIAL_SUCCESS or missing:
            # Half a document could hide a line item. The PDF's own text is
            # complete, though it has no table structure.
            logger.warning(
                "docling output incomplete: status=%s missing_words=%d",
                result.status.value,
                missing,
            )
            markdown, source = text_layer, "pdf_text_layer"
        if not markdown.strip():
            raise ParseError("no_text")
        return ParsedDocument(
            markdown=markdown,
            structured=result.document.export_to_dict(),
            parser_version=f"docling-slim {version('docling-slim')}",
            text_source=source,
        )
