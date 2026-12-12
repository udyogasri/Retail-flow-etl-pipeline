"""Shared FastAPI route dependencies."""

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import PaginationQuery, SortOrder

DbSession = Annotated[Session, Depends(get_db)]


def get_pagination(
    page: int = Query(default=1, ge=1, description="1-indexed page number"),
    page_size: int = Query(default=20, ge=1, le=200, description="Items per page"),
) -> PaginationQuery:
    """Validate and bind standard pagination query parameters."""
    return PaginationQuery(page=page, page_size=page_size)


PaginationDep = Annotated[PaginationQuery, Depends(get_pagination)]
SortOrderQuery = Annotated[SortOrder, Query(description="Sort direction: asc or desc")]
