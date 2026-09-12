"""
SQLAlchemy database models for Vriddhi.

Defines all database tables and relationships for:
- Users and authentication
- Portfolios and holdings
- Securities and prices
- Tax lots and trades
- Market data (MF NAV, FII/DII flows)
- Mobile device tokens
"""

import enum
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


# Enums
class SecurityType(str, enum.Enum):
    """Types of securities."""

    EQUITY = "equity"
    MUTUAL_FUND = "mutual_fund"
    ETF = "etf"
    BOND = "bond"
    DERIVATIVE = "derivative"
    INDEX = "index"


class Exchange(str, enum.Enum):
    """Stock exchanges."""

    NSE = "nse"
    BSE = "bse"
    MCX = "mcx"
    NCDEX = "ncdex"


class CorporateActionType(str, enum.Enum):
    """Types of corporate actions."""

    DIVIDEND = "dividend"
    SPLIT = "split"
    BONUS = "bonus"
    RIGHTS = "rights"
    BUYBACK = "buyback"
    MERGER = "merger"
    DEMERGER = "demerger"
    DELISTING = "delisting"


class TradeType(str, enum.Enum):
    """Types of trades."""

    BUY = "buy"
    SELL = "sell"


class OrderType(str, enum.Enum):
    """Types of orders."""

    MARKET = "market"
    LIMIT = "limit"
    SL = "sl"
    SL_M = "sl_m"


class OrderStatus(str, enum.Enum):
    """Execution status of a trade, matching the `orderstatus` database enum."""

    PENDING = "pending"
    PLACED = "placed"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class TaxType(str, enum.Enum):
    """Capital gains classification, matching the `taxtype` database enum."""

    STCG = "stcg"
    LTCG = "ltcg"
    DEBT_GAIN = "debt_gain"


class OptimizationStatus(str, enum.Enum):
    """Status of optimization jobs."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DevicePlatform(str, enum.Enum):
    """Mobile device platforms."""

    IOS = "ios"
    ANDROID = "android"
    WEB = "web"


class MarketRegime(str, enum.Enum):
    """Market regime states."""

    BULL = "bull"
    BEAR = "bear"
    SIDEWAYS = "sideways"
    HIGH_VOLATILITY = "high_volatility"
    LOW_VOLATILITY = "low_volatility"


class NotificationCategory(str, enum.Enum):
    """Notification category types (matches migration enum)."""

    PORTFOLIO_ALERTS = "portfolio_alerts"
    TAX_NOTIFICATIONS = "tax_notifications"
    MARKET_UPDATES = "market_updates"
    PRICE_ALERTS = "price_alerts"
    RISK_ALERTS = "risk_alerts"
    SECURITY = "security"
    SYSTEM = "system"


class NotificationPriority(str, enum.Enum):
    """Notification priority levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


# Alias for backwards compatibility with routes
NotificationType = NotificationCategory


# User and Authentication Models
class User(Base):
    """User account model."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # OAuth fields
    google_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Profile fields
    pan_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    tax_slab: Mapped[str] = mapped_column(String(20), default="30%")
    financial_year_start: Mapped[int] = mapped_column(Integer, default=4)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Email verification tokens
    email_verification_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email_verification_expires: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Password reset tokens
    password_reset_token: Mapped[str | None] = mapped_column(String(64), nullable=True)
    password_reset_expires: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Two-factor authentication (TOTP). The secret is written, encrypted, at
    # setup and only takes effect once a code verifies and the flag is set.
    two_factor_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    two_factor_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    two_factor_backup_codes: Mapped[list[str] | None] = mapped_column(
        JSONB(none_as_null=True), nullable=True, comment="bcrypt hashes of unused backup codes"
    )

    # Relationships
    portfolios: Mapped[list["Portfolio"]] = relationship(
        "Portfolio", back_populates="user", cascade="all, delete-orphan"
    )
    broker_connections: Mapped[list["BrokerConnection"]] = relationship(
        "BrokerConnection", back_populates="user", cascade="all, delete-orphan"
    )
    device_tokens: Mapped[list["DeviceToken"]] = relationship(
        "DeviceToken", back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    watchlists: Mapped[list["Watchlist"]] = relationship(
        "Watchlist", back_populates="user", cascade="all, delete-orphan"
    )


class BrokerConnection(Base):
    """User's broker connection for OAuth or API-based auth."""

    __tablename__ = "broker_connections"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    broker: Mapped[str] = mapped_column(String(50), nullable=False)  # zerodha, upstox, groww
    broker_user_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    access_token_encrypted: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )  # Empty string for API-based auth
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="broker_connections")

    __table_args__ = (
        UniqueConstraint("user_id", "broker", name="uq_user_broker"),
        Index("ix_broker_connections_user_broker", "user_id", "broker"),
    )


