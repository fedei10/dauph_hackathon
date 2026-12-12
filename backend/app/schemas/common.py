"""Response envelope shared by every endpoint:

    {"code": 200, "message": "OK", "data": {...}}
    {"code": 200, "message": "OK", "data": {"items": [...], "pagination": {...}}}
"""

import math
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = Field(examples=[200])
    message: str = Field(examples=["OK"])
    data: T | None = None


class ErrorResponse(BaseModel):
    code: int = Field(examples=[404])
    message: str = Field(examples=["Child not found"])
    data: Any = None


class Pagination(BaseModel):
    page: int = Field(ge=1, examples=[1])
    page_size: int = Field(ge=1, examples=[20])
    total: int = Field(ge=0, examples=[1])
    total_pages: int = Field(ge=0, examples=[1])


class Page(BaseModel, Generic[T]):
    items: list[T]
    pagination: Pagination


class PageParams(BaseModel):
    page: int = 1
    page_size: int = 20

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def ok(data: Any = None, message: str = "OK", code: int = 200) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def paginated(items: list[Any], total: int, params: PageParams) -> dict[str, Any]:
    return {
        "items": items,
        "pagination": {
            "page": params.page,
            "page_size": params.page_size,
            "total": total,
            "total_pages": math.ceil(total / params.page_size) if total else 0,
        },
    }


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing or invalid Clerk session token"},
    403: {"model": ErrorResponse, "description": "Your role on this child does not allow this"},
    404: {"model": ErrorResponse, "description": "Not found, or you have no access to it"},
    422: {"model": ErrorResponse, "description": "Validation failed"},
}
