"""Fixtures for tests that use the throwaway PostgreSQL database.

They read TEST_DB_* variables, never the DB_* ones the application uses, so they
cannot reach your development data by accident.
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.schema_version import alembic_config
from app.db.session import make_engine


def settings_for(user: str, password_variable: str) -> Settings:
    return Settings(
        host=os.environ["TEST_DB_HOST"],
        port=int(os.environ.get("TEST_DB_PORT", "5432")),
        name="tradeguard",
        user=user,
        password=os.environ[password_variable],
    )


@pytest.fixture(scope="session")
def migration_config() -> Config:
    if "TEST_DB_HOST" not in os.environ:
        pytest.skip("run: docker compose --profile test run --rm --build tests")
    if os.environ.get("TEST_DB_ALLOW_RESET") != "yes":
        pytest.fail("these tests erase tables: set TEST_DB_ALLOW_RESET=yes")
    config = alembic_config()
    owner = settings_for("tradeguard_owner", "TEST_DB_OWNER_PASSWORD")
    config.attributes["url"] = owner.url()
    return config


@pytest.fixture(scope="session")
def app_settings(migration_config: Config) -> Settings:
    """Start from an empty schema, migrate, then return the API's credentials."""
    command.downgrade(migration_config, "base")
    command.upgrade(migration_config, "head")
    return settings_for("tradeguard_app", "TEST_DB_APP_PASSWORD")


@pytest.fixture(scope="session")
def engine(app_settings: Settings) -> Iterator[Engine]:
    engine = make_engine(app_settings.url())
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session whose changes are rolled back after each test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection) as session:
            yield session
        transaction.rollback()
