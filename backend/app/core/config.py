"""Application configuration loaded exclusively from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized backend settings backed by environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="RetailFlow")
    app_env: Literal["development", "test", "production"] = Field(default="development")
    log_level: str = Field(default="INFO")
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000")

    postgres_user: str = Field(default="retailflow")
    postgres_password: str = Field(default="")
    postgres_db: str = Field(default="retailflow")
    postgres_host: str = Field(default="localhost")
    postgres_port: int = Field(default=5433)
    database_url: str | None = Field(default=None)

    data_dir: Path = Field(default=Path("./data"))
    max_upload_size_mb: int = Field(default=25)

    external_sales_api_url: str = Field(default="http://localhost:8001")
    external_sales_api_timeout: int = Field(default=10)
    external_sales_api_max_retries: int = Field(default=3)

    @computed_field
    @property
    def sqlalchemy_database_url(self) -> str:
        """Return explicit DATABASE_URL or construct a PostgreSQL DSN."""
        if self.database_url:
            return self.database_url
        auth = f"{self.postgres_user}:{self.postgres_password}" if self.postgres_password else self.postgres_user
        return f"postgresql+psycopg2://{auth}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"

    @computed_field
    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
