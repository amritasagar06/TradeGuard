"""Settings read from environment variables."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Database connection settings, read from DB_* environment variables.

    The parts are kept separate so that a password containing characters such as
    `@` or `/` cannot break a hand-built connection string.
    """

    model_config = SettingsConfigDict(env_prefix="DB_")

    host: str = "localhost"
    port: int = 5432
    name: str = "tradeguard"
    user: str = "tradeguard_app"
    password: SecretStr

    def url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.user,
            password=self.password.get_secret_value(),
            host=self.host,
            port=self.port,
            database=self.name,
        )


class UploadSettings(BaseSettings):
    """Upload limits and locations, read from UPLOAD_* environment variables."""

    model_config = SettingsConfigDict(env_prefix="UPLOAD_")

    directory: Path = Path("data/uploads")
    max_bytes: int = 5 * 1024 * 1024
    max_pages: int = 20
    parse_timeout_seconds: float = 60
    # How long a second upload waits for the parser before getting a 503.
    busy_wait_seconds: float = 5
    # Pre-downloaded Docling models. None lets Docling download them itself.
    artifacts_path: Path | None = None
