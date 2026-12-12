"""Export all SQLAlchemy ORM models so Alembic metadata discovery is complete."""

from app.models.analytics import DimCustomer, DimDate, DimProduct, FactSales
from app.models.base import Base
from app.models.operations import (
    DataQualityResult,
    DataSource,
    EtlWatermark,
    PipelineConfig,
    PipelineRun,
    PipelineRunLog,
    RejectedRecord,
)
from app.models.raw import RawCustomer, RawOrder, RawProduct
from app.models.staging import StgCustomer, StgOrder, StgProduct

__all__ = [
    "Base",
    "DataQualityResult",
    "DataSource",
    "DimCustomer",
    "DimDate",
    "DimProduct",
    "EtlWatermark",
    "FactSales",
    "PipelineConfig",
    "PipelineRun",
    "PipelineRunLog",
    "RawCustomer",
    "RawOrder",
    "RawProduct",
    "RejectedRecord",
    "StgCustomer",
    "StgOrder",
    "StgProduct",
]