# Portfolio Models
class Portfolio(Base):
    """Investment portfolio model."""

    __tablename__ = "portfolios"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    risk_tolerance: Mapped[str] = mapped_column(
        String(20), default="moderate"
    )  # conservative, moderate, aggressive
    benchmark_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id"), nullable=True
    )
    constraints: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="portfolios")
    holdings: Mapped[list["Holding"]] = relationship(
        "Holding", back_populates="portfolio", cascade="all, delete-orphan"
    )
    tax_lots: Mapped[list["TaxLot"]] = relationship(
        "TaxLot", back_populates="portfolio", cascade="all, delete-orphan"
    )
    trades: Mapped[list["Trade"]] = relationship(
        "Trade", back_populates="portfolio", cascade="all, delete-orphan"
    )
    optimization_runs: Mapped[list["OptimizationRun"]] = relationship(
        "OptimizationRun", back_populates="portfolio", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_portfolios_user_id", "user_id"),)


class Holding(Base):
    """Portfolio holding model."""

    __tablename__ = "holdings"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    portfolio_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    average_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost_basis: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    current_weight: Mapped[Decimal | None] = mapped_column(Numeric(8, 6), nullable=True)
    target_weight: Mapped[Decimal | None] = mapped_column(Numeric(8, 6), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="holdings")
    security: Mapped["Security"] = relationship("Security", back_populates="holdings")

    __table_args__ = (
        UniqueConstraint("portfolio_id", "security_id", name="uq_portfolio_security"),
        Index("ix_holdings_portfolio_id", "portfolio_id"),
        Index("ix_holdings_security_id", "security_id"),
    )


# Security and Price Models
class Security(Base):
    """Security (stock, MF, ETF) model."""

    __tablename__ = "securities"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    isin: Mapped[str | None] = mapped_column(String(12), nullable=True, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    security_type: Mapped[SecurityType] = mapped_column(
        Enum(SecurityType, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=SecurityType.EQUITY,
    )
    exchange: Mapped[Exchange | None] = mapped_column(
        Enum(Exchange, values_callable=lambda x: [e.value for e in x]), nullable=True
    )
    amfi_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    fund_house: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fund_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    market_cap_category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    lot_size: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    tick_size: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), nullable=False, default=Decimal("0.05")
    )
    is_fo_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    listing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    delisting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    holdings: Mapped[list["Holding"]] = relationship("Holding", back_populates="security")
    prices: Mapped[list["Price"]] = relationship(
        "Price", back_populates="security", cascade="all, delete-orphan"
    )
    tax_lots: Mapped[list["TaxLot"]] = relationship("TaxLot", back_populates="security")
    trades: Mapped[list["Trade"]] = relationship("Trade", back_populates="security")
    corporate_actions: Mapped[list["CorporateAction"]] = relationship(
        "CorporateAction", back_populates="security"
    )
    mf_navs: Mapped[list["MutualFundNAV"]] = relationship(
        "MutualFundNAV", back_populates="security"
    )

    __table_args__ = (
        Index("ix_securities_symbol_exchange", "symbol", "exchange"),
        Index("ix_securities_isin", "isin"),
    )


class Price(Base):
    """Historical price data model."""

    __tablename__ = "prices"

    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    adj_close: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    nav: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    is_trading_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_circuit_breaker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    security: Mapped["Security"] = relationship("Security", back_populates="prices")

    __table_args__ = (
        Index("ix_prices_security_date", "security_id", "date"),
        Index("ix_prices_date", "date"),
    )


# Tax and Trade Models
class TaxLot(Base):
    """Tax lot for tracking cost basis."""

    __tablename__ = "tax_lots"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    portfolio_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id"), nullable=False
    )
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    cost_basis: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    cost_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    fmv_grandfathering: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    source_trade_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("trades.id"), nullable=True
    )
    source_corporate_action_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("corporate_actions.id"), nullable=True
    )
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    closed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="tax_lots")
    security: Mapped["Security"] = relationship("Security", back_populates="tax_lots")

    __table_args__ = (Index("ix_tax_lots_open", "portfolio_id", "security_id", "is_closed"),)


