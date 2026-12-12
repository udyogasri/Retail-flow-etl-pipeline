"""System health and readiness endpoints."""

from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.config import get_settings
from app.core.database import check_database_health
from app.schemas.common import ApiResponse
from app.schemas.health import HealthStatus

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=ApiResponse[HealthStatus],
    summary="Check API and database health",
)
def health_check(db: DbSession) -> ApiResponse[HealthStatus]:
    """Verify FastAPI service availability and database connectivity."""
    settings = get_settings()
    db_ok = check_database_health(db)
    return ApiResponse(
        message="Service is healthy",
        data=HealthStatus(
            status="healthy" if db_ok else "degraded",
            app_name=settings.app_name,
            environment=settings.app_env,
            database="connected" if db_ok else "disconnected",
        ),
    )
