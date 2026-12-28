"""Database engine creation."""

from sqlalchemy import URL, Engine, create_engine

TIMEOUT_SECONDS = 3


def make_engine(url: URL) -> Engine:
    """Create a pooled engine. No connection is opened until first use."""
    return create_engine(
        url,
        # Check a pooled connection still works before handing it out.
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": TIMEOUT_SECONDS,
            "options": f"-c statement_timeout={TIMEOUT_SECONDS * 1000}",
        },
    )
