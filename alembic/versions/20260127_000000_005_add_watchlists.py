"""Add watchlists and watchlist_items tables for Markets feature.

Revision ID: 005
Revises: 004
Create Date: 2026-01-27 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum for watchlist item types
    op.execute(
        "CREATE TYPE watchlistitemtype AS ENUM ('stock', 'mutual_fund', 'etf', 'index')"
    )

    # Create watchlists table
    op.create_table(
        "watchlists",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("is_default", sa.Boolean, nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_watchlists_user_id", "watchlists", ["user_id"])
    op.create_unique_constraint(
        "uq_user_watchlist_name", "watchlists", ["user_id", "name"]
    )

    # Create watchlist_items table
    op.create_table(
        "watchlist_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "watchlist_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("watchlists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("symbol", sa.String(50), nullable=False),
        sa.Column(
            "item_type",
            postgresql.ENUM(
                "stock", "mutual_fund", "etf", "index",
                name="watchlistitemtype", create_type=False
            ),
            nullable=False,
            server_default="stock",
        ),
        sa.Column("scheme_code", sa.String(20), nullable=True),  # For mutual funds
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("alert_price_above", sa.Numeric(18, 4), nullable=True),
        sa.Column("alert_price_below", sa.Numeric(18, 4), nullable=True),
        sa.Column(
            "added_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_watchlist_items_watchlist_id", "watchlist_items", ["watchlist_id"])
    op.create_index("ix_watchlist_items_symbol", "watchlist_items", ["symbol"])
    op.create_unique_constraint(
        "uq_watchlist_item_symbol", "watchlist_items", ["watchlist_id", "symbol"]
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("watchlist_items")
    op.drop_table("watchlists")

    # Drop enum type
    op.execute("DROP TYPE IF EXISTS watchlistitemtype")
