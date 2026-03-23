"""Book endpoints: CRUD, upload, borrow, return."""

import json
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.dependencies import get_book_service, get_current_user_id
from app.schemas.book import (
    BookCreateRequest,
    BookListResponse,
    BookResponse,
    BookUpdateRequest,
    BorrowResponse,
)
from app.services.book import BookService

router = APIRouter(prefix="/books", tags=["Books"])


@router.post("", response_model=BookResponse, status_code=201)
async def create_book(
    file: UploadFile = File(..., description="The book file (PDF or TXT)"),
    metadata: str = Form(
        ...,
        description="JSON string with title, author, isbn, genre, tags, description, total_copies",
    ),
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BookResponse:
    """Upload a book file with metadata. Triggers async AI summarization."""
    data = BookCreateRequest(**json.loads(metadata))
    return await svc.create_book(data, file)


@router.get("", response_model=BookListResponse)
async def list_books(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BookListResponse:
    """List books with pagination."""
    return await svc.list_books(page, page_size)


@router.get("/{book_id}", response_model=BookResponse)
async def get_book(
    book_id: uuid.UUID,
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BookResponse:
    return await svc.get_book(book_id)


@router.put("/{book_id}", response_model=BookResponse)
async def update_book(
    book_id: uuid.UUID,
    data: BookUpdateRequest,
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BookResponse:
    return await svc.update_book(book_id, data)


@router.delete("/{book_id}", status_code=204)
async def delete_book(
    book_id: uuid.UUID,
    _user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> None:
    await svc.delete_book(book_id)


@router.post("/{book_id}/borrow", response_model=BorrowResponse, status_code=201)
async def borrow_book(
    book_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BorrowResponse:
    return await svc.borrow_book(book_id, user_id)


@router.post("/{book_id}/return", response_model=BorrowResponse)
async def return_book(
    book_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    svc: BookService = Depends(get_book_service),
) -> BorrowResponse:
    return await svc.return_book(book_id, user_id)
