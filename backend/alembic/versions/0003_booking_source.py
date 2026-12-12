"""add source to bookings (web | admin)

Revision ID: 0003_booking_source
Revises: 0002_delay_minutes
Create Date: 2026-12-11
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_booking_source"
down_revision: str | None = "0002_delay_minutes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bookings",
        sa.Column("source", sa.String(length=8), nullable=False, server_default="web"),
    )


def downgrade() -> None:
    op.drop_column("bookings", "source")
