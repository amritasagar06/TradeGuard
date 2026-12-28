"""Tells Alembic how to reach the database."""

from alembic import context

from app.config import Settings
from app.db.models import Base
from app.db.session import make_engine


def run() -> None:
    # Tests pass a URL directly. Otherwise it comes from DB_* variables.
    url = context.config.attributes.get("url") or Settings().url()
    engine = make_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
