"""Reconcile schema with the ORM models.

Adds the optimization_runs columns the API and worker already write (without
them every optimization submit fails with a 500 before reaching Celery),
creates the mutual_fund_navs table that the AMFI ingestion needs, and adds the
'demerger' corporate action label that the parser already produces.

The opposite direction - models that invented columns the database never had
(trades, corporate_actions, factor_exposures) - is fixed in models.py, not
here: the migrated schema is the source of truth.

Revision ID: 008
Revises: 007
Create Date: 2026-09-12 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "008"
down_revision: str | None = "007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- optimization_runs: columns the code already depends on -------------
    op.add_column("optimization_runs", sa.Column("result", sa.Text(), nullable=True))
    op.add_column(
        "optimization_runs",
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("optimization_runs", sa.Column("error", sa.Text(), nullable=True))

    # --- corporate action label the ingestion parser already emits ----------
    # Safe inside a transaction on PostgreSQL 12+ as long as the new label is
    # not used in this same transaction.
    op.execute("ALTER TYPE corporateactiontype ADD VALUE IF NOT EXISTS 'demerger'")

    # --- mutual fund NAVs, required for mutual fund holdings ---------------
    op.create_table(
        "mutual_fund_navs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("nav", sa.Numeric(18, 4), nullable=False),
        sa.Column("repurchase_price", sa.Numeric(18, 4), nullable=True),
        sa.Column("sale_price", sa.Numeric(18, 4), nullable=True),
        sa.Column("source", sa.String(50), nullable=False, server_default="amfi"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("security_id", "date", name="uq_mf_nav_security_date"),
    )
    op.create_index("ix_mf_navs_security_date", "mutual_fund_navs", ["security_id", "date"])

    # --- device_tokens ------------------------------------------------------
    # Created now so the schema matches the models exactly (the guard test
    # allows no exceptions). Mobile push itself is a later phase.
    op.create_table(
        "device_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token", sa.String(512), nullable=False),
        sa.Column("platform", sa.Enum("ios", "android", "web", name="deviceplatform"), nullable=False),
        sa.Column("device_id", sa.String(255), nullable=True),
        sa.Column("device_name", sa.String(255), nullable=True),
        sa.Column("app_version", sa.String(50), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column(
            "last_used_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("user_id", "token", name="uq_user_token"),
    )
    op.create_index("ix_device_tokens_user", "device_tokens", ["user_id"])
    op.create_index("ix_device_tokens_token", "device_tokens", ["token"])


def downgrade() -> None:
    op.drop_index("ix_device_tokens_token", table_name="device_tokens")
    op.drop_index("ix_device_tokens_user", table_name="device_tokens")
    op.drop_table("device_tokens")
    op.execute("DROP TYPE IF EXISTS deviceplatform")
    op.drop_index("ix_mf_navs_security_date", table_name="mutual_fund_navs")
    op.drop_table("mutual_fund_navs")
    op.drop_column("optimization_runs", "error")
    op.drop_column("optimization_runs", "progress")
    op.drop_column("optimization_runs", "result")
    # PostgreSQL cannot drop a single enum label; 'demerger' is left in place.
