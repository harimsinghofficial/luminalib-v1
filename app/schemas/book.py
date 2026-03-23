"""Pydantic schemas for book endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class BookCreateRequest(BaseModel):
    title: str = Field(max_length=512)
    author: str = Field(max_length=256)
    isbn: str | None = Field(default=None, max_length=20)
    genre: str | None = Field(default=None, max_length=128)
    tags: list[str] | None = None
    description: str | None = None
    total_copies: int = Field(default=1, ge=1)


class BookUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=512)
    author: str | None = Field(default=None, max_length=256)
    isbn: str | None = Field(default=None, max_length=20)
    genre: str | None = Field(default=None, max_length=128)
    tags: list[str] | None = None
    description: str | None = None
    total_copies: int | None = Field(default=None, ge=1)


class BookResponse(BaseModel):
    id: uuid.UUID
    title: str
    author: str
    isbn: str | None
    genre: str | None
    tags: list[str] | None
    description: str | None
    ai_summary: str | None
    review_consensus: str | None
    total_copies: int
    available_copies: int
    file_type: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BookListResponse(BaseModel):
    items: list[BookResponse]
    total: int
    page: int
    page_size: int


class BorrowResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    book_id: uuid.UUID
    status: str
    borrowed_at: datetime
    returned_at: datetime | None

    model_config = {"from_attributes": True}
