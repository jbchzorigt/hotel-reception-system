"""Database session dependency.

Use `DbSession` in path operations:

    @router.get("/items")
    def list_items(db: DbSession):
        ...
"""
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db

DbSession = Annotated[Session, Depends(get_db)]
