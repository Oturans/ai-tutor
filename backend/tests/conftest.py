from __future__ import annotations

import os

os.environ.setdefault("SKIP_ALEMBIC", "1")
os.environ.setdefault("PRELOAD_WORKERS", "false")

import pytest
from sqlmodel import SQLModel

from app.db.database import get_engine


@pytest.fixture(autouse=True)
def _create_tables():
    """Ensure tables exist before each test, then clean up."""
    SQLModel.metadata.create_all(get_engine())
    yield
    SQLModel.metadata.drop_all(get_engine())
