"""use timezone aware datetimes

Revision ID: 85a7f4df3f26
Revises: 6098e25684a8
Create Date: 2026-08-13 19:47:09.546116

"""
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '85a7f4df3f26'
down_revision: Union[str, Sequence[str], None] = '6098e25684a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _recreate_all_tables_sqlite(conn) -> None:
    """Recreate tables with timezone-aware datetimes and valid FKs.

    SQLite requires table recreation to alter column types. Because we rename
    the ``session`` table, dependent foreign keys in ``error``/``newword`` must
    be recreated too so they reference the new ``session`` table.
    """
    table_defs = {
        "session": {
            "columns": [
                sa.Column("id", sa.String(), nullable=False),
                sa.Column("topic_id", sa.String(), nullable=False),
                sa.Column("mode", sa.String(), nullable=False),
                sa.Column("character", sa.String(), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                sa.Column("duration_sec", sa.Integer(), nullable=False),
                sa.Column("radar_json", sa.String(), nullable=True),
                sa.Column("comment", sa.String(), nullable=True),
                sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
        },
        "message": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("role", sa.String(), nullable=False),
                sa.Column("content", sa.String(), nullable=False),
                sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
        "error": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("type", sa.String(), nullable=False),
                sa.Column("original", sa.String(), nullable=False),
                sa.Column("correction", sa.String(), nullable=False),
                sa.Column("note", sa.String(), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
        "newword": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("word", sa.String(), nullable=False),
                sa.Column("translation", sa.String(), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
    }

    rows = {}
    for table_name in table_defs:
        rows[table_name] = conn.execute(sa.text(f"SELECT * FROM {table_name}")).mappings().all()
        op.rename_table(table_name, f"{table_name}_old")

    for table_name, meta in table_defs.items():
        parts = list(meta["columns"]) + [meta["pk"]]
        if "fk" in meta:
            parts.append(meta["fk"])
        op.create_table(table_name, *parts)

    for table_name, meta in table_defs.items():
        columns = meta["columns"]
        col_names = [c.name for c in columns]
        placeholders = ", ".join([f":{c}" for c in col_names])
        for row in rows[table_name]:
            values = []
            for col in columns:
                val = row[col.name]
                if isinstance(val, datetime) and val.tzinfo is None:
                    val = val.replace(tzinfo=timezone.utc)
                values.append(val)
            conn.execute(
                sa.text(f"INSERT INTO {table_name} ({', '.join(col_names)}) VALUES ({placeholders})"),
                dict(zip(col_names, values)),
            )

    for table_name in table_defs:
        op.drop_table(f"{table_name}_old")


def _revert_all_tables_sqlite(conn) -> None:
    """Revert timezone-aware datetime columns back to naive for SQLite."""
    table_defs = {
        "session": {
            "columns": [
                sa.Column("id", sa.String(), nullable=False),
                sa.Column("topic_id", sa.String(), nullable=False),
                sa.Column("mode", sa.String(), nullable=False),
                sa.Column("character", sa.String(), nullable=False),
                sa.Column("created_at", sa.DATETIME(), nullable=False),
                sa.Column("duration_sec", sa.Integer(), nullable=False),
                sa.Column("radar_json", sa.String(), nullable=True),
                sa.Column("comment", sa.String(), nullable=True),
                sa.Column("ended_at", sa.DATETIME(), nullable=True),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
        },
        "message": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("role", sa.String(), nullable=False),
                sa.Column("content", sa.String(), nullable=False),
                sa.Column("created_at", sa.DATETIME(), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
        "error": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("type", sa.String(), nullable=False),
                sa.Column("original", sa.String(), nullable=False),
                sa.Column("correction", sa.String(), nullable=False),
                sa.Column("note", sa.String(), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
        "newword": {
            "columns": [
                sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                sa.Column("session_id", sa.String(), nullable=False),
                sa.Column("word", sa.String(), nullable=False),
                sa.Column("translation", sa.String(), nullable=False),
            ],
            "pk": sa.PrimaryKeyConstraint("id"),
            "fk": sa.ForeignKeyConstraint(["session_id"], ["session.id"]),
        },
    }

    rows = {}
    for table_name in table_defs:
        rows[table_name] = conn.execute(sa.text(f"SELECT * FROM {table_name}")).mappings().all()
        op.rename_table(table_name, f"{table_name}_old")

    for table_name, meta in table_defs.items():
        parts = list(meta["columns"]) + [meta["pk"]]
        if "fk" in meta:
            parts.append(meta["fk"])
        op.create_table(table_name, *parts)

    for table_name, meta in table_defs.items():
        columns = meta["columns"]
        col_names = [c.name for c in columns]
        placeholders = ", ".join([f":{c}" for c in col_names])
        for row in rows[table_name]:
            values = []
            for col in columns:
                val = row[col.name]
                if isinstance(val, datetime) and val.tzinfo is not None:
                    val = val.replace(tzinfo=None)
                values.append(val)
            conn.execute(
                sa.text(f"INSERT INTO {table_name} ({', '.join(col_names)}) VALUES ({placeholders})"),
                dict(zip(col_names, values)),
            )

    for table_name in table_defs:
        op.drop_table(f"{table_name}_old")


def upgrade() -> None:
    """Convert datetime columns to timezone-aware and fix id nullability."""
    dialect = op.get_context().dialect.name

    if dialect == "sqlite":
        conn = op.get_bind()
        _recreate_all_tables_sqlite(conn)
    else:
        # Postgres/MySQL path
        op.alter_column('session', 'created_at',
                   existing_type=sa.DATETIME(),
                   type_=sa.DateTime(timezone=True),
                   existing_nullable=False)
        op.alter_column('session', 'ended_at',
                   existing_type=sa.DATETIME(),
                   type_=sa.DateTime(timezone=True),
                   existing_nullable=True)
        op.alter_column('message', 'created_at',
                   existing_type=sa.DATETIME(),
                   type_=sa.DateTime(timezone=True),
                   existing_nullable=False)
        op.alter_column('error', 'id', existing_type=sa.INTEGER(), nullable=True, autoincrement=True)
        op.alter_column('message', 'id', existing_type=sa.INTEGER(), nullable=True, autoincrement=True)
        op.alter_column('newword', 'id', existing_type=sa.INTEGER(), nullable=True, autoincrement=True)


def downgrade() -> None:
    """Revert timezone-aware datetime columns back to naive."""
    dialect = op.get_context().dialect.name

    if dialect == "sqlite":
        conn = op.get_bind()
        _revert_all_tables_sqlite(conn)
    else:
        op.alter_column('message', 'created_at',
                   existing_type=sa.DateTime(timezone=True),
                   type_=sa.DATETIME(),
                   existing_nullable=False)
        op.alter_column('session', 'ended_at',
                   existing_type=sa.DateTime(timezone=True),
                   type_=sa.DATETIME(),
                   existing_nullable=True)
        op.alter_column('session', 'created_at',
                   existing_type=sa.DateTime(timezone=True),
                   type_=sa.DATETIME(),
                   existing_nullable=False)
        op.alter_column('newword', 'id', existing_type=sa.INTEGER(), nullable=False, autoincrement=True)
        op.alter_column('message', 'id', existing_type=sa.INTEGER(), nullable=False, autoincrement=True)
        op.alter_column('error', 'id', existing_type=sa.INTEGER(), nullable=False, autoincrement=True)
