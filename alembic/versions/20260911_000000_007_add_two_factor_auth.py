"""Add TOTP two-factor authentication columns to users table.

Revision ID: 007
Revises: 006
Create Date: 2026-09-11 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "007"
down_revision: str | None = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "two_factor_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "users",
        sa.Column("two_factor_secret_encrypted", sa.Text(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "two_factor_backup_codes",
            postgresql.JSONB(),
            nullable=True,
            comment="bcrypt hashes of unused backup codes",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "two_factor_backup_codes")
    op.drop_column("users", "two_factor_secret_encrypted")
    op.drop_column("users", "two_factor_enabled")
