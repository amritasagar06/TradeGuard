"""Errors that are safe to show to the person who made the request."""


class UploadError(Exception):
    """The upload was refused. Nothing was stored or recorded."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
