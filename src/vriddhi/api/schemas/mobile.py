"""
Mobile-specific Schema Definitions.

Schemas for mobile app features including KYC verification,
device registration, trade execution, and portfolio summaries.
"""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


# Device Registration Schemas
class DeviceRegistration(BaseModel):
    """Register a device for push notifications."""

    device_token: str = Field(..., min_length=10, max_length=500)
    platform: Literal["ios", "android"]
    device_id: str = Field(
        ..., min_length=10, max_length=100, description="Unique device identifier"
    )
    app_version: str = Field(..., max_length=20, description="App version string e.g. 1.0.0")
    os_version: str | None = Field(None, max_length=20, description="OS version e.g. iOS 17.2")


class DeviceRegistrationResponse(BaseModel):
    """Response after device registration."""

    device_id: str
    registered_at: datetime
    platform: str


class DeviceInfo(BaseModel):
    """Device information for listing."""

    device_id: str
    platform: str
    app_version: str | None = None
    os_version: str | None = None
    registered_at: datetime
    last_active: datetime | None = None


class DeviceListResponse(BaseModel):
    """List of registered devices."""

    devices: list[DeviceInfo]
    total: int


# Email OTP Schemas
class EmailOTPRequest(BaseModel):
    """Request to send email OTP."""

    email: EmailStr


class EmailOTPResponse(BaseModel):
    """Response after sending email OTP."""

    message: str = "OTP sent successfully"
    expires_in: int = Field(default=300, description="OTP validity in seconds")


class EmailOTPVerify(BaseModel):
    """Verify email OTP."""

    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class EmailOTPVerifyResponse(BaseModel):
    """Response after email OTP verification."""

    verified: bool
    email: str


# Phone OTP Schemas
class PhoneOTPRequest(BaseModel):
    """Request to send phone OTP."""

    phone: str = Field(..., description="Indian mobile number with optional +91 prefix")

    @field_validator("phone")
    @classmethod
    def validate_indian_phone(cls, v: str) -> str:
        """Validate and normalize Indian phone number."""
        # Remove spaces, dashes, and dots
        cleaned = re.sub(r"[\s\-.]", "", v)
        # Validate Indian mobile number pattern
        if not re.match(r"^(\+91)?[6-9]\d{9}$", cleaned):
            raise ValueError("Invalid Indian mobile number. Must start with 6-9 and be 10 digits")
        # Normalize to +91 prefix
        if not cleaned.startswith("+91"):
            cleaned = "+91" + cleaned
        return cleaned


class PhoneOTPResponse(BaseModel):
    """Response after sending phone OTP."""

    message: str = "OTP sent successfully"
    expires_in: int = Field(default=300, description="OTP validity in seconds")
    phone_masked: str = Field(..., description="Masked phone number e.g. +91 ****1234")


class PhoneOTPVerify(BaseModel):
    """Verify phone OTP."""

    phone: str
    otp: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")

    @field_validator("phone")
    @classmethod
    def validate_indian_phone(cls, v: str) -> str:
        """Validate Indian phone number."""
        cleaned = re.sub(r"[\s\-.]", "", v)
        if not re.match(r"^(\+91)?[6-9]\d{9}$", cleaned):
            raise ValueError("Invalid Indian mobile number")
        if not cleaned.startswith("+91"):
            cleaned = "+91" + cleaned
        return cleaned


class PhoneOTPVerifyResponse(BaseModel):
    """Response after phone OTP verification."""

    verified: bool
    phone: str


# PAN Verification Schemas
class PANVerifyRequest(BaseModel):
    """Request to verify PAN."""

    pan: str = Field(..., min_length=10, max_length=10, description="10-character PAN")

    @field_validator("pan")
    @classmethod
    def validate_pan_format(cls, v: str) -> str:
        """Validate PAN format: ABCDE1234F."""
        v = v.upper().strip()
        if not re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$", v):
            raise ValueError("Invalid PAN format. Must be like ABCDE1234F")
        # Fourth character indicates holder type
        # C = Company, P = Person, H = HUF, F = Firm, A = AOP, T = Trust, etc.
        return v


class PANVerifyResponse(BaseModel):
    """Response after PAN verification."""

    is_valid: bool
    pan_masked: str = Field(..., description="Masked PAN e.g. ABCDE****F")
    holder_type: str = Field(..., description="PAN holder type: Individual, Company, HUF, etc.")
    name_on_pan: str | None = Field(
        None, description="Name from third-party verification if available"
    )


