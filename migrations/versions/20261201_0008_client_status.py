"""Add a status to clients; existing clients become active.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The temporary default backfills existing rows in the same statement (a metadata-only
    # change since PG 11, no table rewrite). It is dropped right after: new clients get their
    # status (`prospect` by default) from the application, not from the database.
    op.add_column(
        "clients",
        sa.Column("status", sa.Text(), server_default="active", nullable=False),
    )
    op.alter_column("clients", "status", server_default=None)
    op.create_check_constraint(
        op.f("ck_clients_status"), "clients", "status IN ('prospect', 'active', 'not_active')"
    )


def downgrade() -> None:
    # Dropping the column drops its check constraint too.
    op.drop_column("clients", "status")
