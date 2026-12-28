"""FastAPI application with liveness and readiness endpoints."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.config import Settings
from app.db.schema_version import current_revision, expected_revision
from app.db.session import make_engine

logger = logging.getLogger(__name__)


class Status(BaseModel):
    status: str
    reason: str | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Tests pass their own settings."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = make_engine((settings or Settings()).url())
        yield
        app.state.engine.dispose()

    app = FastAPI(title="TradeGuard", version=__version__, lifespan=lifespan)

    @app.get("/health", response_model_exclude_none=True)
    def health() -> Status:
        """Liveness: the process answers. Says nothing about the database."""
        return Status(status="ok")

    @app.get("/ready", response_model_exclude_none=True)
    def ready(request: Request, response: Response) -> Status:
        """Readiness: the database answers and its schema matches this code."""
        try:
            revision = current_revision(request.app.state.engine)
        except SQLAlchemyError as error:
            # Log the error type only: messages can contain connection details.
            logger.warning("readiness check failed: %s", type(error).__name__)
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Status(status="not_ready", reason="database_unavailable")
        if revision != expected_revision():
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Status(status="not_ready", reason="schema_out_of_date")
        return Status(status="ready")

    return app
