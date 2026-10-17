"""Account features: 2FA, check-ins, notifications, sharing, API keys.

Revision ID: 0005_account_features
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_account_features"
down_revision = "0001_baseline"


def upgrade() -> None:
    op.add_column("users", sa.Column("two_factor_enabled", sa.Boolean(), nullable=True, server_default=sa.false()))
    op.create_table(
        "daily_checkins",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.String(32), index=True),
        sa.Column("day", sa.String(10), index=True),
        sa.Column("feeling", sa.String(12)),
        sa.Column("note", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("user_id", sa.String(32), index=True),
        sa.Column("kind", sa.String(24)),
        sa.Column("title", sa.String(200)),
        sa.Column("body", sa.String(600)),
        sa.Column("read", sa.Boolean()),
        sa.Column("created_at", sa.DateTime(timezone=True), index=True),
    )
    op.create_table(
        "share_links",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("report_id", sa.String(32), index=True),
        sa.Column("owner_id", sa.String(32), index=True),
        sa.Column("token_hash", sa.String(64), index=True),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
        sa.Column("revoked", sa.Boolean()),
    )
    op.create_table(
        "api_keys",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.String(32), index=True),
        sa.Column("label", sa.String(80)),
        sa.Column("key_hash", sa.String(64), index=True),
        sa.Column("prefix", sa.String(12)),
        sa.Column("revoked", sa.Boolean()),
        sa.Column("calls_today", sa.Integer()),
        sa.Column("calls_day", sa.String(10)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "two_factor",
        sa.Column("user_id", sa.String(32), primary_key=True),
        sa.Column("secret", sa.String(64)),
        sa.Column("confirmed", sa.Boolean()),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    pass
