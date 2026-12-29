"""Files on disk, named only by the document's ID."""

import os
import uuid
from pathlib import Path


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, document_id: uuid.UUID, suffix: str) -> Path:
        # Insisting on a UUID object means no client text can reach the path.
        if not isinstance(document_id, uuid.UUID):
            raise TypeError("document_id must be a UUID")
        if suffix not in (".pdf", ".json"):
            raise ValueError("unsupported suffix")
        return self.root / f"{document_id.hex}{suffix}"

    def write(self, document_id: uuid.UUID, suffix: str, data: bytes) -> Path:
        """Write the whole file or nothing: fill a temporary file, then rename."""
        path = self.path_for(document_id, suffix)
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_bytes(data)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return path

    def delete(self, document_id: uuid.UUID, suffix: str) -> None:
        self.path_for(document_id, suffix).unlink(missing_ok=True)