# KYC Status Schemas
class KYCStatus(BaseModel):
    """KYC completion status."""

    email_verified: bool
    phone_verified: bool
    pan_verified: bool
    kyc_level: Literal["none", "basic", "full"]
    can_trade: bool = Field(..., description="Whether user can execute trades")
    missing_steps: list[str] = Field(
        default_factory=list, description="Steps needed to complete KYC"
    )


# Portfolio Summary Schemas
class HoldingSummary(BaseModel):
    """Brief holding info for summary cards."""

    symbol: str
    name: str
    quantity: Decimal
    current_value: Decimal
    pnl: Decimal
    pnl_percent: Decimal


class SectorWeight(BaseModel):
    """Sector allocation weight."""

    sector: str
    weight: Decimal
    value: Decimal


class PortfolioSummary(BaseModel):
    """Aggregated portfolio summary for mobile dashboard."""

    portfolio_id: str
    portfolio_name: str
    total_value: Decimal = Field(..., description="Current total portfolio value")
    total_invested: Decimal = Field(..., description="Total amount invested")
    total_pnl: Decimal = Field(..., description="Total profit/loss")
    total_pnl_percent: Decimal = Field(..., description="Total P&L percentage")
    day_pnl: Decimal = Field(default=Decimal("0"), description="Today's P&L")
    day_pnl_percent: Decimal = Field(default=Decimal("0"), description="Today's P&L percentage")
    holdings_count: int
    top_gainer: HoldingSummary | None = None
    top_loser: HoldingSummary | None = None
    sector_allocation: list[SectorWeight] = Field(default_factory=list)
    last_updated: datetime


# Market Regime Schemas
class MarketRegimeResponse(BaseModel):
    """Current market regime for display."""

    regime: str = Field(
        ..., description="bull_low_vol, bull_high_vol, bear_low_vol, bear_high_vol, crisis"
    )
    regime_display: str = Field(
        ..., description="Human readable e.g. 'Bull Market - Low Volatility'"
    )
    confidence: Decimal = Field(..., description="Confidence in regime detection 0-1")
    since_date: datetime | None = Field(None, description="When this regime started")
    nifty_value: Decimal = Field(..., description="Current Nifty 50 value")
    nifty_change_percent: Decimal = Field(..., description="Nifty change today")
    india_vix: Decimal = Field(..., description="India VIX value")


# Trade Schemas
class TaxImpact(BaseModel):
    """Tax impact of a trade."""

    tax_type: Literal["stcg", "ltcg", "debt_gain"]
    tax_type_display: str = Field(..., description="Short Term or Long Term")
    gain_amount: Decimal
    estimated_tax: Decimal
    holding_period_days: int


class TradeCharges(BaseModel):
    """Breakdown of trade charges."""

    brokerage: Decimal
    stt: Decimal = Field(..., description="Securities Transaction Tax")
    exchange_charges: Decimal
    gst: Decimal
    stamp_duty: Decimal
    sebi_fees: Decimal
    total_charges: Decimal


class TradePreviewRequest(BaseModel):
    """Request to preview a trade with charges."""

    symbol: str
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE)$")
    side: Literal["buy", "sell"]
    quantity: int = Field(..., gt=0)
    order_type: Literal["market", "limit"] = "market"
    price: Decimal | None = Field(None, description="Required for limit orders")

    @field_validator("price")
    @classmethod
    def validate_price_for_limit(cls, v, info):
        """Ensure price is provided for limit orders."""
        if info.data.get("order_type") == "limit" and v is None:
            raise ValueError("Price is required for limit orders")
        return v


class TradePreviewResponse(BaseModel):
    """Trade preview with all charges calculated."""

    symbol: str
    exchange: str
    side: Literal["buy", "sell"]
    quantity: int
    price: Decimal = Field(..., description="Market price or limit price")
    trade_value: Decimal = Field(..., description="quantity * price")
    charges: TradeCharges
    total_amount: Decimal = Field(
        ..., description="For buy: trade_value + charges, for sell: trade_value - charges"
    )
    tax_impact: TaxImpact | None = Field(None, description="Tax impact for sell orders")


