"""Runtime configuration, read from environment variables and an optional ``.env`` file.

Real environment variables take precedence over ``.env``, so the same code works on a
laptop, in Docker and in CI. See ``.env.example`` for every variable.
"""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class WarehouseSettings(BaseSettings):
    """Connection to the Postgres warehouse (``WAREHOUSE_*`` variables)."""

    model_config = SettingsConfigDict(env_prefix="WAREHOUSE_", env_file=".env", extra="ignore")

    host: str = "127.0.0.1"
    port: int = 5433
    db: str = "energy"
    user: str = "energy"
    password: SecretStr  # no default on purpose: missing credentials must fail loudly


class IngestionSettings(BaseSettings):
    """Behaviour of the ingestion itself."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    landing_zone_path: Path = Path("data/raw")
    request_pause_seconds: float = 0.5  # the APIs do not document rate limits
