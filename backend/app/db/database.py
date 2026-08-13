from __future__ import annotations

import os
from pathlib import Path

from alembic.config import Config
from sqlmodel import Session as DBSession
from sqlmodel import SQLModel, create_engine

from alembic import command

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "tutor.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DEFAULT_DATABASE_URL = f"sqlite:///{DB_PATH}"

_engine = None


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine():
    global _engine
    if _engine is None:
        url = get_database_url()
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(
            url,
            echo=False,
            connect_args=connect_args,
        )
    return _engine


def init_db() -> None:
    # In production / normal run, use Alembic migrations.
    # Tests can set SKIP_ALEMBIC=1 to use create_all instead.
    if os.environ.get("SKIP_ALEMBIC") == "1":
        SQLModel.metadata.create_all(get_engine())
        return

    backend_dir = Path(__file__).resolve().parent.parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", get_database_url())
    command.upgrade(alembic_cfg, "head")


def get_db_session() -> DBSession:
    return DBSession(get_engine())
