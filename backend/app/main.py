"""RetailFlow FastAPI application factory and entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import analytics, data, health, logs, pipelines, runs
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    """Create and configure the FastAPI REST application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="RetailFlow ETL & Analytics API",
        description=(
            "Production-style REST API for managing RetailFlow ETL pipelines, "
            "executions, data quality observability, and star-schema analytics."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(pipelines.router, prefix=api_prefix)
    app.include_router(runs.router, prefix=api_prefix)
    app.include_router(data.router, prefix=api_prefix)
    app.include_router(logs.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)

    return app


app = create_app()