class Trade(Base):
    """Trade execution record."""

    __tablename__ = "trades"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    portfolio_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id"), nullable=False
    )
    side: Mapped[TradeType] = mapped_column(
        Enum(TradeType, name="orderside", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    brokerage: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("0"))
    stt: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("0"))
    stamp_duty: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("0")
    )
    exchange_fees: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("0")
    )
    gst: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=Decimal("0"))
    total_charges: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), nullable=False, default=Decimal("0")
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    settlement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="orderstatus", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=OrderStatus.FILLED,
    )
    broker: Mapped[str | None] = mapped_column(String(50), nullable=True)
    broker_order_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    realized_gain: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    tax_type: Mapped[TaxType | None] = mapped_column(
        Enum(TaxType, name="taxtype", values_callable=lambda x: [e.value for e in x]),
        nullable=True,
    )
    optimization_run_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("optimization_runs.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="trades")
    security: Mapped["Security"] = relationship("Security", back_populates="trades")

    __table_args__ = (
        Index("ix_trades_portfolio_date", "portfolio_id", "trade_date"),
        Index("ix_trades_security_date", "security_id", "trade_date"),
    )


# Optimization Models
class OptimizationRun(Base):
    """Portfolio optimization run."""

    __tablename__ = "optimization_runs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    portfolio_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    # Which technique the user asked for. Results used to derive this label
    # from bond_dimension, so every run reported itself as MPS.
    method: Mapped[str] = mapped_column(String(30), nullable=False, default="mean_variance")
    risk_aversion: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    tax_awareness: Mapped[bool] = mapped_column(Boolean, default=True)
    constraints: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    bond_dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=32)
    num_sweeps: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    convergence_achieved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    truncation_error: Mapped[Decimal | None] = mapped_column(Numeric(12, 10), nullable=True)
    expected_return: Mapped[Decimal] = mapped_column(
        Numeric(10, 6), nullable=False, default=Decimal("0")
    )
    expected_volatility: Mapped[Decimal] = mapped_column(
        Numeric(10, 6), nullable=False, default=Decimal("0")
    )
    sharpe_ratio: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    cvar_95: Mapped[Decimal | None] = mapped_column(Numeric(10, 6), nullable=True)
    estimated_tax_cost: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    recommended_weights: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON string with full result
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="optimization_runs")


# Backwards compatibility alias
OptimizationJob = OptimizationRun


# Market Data Models
class MutualFundNAV(Base):
    """Mutual fund NAV data."""

    __tablename__ = "mutual_fund_navs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id", ondelete="CASCADE"), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    nav: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    repurchase_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    sale_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="amfi")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    security: Mapped["Security"] = relationship("Security", back_populates="mf_navs")

    __table_args__ = (
        UniqueConstraint("security_id", "date", name="uq_mf_nav_security_date"),
        Index("ix_mf_navs_security_date", "security_id", "date"),
    )


