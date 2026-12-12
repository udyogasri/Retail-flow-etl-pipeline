"""Standardized API envelopes and pagination schemas."""

from math import ceil
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Consistent single-resource or action API response envelope."""

    success: bool = True
    message: str = "OK"
    data: T


class PaginatedData(BaseModel, Generic[T]):
    """Paginated result payload."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(cls, *, items: list[T], total: int, page: int, page_size: int) -> "PaginatedData[T]":
        total_pages = ceil(total / page_size) if page_size > 0 and total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


class PaginatedResponse(BaseModel, Generic[T]):
    """Consistent paginated list response envelope."""

    success: bool = True
    message: str = "OK"
    data: PaginatedData[T]


SortOrder = Literal["asc", "desc"]


class PaginationQuery(BaseModel):
    """Reusable pagination bounds."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)
