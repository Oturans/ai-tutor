from __future__ import annotations

from pathlib import Path
from typing import AsyncIterator

from sqlmodel import Session as DBSession, SQLModel, create_engine, select

import aiosqlite

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "tutor.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            f"sqlite:///{DB_PATH}",
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return _engine


def init_db() -> None:
    SQLModel.metadata.create_all(get_engine())


def get_db_session() -> DBSession:
    return DBSession(get_engine())