class FIIDIIFlow(Base):
    """FII/DII market flow data."""

    __tablename__ = "fii_dii_flows"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    fii_buy_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    fii_sell_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    fii_net_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    dii_buy_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    dii_sell_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    dii_net_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    fii_cash_net: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    fii_derivatives_net: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CorporateAction(Base):
    """Corporate action events."""

    __tablename__ = "corporate_actions"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id", ondelete="CASCADE"), nullable=False
    )
    action_type: Mapped[CorporateActionType] = mapped_column(
        Enum(
            CorporateActionType,
            name="corporateactiontype",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    record_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Event-specific payload: ratio_numerator/ratio_denominator for splits and
    # bonuses, amount for dividends, description for anything else.
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    # Multiplier applied to historical prices/quantities, e.g. 0.5 for a 1:2 split.
    adjustment_factor: Mapped[Decimal] = mapped_column(
        Numeric(10, 6), nullable=False, default=Decimal("1.0")
    )
    is_processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    security: Mapped["Security"] = relationship("Security", back_populates="corporate_actions")

    __table_args__ = (
        Index("ix_corporate_actions_security_type", "security_id", "action_type"),
        Index("ix_corporate_actions_ex_date", "ex_date"),
    )


# Mobile and Notification Models
class DeviceToken(Base):
    """Mobile device push notification tokens."""

    __tablename__ = "device_tokens"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token: Mapped[str] = mapped_column(String(512), nullable=False)
    platform: Mapped[DevicePlatform] = mapped_column(
        Enum(
            DevicePlatform,
            name="deviceplatform",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    device_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    device_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="device_tokens")

    __table_args__ = (
        UniqueConstraint("user_id", "token", name="uq_user_token"),
        Index("ix_device_tokens_user", "user_id"),
        Index("ix_device_tokens_token", "token"),
    )


class Notification(Base):
    """User notification model (matches migration schema)."""

    __tablename__ = "notifications"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[NotificationCategory] = mapped_column(
        # values_callable is required: without it SQLAlchemy sends the member
        # NAME ("SYSTEM") while the database enum stores lowercase labels.
        Enum(
            NotificationCategory,
            name="notificationcategory",
            create_constraint=False,
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    action_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="notifications")

    # Compatibility property for routes using notification_type
    @property
    def notification_type(self) -> NotificationCategory:
        return self.category

    __table_args__ = (
        Index("ix_notifications_user_id", "user_id"),
        Index("ix_notifications_created_at", "created_at"),
        Index("ix_notifications_user_unread", "user_id", "is_read"),
    )


class NotificationPreference(Base):
    """
    Per-user notification settings.

    The table has existed since migration 003 but had no model, so the
    endpoints that read and wrote it did neither: they returned 200 while
    mutating an in-memory singleton, and the table stayed empty.
    """

    __tablename__ = "notification_preferences"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sms_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    push_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    # Per-category channel settings, keyed by category name.
    category_preferences: Mapped[dict] = mapped_column(
        JSONB(none_as_null=True), nullable=False, server_default="{}"
    )

    quiet_hours_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    quiet_hours_start: Mapped[str] = mapped_column(String(5), nullable=False, server_default="22:00")
    quiet_hours_end: Mapped[str] = mapped_column(String(5), nullable=False, server_default="07:00")
    timezone: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="Asia/Kolkata"
    )

    email_digest: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    digest_frequency: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="daily"
    )
    phone_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (Index("ix_notification_preferences_user_id", "user_id"),)


class MarketRegimeState(Base):
    """Market regime detection state."""

    __tablename__ = "market_regime_states"

    date: Mapped[date] = mapped_column(Date, primary_key=True, nullable=False)
    regime: Mapped[MarketRegime] = mapped_column(Enum(MarketRegime), nullable=False)
    regime_probabilities: Mapped[dict] = mapped_column(JSONB, nullable=False)
    features: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Computed properties for backward compatibility
    @property
    def confidence(self) -> float:
        """Get confidence from regime_probabilities."""
        probs = self.regime_probabilities or {}
        return probs.get(self.regime.value, 0.5) if self.regime else 0.5

    @property
    def volatility(self) -> float | None:
        """Get volatility from features."""
        features = self.features or {}
        return features.get('vix')

    @property
    def trend_strength(self) -> float | None:
        """Get trend strength from features."""
        features = self.features or {}
        return features.get('nifty_return_30d')


class FactorExposure(Base):
    """Factor exposure data for securities."""

    __tablename__ = "factor_exposures"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    security_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("securities.id", ondelete="CASCADE"), nullable=False
    )
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    # India-specific factor set: the usual style factors plus the ones that
    # actually explain Indian single-stock returns (FII ownership, promoter
    # holding, PSU status, export exposure).
    market_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    size_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    value_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    momentum_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    quality_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    low_vol_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    fii_ownership_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    promoter_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    psu_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    liquidity_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    export_beta: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    specific_risk: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    __table_args__ = (
        UniqueConstraint("security_id", "as_of_date", name="uq_factor_security_date"),
        Index("ix_factor_exposures_as_of_date", "as_of_date"),
    )


# Watchlist Enums and Models
class WatchlistItemType(str, enum.Enum):
    """Types of watchlist items."""

    STOCK = "stock"
    MUTUAL_FUND = "mutual_fund"
    ETF = "etf"
    INDEX = "index"


class Watchlist(Base):
    """User watchlist for tracking securities."""

    __tablename__ = "watchlists"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="watchlists")
    items: Mapped[list["WatchlistItem"]] = relationship(
        "WatchlistItem", back_populates="watchlist", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_watchlists_user_id", "user_id"),
        UniqueConstraint("user_id", "name", name="uq_user_watchlist_name"),
    )


class WatchlistItem(Base):
    """Individual item in a watchlist."""

    __tablename__ = "watchlist_items"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    watchlist_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False
    )
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    item_type: Mapped[WatchlistItemType] = mapped_column(
        # values_callable is required: without it SQLAlchemy sends the member
        # NAME ("STOCK") while the database enum stores lowercase labels.
        Enum(
            WatchlistItemType,
            name="watchlistitemtype",
            create_constraint=False,
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=WatchlistItemType.STOCK,
    )
    scheme_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    alert_price_above: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    alert_price_below: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    watchlist: Mapped["Watchlist"] = relationship("Watchlist", back_populates="items")

    __table_args__ = (
        Index("ix_watchlist_items_watchlist_id", "watchlist_id"),
        Index("ix_watchlist_items_symbol", "symbol"),
        UniqueConstraint("watchlist_id", "symbol", name="uq_watchlist_item_symbol"),
    )
