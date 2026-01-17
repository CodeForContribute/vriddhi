"""Initial database schema with TimescaleDB hypertables.

Revision ID: 001
Revises:
Create Date: 2024-01-15 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE securitytype AS ENUM ('equity', 'mutual_fund', 'etf', 'bond', 'index')")
    op.execute("CREATE TYPE exchange AS ENUM ('nse', 'bse')")
    op.execute(
        "CREATE TYPE corporateactiontype AS ENUM "
        "('dividend', 'bonus', 'split', 'rights', 'merger', 'buyback', 'delisting')"
    )
    op.execute("CREATE TYPE orderside AS ENUM ('buy', 'sell')")
    op.execute(
        "CREATE TYPE orderstatus AS ENUM "
        "('pending', 'placed', 'partial', 'filled', 'cancelled', 'rejected')"
    )
    op.execute("CREATE TYPE taxtype AS ENUM ('stcg', 'ltcg', 'debt_gain')")
    op.execute(
        "CREATE TYPE marketregime AS ENUM "
        "('bull_low_vol', 'bull_high_vol', 'bear_low_vol', 'bear_high_vol', 'crisis')"
    )

    # Users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False, index=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("pan_encrypted", sa.Text, nullable=True),
        sa.Column("phone_encrypted", sa.Text, nullable=True),
        sa.Column("tax_slab", sa.String(20), nullable=False, server_default="30%"),
        sa.Column("financial_year_start", sa.Integer, nullable=False, server_default="4"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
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
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Broker connections table
    op.create_table(
        "broker_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("broker", sa.String(50), nullable=False),
        sa.Column("access_token_encrypted", sa.Text, nullable=False),
        sa.Column("refresh_token_encrypted", sa.Text, nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("broker_user_id", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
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
        sa.UniqueConstraint("user_id", "broker", name="uq_user_broker"),
    )

    # Securities table
    op.create_table(
        "securities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("symbol", sa.String(50), nullable=False, index=True),
        sa.Column("isin", sa.String(12), unique=True, nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "security_type",
            postgresql.ENUM("equity", "mutual_fund", "etf", "bond", "index", name="securitytype", create_type=False),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "exchange",
            postgresql.ENUM("nse", "bse", name="exchange", create_type=False),
            nullable=True,
        ),
        sa.Column("amfi_code", sa.String(20), unique=True, nullable=True),
        sa.Column("fund_house", sa.String(255), nullable=True),
        sa.Column("fund_category", sa.String(100), nullable=True),
        sa.Column("sector", sa.String(100), nullable=True, index=True),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("market_cap_category", sa.String(20), nullable=True),
        sa.Column("lot_size", sa.Integer, nullable=False, server_default="1"),
        sa.Column("tick_size", sa.Numeric(10, 4), nullable=False, server_default="0.05"),
        sa.Column("is_fo_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("listing_date", sa.Date, nullable=True),
        sa.Column("delisting_date", sa.Date, nullable=True),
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
        sa.UniqueConstraint("symbol", "exchange", name="uq_symbol_exchange"),
    )
    op.create_index("ix_securities_symbol_type", "securities", ["symbol", "security_type"])

    # Prices table (will be converted to hypertable)
    op.create_table(
        "prices",
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("date", sa.Date, primary_key=True, nullable=False),
        sa.Column("open", sa.Numeric(14, 4), nullable=False),
        sa.Column("high", sa.Numeric(14, 4), nullable=False),
        sa.Column("low", sa.Numeric(14, 4), nullable=False),
        sa.Column("close", sa.Numeric(14, 4), nullable=False),
        sa.Column("volume", sa.BigInteger, nullable=False),
        sa.Column("adj_close", sa.Numeric(14, 4), nullable=False),
        sa.Column("nav", sa.Numeric(14, 4), nullable=True),
        sa.Column("is_trading_day", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_circuit_breaker", sa.Boolean, nullable=False, server_default="false"),
        sa.CheckConstraint("high >= low", name="check_high_gte_low"),
        sa.CheckConstraint("high >= open", name="check_high_gte_open"),
        sa.CheckConstraint("high >= close", name="check_high_gte_close"),
        sa.CheckConstraint("low <= open", name="check_low_lte_open"),
        sa.CheckConstraint("low <= close", name="check_low_lte_close"),
    )
    op.create_index("ix_prices_date", "prices", ["date"])

    # Convert prices to hypertable (only if TimescaleDB is available)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
                PERFORM create_hypertable('prices', 'date',
                    chunk_time_interval => INTERVAL '1 month',
                    if_not_exists => TRUE);
            END IF;
        END $$;
    """)

    # Corporate actions table
    op.create_table(
        "corporate_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "action_type",
            postgresql.ENUM(
                "dividend", "bonus", "split", "rights", "merger", "buyback", "delisting",
                name="corporateactiontype", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("ex_date", sa.Date, nullable=False, index=True),
        sa.Column("record_date", sa.Date, nullable=True),
        sa.Column("details", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("adjustment_factor", sa.Numeric(10, 6), nullable=False, server_default="1.0"),
        sa.Column("is_processed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # Portfolios table
    op.create_table(
        "portfolios",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("risk_tolerance", sa.String(20), nullable=False, server_default="moderate"),
        sa.Column(
            "benchmark_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id"),
            nullable=True,
        ),
        sa.Column("constraints", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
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

    # Optimization runs table (create before trades for FK)
    op.create_table(
        "optimization_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("risk_aversion", sa.Numeric(6, 2), nullable=False),
        sa.Column("tax_awareness", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("constraints", postgresql.JSONB, nullable=False),
        sa.Column("bond_dimension", sa.Integer, nullable=False),
        sa.Column("num_sweeps", sa.Integer, nullable=False),
        sa.Column("convergence_achieved", sa.Boolean, nullable=False),
        sa.Column("truncation_error", sa.Numeric(12, 10), nullable=True),
        sa.Column("expected_return", sa.Numeric(10, 6), nullable=False),
        sa.Column("expected_volatility", sa.Numeric(10, 6), nullable=False),
        sa.Column("sharpe_ratio", sa.Numeric(8, 4), nullable=False),
        sa.Column("cvar_95", sa.Numeric(10, 6), nullable=True),
        sa.Column("estimated_tax_cost", sa.Numeric(18, 4), nullable=True),
        sa.Column("recommended_weights", postgresql.JSONB, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="completed"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Numeric(10, 3), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # Trades table
    op.create_table(
        "trades",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "side",
            postgresql.ENUM("buy", "sell", name="orderside", create_type=False),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("price", sa.Numeric(14, 4), nullable=False),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("brokerage", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("stt", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("stamp_duty", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("exchange_fees", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("gst", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("total_charges", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("trade_date", sa.Date, nullable=False, index=True),
        sa.Column("settlement_date", sa.Date, nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "pending", "placed", "partial", "filled", "cancelled", "rejected",
                name="orderstatus", create_type=False
            ),
            nullable=False,
            server_default="filled",
        ),
        sa.Column("broker", sa.String(50), nullable=True),
        sa.Column("broker_order_id", sa.String(100), nullable=True),
        sa.Column("realized_gain", sa.Numeric(18, 4), nullable=True),
        sa.Column(
            "tax_type",
            postgresql.ENUM("stcg", "ltcg", "debt_gain", name="taxtype", create_type=False),
            nullable=True,
        ),
        sa.Column(
            "optimization_run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("optimization_runs.id"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    # Holdings table
    op.create_table(
        "holdings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("average_cost", sa.Numeric(14, 4), nullable=False),
        sa.Column("total_cost_basis", sa.Numeric(18, 4), nullable=False),
        sa.Column("current_weight", sa.Numeric(8, 6), nullable=True),
        sa.Column("target_weight", sa.Numeric(8, 6), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("portfolio_id", "security_id", name="uq_portfolio_security"),
    )

    # Tax lots table
    op.create_table(
        "tax_lots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("purchase_date", sa.Date, nullable=False, index=True),
        sa.Column("purchase_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("remaining_quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("cost_basis", sa.Numeric(18, 4), nullable=False),
        sa.Column("cost_per_unit", sa.Numeric(14, 4), nullable=False),
        sa.Column("fmv_grandfathering", sa.Numeric(14, 4), nullable=True),
        sa.Column(
            "source_trade_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("trades.id"),
            nullable=True,
        ),
        sa.Column(
            "source_corporate_action_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("corporate_actions.id"),
            nullable=True,
        ),
        sa.Column("is_closed", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("closed_date", sa.Date, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("remaining_quantity >= 0", name="check_remaining_qty_positive"),
        sa.CheckConstraint(
            "remaining_quantity <= quantity", name="check_remaining_lte_quantity"
        ),
    )
    op.create_index(
        "ix_tax_lots_open", "tax_lots", ["portfolio_id", "security_id", "is_closed"]
    )

    # FII/DII flows table (hypertable)
    op.create_table(
        "fii_dii_flows",
        sa.Column("date", sa.Date, primary_key=True, nullable=False),
        sa.Column("fii_buy_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("fii_sell_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("fii_net_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("dii_buy_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("dii_sell_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("dii_net_value", sa.Numeric(18, 2), nullable=False),
        sa.Column("fii_cash_net", sa.Numeric(18, 2), nullable=True),
        sa.Column("fii_derivatives_net", sa.Numeric(18, 2), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
                PERFORM create_hypertable('fii_dii_flows', 'date',
                    chunk_time_interval => INTERVAL '1 month',
                    if_not_exists => TRUE);
            END IF;
        END $$;
    """)

    # Market regime states table (hypertable)
    op.create_table(
        "market_regime_states",
        sa.Column("date", sa.Date, primary_key=True, nullable=False),
        sa.Column(
            "regime",
            postgresql.ENUM(
                "bull_low_vol", "bull_high_vol", "bear_low_vol", "bear_high_vol", "crisis",
                name="marketregime", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("regime_probabilities", postgresql.JSONB, nullable=False),
        sa.Column("features", postgresql.JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
                PERFORM create_hypertable('market_regime_states', 'date',
                    chunk_time_interval => INTERVAL '1 month',
                    if_not_exists => TRUE);
            END IF;
        END $$;
    """)

    # Factor exposures table
    op.create_table(
        "factor_exposures",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("as_of_date", sa.Date, nullable=False, index=True),
        sa.Column("market_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("size_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("value_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("momentum_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("quality_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("low_vol_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("fii_ownership_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("promoter_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("psu_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("liquidity_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("export_beta", sa.Numeric(8, 4), nullable=False),
        sa.Column("specific_risk", sa.Numeric(8, 4), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("security_id", "as_of_date", name="uq_factor_security_date"),
    )

    # Factor returns table (hypertable)
    op.create_table(
        "factor_returns",
        sa.Column("date", sa.Date, primary_key=True, nullable=False),
        sa.Column("market", sa.Numeric(10, 6), nullable=False),
        sa.Column("size", sa.Numeric(10, 6), nullable=False),
        sa.Column("value", sa.Numeric(10, 6), nullable=False),
        sa.Column("momentum", sa.Numeric(10, 6), nullable=False),
        sa.Column("quality", sa.Numeric(10, 6), nullable=False),
        sa.Column("low_vol", sa.Numeric(10, 6), nullable=False),
        sa.Column("fii_ownership", sa.Numeric(10, 6), nullable=False),
        sa.Column("promoter", sa.Numeric(10, 6), nullable=False),
        sa.Column("psu", sa.Numeric(10, 6), nullable=False),
        sa.Column("liquidity", sa.Numeric(10, 6), nullable=False),
        sa.Column("export", sa.Numeric(10, 6), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
                PERFORM create_hypertable('factor_returns', 'date',
                    chunk_time_interval => INTERVAL '1 month',
                    if_not_exists => TRUE);
            END IF;
        END $$;
    """)

    # Audit logs table
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(100), nullable=False, index=True),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.String(50), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        sa.Column("correlation_id", sa.String(50), nullable=True),
        sa.Column("old_value", postgresql.JSONB, nullable=True),
        sa.Column("new_value", postgresql.JSONB, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="success"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_audit_logs_user_action", "audit_logs", ["user_id", "action"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("audit_logs")
    op.drop_table("factor_returns")
    op.drop_table("factor_exposures")
    op.drop_table("market_regime_states")
    op.drop_table("fii_dii_flows")
    op.drop_table("tax_lots")
    op.drop_table("holdings")
    op.drop_table("trades")
    op.drop_table("optimization_runs")
    op.drop_table("portfolios")
    op.drop_table("corporate_actions")
    op.drop_table("prices")
    op.drop_table("securities")
    op.drop_table("broker_connections")
    op.drop_table("users")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS marketregime")
    op.execute("DROP TYPE IF EXISTS taxtype")
    op.execute("DROP TYPE IF EXISTS orderstatus")
    op.execute("DROP TYPE IF EXISTS orderside")
    op.execute("DROP TYPE IF EXISTS corporateactiontype")
    op.execute("DROP TYPE IF EXISTS exchange")
    op.execute("DROP TYPE IF EXISTS securitytype")