class OrderRequest(BaseModel):
    """Single order in a trade execution."""

    symbol: str
    exchange: str = "NSE"
    side: Literal["buy", "sell"]
    quantity: int = Field(..., gt=0)
    order_type: Literal["market", "limit"] = "market"
    price: Decimal | None = None
    product: Literal["CNC", "MIS", "NRML"] = Field(default="CNC", description="CNC for delivery")


class TradeExecuteRequest(BaseModel):
    """Execute trades through a broker."""

    portfolio_id: str
    broker: Literal["zerodha", "upstox"]
    orders: list[OrderRequest] = Field(..., min_length=1, max_length=20)
    totp_code: str = Field(
        ..., min_length=6, max_length=6, pattern=r"^\d{6}$", description="2FA TOTP code"
    )


class OrderExecutionResult(BaseModel):
    """Result of a single order execution."""

    symbol: str
    side: Literal["buy", "sell"]
    quantity: int
    requested_price: Decimal | None
    executed_price: Decimal | None
    status: Literal["placed", "filled", "partial", "rejected", "cancelled"]
    broker_order_id: str | None = None
    rejection_reason: str | None = None
    filled_quantity: int = 0


class TradeExecuteResponse(BaseModel):
    """Response after executing trades."""

    portfolio_id: str
    broker: str
    total_orders: int
    successful_orders: int
    failed_orders: int
    results: list[OrderExecutionResult]
    executed_at: datetime


# Trade History Schemas
class TradeHistoryItem(BaseModel):
    """Single trade in history."""

    id: str
    symbol: str
    security_name: str
    side: Literal["buy", "sell"]
    quantity: Decimal
    price: Decimal
    amount: Decimal
    total_charges: Decimal
    trade_date: datetime
    status: str
    broker: str | None
    realized_gain: Decimal | None = None
    tax_type: str | None = None


class TradeHistoryResponse(BaseModel):
    """Paginated trade history."""

    trades: list[TradeHistoryItem]
    total: int
    page: int
    page_size: int
    has_more: bool


# Market Quote Schemas
class QuoteResponse(BaseModel):
    """Market quote for a symbol."""

    symbol: str
    exchange: str = Field(..., description="NSE or BSE")
    last_price: Decimal
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal = Field(..., description="Previous day close")
    volume: int
    day_change: Decimal = Field(..., description="Price change from previous close")
    day_change_percent: Decimal = Field(..., description="Percentage change")
    bid_price: Decimal | None = None
    ask_price: Decimal | None = None
    bid_quantity: int | None = None
    ask_quantity: int | None = None
    last_trade_time: datetime | None = None
    is_market_open: bool = Field(default=True, description="Whether market is currently open")


# Push Notification Schemas
class PushNotificationPayload(BaseModel):
    """Payload for push notification."""

    title: str = Field(..., max_length=100)
    body: str = Field(..., max_length=500)
    notification_type: str = Field(
        default="general",
        description="Type: portfolio_rebalance, tax_loss_harvesting, market_regime, price_alert, risk_alert, system",
    )
    data: dict = Field(default_factory=dict, description="Additional data payload")
    priority: Literal["low", "normal", "high"] = "normal"


# Mobile Risk Schemas - for Android API compatibility
class MobileRiskMetricsResponse(BaseModel):
    """
    Mobile-compatible risk metrics response.

    Maps backend field names to Android expected format:
    - var_95_1d -> var_95
    - cvar_95_1d -> cvar_95
    - volatility_1y -> volatility
    - beta_nifty -> beta
    """

    portfolio_id: str
    var_95: Decimal = Field(..., description="95% 1-day Value at Risk")
    cvar_95: Decimal = Field(..., description="95% 1-day Conditional VaR")
    volatility: Decimal = Field(..., description="Annualized volatility")
    beta: Decimal = Field(..., description="Beta relative to Nifty 50")
    sharpe_ratio: Decimal = Field(..., description="Sharpe ratio")
    max_drawdown: Decimal | None = Field(None, description="Maximum drawdown over 1 year")


class MobileFactorExposuresResponse(BaseModel):
    """
    Mobile-compatible factor exposures response.

    Android expects exposures as a dict (factor_name -> beta value)
    instead of a list of FactorExposure objects.
    """

    portfolio_id: str
    exposures: dict[str, Decimal] = Field(..., description="Factor name to beta exposure mapping")
