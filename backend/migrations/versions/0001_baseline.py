"""Baseline — creates all tables from the current metadata.

For an EXISTING database (created before Alembic): run
`alembic stamp head` once, then use autogenerate for future changes.

Revision ID: 0001
Revises:
Create Date: 2026-10-06
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Baseline: bring any database up to the full current schema.
    from app.db.database import Base
    from app.db.database import get_engine
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=get_engine())


def downgrade() -> None:
    pass
