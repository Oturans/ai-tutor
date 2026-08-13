"""baseline current schema

Revision ID: 6098e25684a8
Revises: 
Create Date: 2026-08-13 19:46:25.178437

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6098e25684a8'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create initial tables matching the current SQLModel schema."""
    op.create_table(
        'session',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('topic_id', sa.String(), nullable=False),
        sa.Column('mode', sa.String(), nullable=False),
        sa.Column('character', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('duration_sec', sa.Integer(), nullable=False),
        sa.Column('radar_json', sa.String(), nullable=True),
        sa.Column('comment', sa.String(), nullable=True),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'message',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('session_id', sa.String(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('content', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['session.id'], ),
    )
    op.create_table(
        'error',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('session_id', sa.String(), nullable=False),
        sa.Column('type', sa.String(), nullable=False),
        sa.Column('original', sa.String(), nullable=False),
        sa.Column('correction', sa.String(), nullable=False),
        sa.Column('note', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['session.id'], ),
    )
    op.create_table(
        'newword',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('session_id', sa.String(), nullable=False),
        sa.Column('word', sa.String(), nullable=False),
        sa.Column('translation', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['session.id'], ),
    )


def downgrade() -> None:
    """Drop initial tables."""
    op.drop_table('newword')
    op.drop_table('error')
    op.drop_table('message')
    op.drop_table('session')
