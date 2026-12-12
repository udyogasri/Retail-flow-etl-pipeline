"""Health check response schema."""

from pydantic import BaseModel


class HealthStatus(BaseModel):
    """Application and database readiness state."""

    status: str
    app_name: str
    environment: str
    database: str
