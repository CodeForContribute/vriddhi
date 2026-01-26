"""Add performance indexes and database optimizations.

Revision ID: 002
Revises: 001
Create Date: 2024-01-20 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ==========================================================================
    # Performance Indexes for Common Queries
    # ==========================================================================

    # Users - frequently queried by email and activity status
    op.create_index(
        "ix_users_email_active",
        "users",
        ["email", "is_active"],
        postgresql_where="is_active = true"
    )
    op.create_index(
        "ix_users_last_login",
        "users",
        ["last_login_at"],
        postgresql_where="last_login_at IS NOT NULL"
    )

    # Broker connections - lookup by user and broker status
    op.create_index(
        "ix_broker_connections_user_active",
        "broker_connections",
        ["user_id", "is_active"],
        postgresql_where="is_active = true"
    )
    op.create_index(
        "ix_broker_connections_token_expiry",
        "broker_connections",
        ["token_expires_at"],
        postgresql_where="token_expires_at IS NOT NULL"
    )

    # Securities - common lookups by type, sector, and status
    op.create_index(
        "ix_securities_type_active",
        "securities",
        ["security_type", "is_active"],
        postgresql_where="is_active = true"
    )
    op.create_index(
        "ix_securities_sector_marketcap",
        "securities",
        ["sector", "market_cap_category"],
        postgresql_where="sector IS NOT NULL"
    )
    op.create_index(
        "ix_securities_isin",
        "securities",
        ["isin"],
        postgresql_where="isin IS NOT NULL"
    )
    op.create_index(
        "ix_securities_amfi_code",
        "securities",
        ["amfi_code"],
        postgresql_where="amfi_code IS NOT NULL"
    )

    # Prices - time-series queries (hypertable already has time index)
    op.execute("""
        CREATE INDEX ix_prices_security_date ON prices (security_id, date DESC)
    """)

    # Corporate actions - upcoming and unprocessed actions
    op.create_index(
        "ix_corporate_actions_upcoming",
        "corporate_actions",
        ["ex_date", "is_processed"],
        postgresql_where="is_processed = false"
    )
    op.create_index(
        "ix_corporate_actions_security_type",
        "corporate_actions",
        ["security_id", "action_type"]
    )

    # Portfolios - active portfolios per user
    op.create_index(
        "ix_portfolios_user_active",
        "portfolios",
        ["user_id", "is_active"],
        postgresql_where="is_active = true"
    )

    # Trades - common query patterns
    op.execute("""
        CREATE INDEX ix_trades_portfolio_date ON trades (portfolio_id, trade_date DESC)
    """)
    op.execute("""
        CREATE INDEX ix_trades_security_date ON trades (security_id, trade_date DESC)
    """)
    op.create_index(
        "ix_trades_status",
        "trades",
        ["status"],
        postgresql_where="status NOT IN ('filled', 'cancelled', 'rejected')"
    )
    op.create_index(
        "ix_trades_broker_order",
        "trades",
        ["broker", "broker_order_id"],
        postgresql_where="broker_order_id IS NOT NULL"
    )
    op.create_index(
        "ix_trades_tax_type",
        "trades",
        ["portfolio_id", "tax_type", "trade_date"],
        postgresql_where="tax_type IS NOT NULL"
    )

    # Holdings - portfolio composition queries
    op.execute("""
        CREATE INDEX ix_holdings_portfolio_weight ON holdings (portfolio_id, current_weight DESC NULLS LAST)
    """)

    # Tax lots - open lots for FIFO and tax-loss harvesting
    op.create_index(
        "ix_tax_lots_open_fifo",
        "tax_lots",
        ["portfolio_id", "security_id", "purchase_date"],
        postgresql_where="is_closed = false"
    )
    op.create_index(
        "ix_tax_lots_holding_period",
        "tax_lots",
        ["portfolio_id", "purchase_date"],
        postgresql_where="is_closed = false"
    )

    # Optimization runs - recent runs and status
    op.execute("""
        CREATE INDEX ix_optimization_runs_portfolio_recent ON optimization_runs (portfolio_id, created_at DESC)
    """)
    op.create_index(
        "ix_optimization_runs_status",
        "optimization_runs",
        ["status", "created_at"],
        postgresql_where="status != 'completed'"
    )

    # Factor exposures - lookup by date
    op.execute("""
        CREATE INDEX ix_factor_exposures_date ON factor_exposures (as_of_date DESC)
    """)

    # Audit logs - compliance queries
    op.execute("""
        CREATE INDEX ix_audit_logs_date_range ON audit_logs (created_at DESC, action)
    """)

    # ==========================================================================
    # Full-Text Search Indexes
    # ==========================================================================

    # Securities - search by name and symbol
    op.execute("""
        CREATE INDEX ix_securities_search ON securities
        USING gin (to_tsvector('english', name || ' ' || symbol))
    """)

    # ==========================================================================
    # Partial Indexes for Soft Deletes
    # ==========================================================================

    # Active records only - reduces index size
    op.execute("""
        CREATE INDEX ix_securities_active_only ON securities (symbol, exchange)
        WHERE is_active = true
    """)

    op.execute("""
        CREATE INDEX ix_portfolios_active_only ON portfolios (user_id, name)
        WHERE is_active = true
    """)

    # ==========================================================================
    # Expression Indexes for Computed Values
    # ==========================================================================

    # Holdings with significant positions
    op.execute("""
        CREATE INDEX ix_holdings_significant ON holdings (portfolio_id)
        WHERE current_weight > 0.01
    """)

    # Tax lots eligible for long-term capital gains analysis
    # Note: Cannot use CURRENT_DATE in partial index (not immutable)
    # Using a regular index on purchase_date for LTCG queries instead
    op.execute("""
        CREATE INDEX ix_tax_lots_ltcg_analysis ON tax_lots (portfolio_id, security_id, purchase_date)
        WHERE is_closed = false
    """)

    # ==========================================================================
    # Database Configuration for Performance
    # ==========================================================================

    # Update statistics more frequently for critical tables
    op.execute("ALTER TABLE trades SET (autovacuum_analyze_scale_factor = 0.02)")
    op.execute("ALTER TABLE holdings SET (autovacuum_analyze_scale_factor = 0.02)")
    op.execute("ALTER TABLE tax_lots SET (autovacuum_analyze_scale_factor = 0.02)")
    op.execute("ALTER TABLE prices SET (autovacuum_analyze_scale_factor = 0.01)")

    # Enable parallel query on large tables
    op.execute("ALTER TABLE prices SET (parallel_workers = 4)")
    op.execute("ALTER TABLE audit_logs SET (parallel_workers = 2)")


def downgrade() -> None:
    # Remove database configuration
    op.execute("ALTER TABLE prices RESET (parallel_workers)")
    op.execute("ALTER TABLE audit_logs RESET (parallel_workers)")
    op.execute("ALTER TABLE trades RESET (autovacuum_analyze_scale_factor)")
    op.execute("ALTER TABLE holdings RESET (autovacuum_analyze_scale_factor)")
    op.execute("ALTER TABLE tax_lots RESET (autovacuum_analyze_scale_factor)")
    op.execute("ALTER TABLE prices RESET (autovacuum_analyze_scale_factor)")

    # Drop expression indexes
    op.execute("DROP INDEX IF EXISTS ix_tax_lots_ltcg_analysis")
    op.execute("DROP INDEX IF EXISTS ix_holdings_significant")

    # Drop partial indexes
    op.execute("DROP INDEX IF EXISTS ix_portfolios_active_only")
    op.execute("DROP INDEX IF EXISTS ix_securities_active_only")

    # Drop full-text search index
    op.execute("DROP INDEX IF EXISTS ix_securities_search")

    # Drop performance indexes
    op.drop_index("ix_audit_logs_date_range")
    op.drop_index("ix_factor_exposures_date")
    op.drop_index("ix_optimization_runs_status")
    op.drop_index("ix_optimization_runs_portfolio_recent")
    op.drop_index("ix_tax_lots_holding_period")
    op.drop_index("ix_tax_lots_open_fifo")
    op.drop_index("ix_holdings_portfolio_weight")
    op.drop_index("ix_trades_tax_type")
    op.drop_index("ix_trades_broker_order")
    op.drop_index("ix_trades_status")
    op.drop_index("ix_trades_security_date")
    op.drop_index("ix_trades_portfolio_date")
    op.drop_index("ix_portfolios_user_active")
    op.drop_index("ix_corporate_actions_security_type")
    op.drop_index("ix_corporate_actions_upcoming")
    op.drop_index("ix_prices_security_date")
    op.drop_index("ix_securities_amfi_code")
    op.drop_index("ix_securities_isin")
    op.drop_index("ix_securities_sector_marketcap")
    op.drop_index("ix_securities_type_active")
    op.drop_index("ix_broker_connections_token_expiry")
    op.drop_index("ix_broker_connections_user_active")
    op.drop_index("ix_users_last_login")
    op.drop_index("ix_users_email_active")
