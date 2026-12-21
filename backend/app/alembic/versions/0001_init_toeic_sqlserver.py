"""Initial schema for SQL Server: users, items and TOEIC exam tables

Revision ID: 0001_init_toeic
Revises:
Create Date: 2026-12-21

The earlier PostgreSQL-only migrations (uuid_generate_v4, postgresql.UUID)
cannot run on SQL Server, so the schema is created from the current models.
"""

from alembic import op
from sqlmodel import SQLModel

import app.models  # noqa: F401  registers every table on SQLModel.metadata

revision = "0001_init_toeic"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    SQLModel.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    SQLModel.metadata.drop_all(bind=op.get_bind())
