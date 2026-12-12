"""Standalone configuration for the RetailFlow ETL engine."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class EtlSettings(BaseSettings):
    """ETL configuration read purely from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    log_level: str = Field(default="INFO")
    postgres_user: str = Field(default="retailflow")
    postgres_password: str = Field(default="")
    postgres_db: str = Field(default="retailflow")
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5433)
    database_url: str | None = Field(default=None)

    data_dir: Path = Field(default=Path("./data"))
    external_sales_api_url: str = Field(default="http://localhost:8001")
    external_sales_api_timeout: int = Field(default=10)
    external_sales_api_max_retries: int = Field(default=3)

    @computed_field
    @property
    def sqlalchemy_database_url(self) -> str:
        """Build database connection string if DATABASE_URL is unset."""
        if self.database_url:
            return self.database_url
        auth = f"{self.postgres_user}:{self.postgres_password}" if self.postgres_password else self.postgres_user
        return f"postgresql+psycopg2://{auth}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"


@lru_cache(maxsize=1)
def get_etl_settings() -> EtlSettings:
    """Return cached ETL settings singleton."""
    return EtlSettings()
