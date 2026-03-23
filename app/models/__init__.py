"""SQLAlchemy ORM models — imported here so Alembic can auto-detect them."""

from app.models.book import Book
from app.models.borrow import BorrowRecord
from app.models.preference import UserPreference
from app.models.review import Review
from app.models.user import User

__all__ = ["Book", "BorrowRecord", "Review", "User", "UserPreference"]
