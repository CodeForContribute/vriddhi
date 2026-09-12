"""Record which optimization method ran, and allow only one active run per portfolio.

The method the user picked was never stored: the API derived a label from
bond_dimension when returning results, so every run reported itself as MPS.

The partial unique index makes "one optimization at a time per portfolio" a
property of the database rather than a race between two requests. It is
declared here rather than on the model because SQLite, used to build the test
schema, has no equivalent partial index.

Revision ID: 009
Revises: 008
Create Date: 2026-09-12 01:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers
revision: str = "009"
down_revision: str | None = "008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIVE_RUN_INDEX = "uq_optimization_runs_active_per_portfolio"


def upgrade() -> None:
    op.add_column(
        "optimization_runs",
        sa.Column("method", sa.String(30), nullable=False, server_default="mean_variance"),
    )

    op.execute(
        f"""
        CREATE UNIQUE INDEX {ACTIVE_RUN_INDEX}
        ON optimization_runs (portfolio_id)
        WHERE status IN ('pending', 'running')
        """
    )


def downgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {ACTIVE_RUN_INDEX}")
    op.drop_column("optimization_runs", "method")
