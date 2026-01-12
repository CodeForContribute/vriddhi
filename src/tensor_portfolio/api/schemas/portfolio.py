"""
Portfolio Schema Definitions.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Literal
from enum import Enum

from pydantic import BaseModel, Field


class AssetClass(str, Enum):
    """Asset class types."""

    EQUITY = "equity"
    MUTUAL_FUND = "mutual_fund"
    ETF = "etf"
    BOND = "bond"
    GOLD = "gold"
    CASH = "cash"


class PortfolioCreate(BaseModel):
    """Create portfolio request."""

    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    target_value: Optional[Decimal] = Field(None, gt=0)
    risk_tolerance: Optional[str] = Field(
        "moderate",
        pattern="^(conservative|moderate|aggressive)$",
    )
    investment_horizon_years: Optional[int] = Field(None, ge=1, le=50)
    is_tax_aware: bool = True


class PortfolioUpdate(BaseModel):
    """Update portfolio request."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    target_value: Optional[Decimal] = Field(None, gt=0)
    risk_tolerance: Optional[str] = Field(
        None,
        pattern="^(conservative|moderate|aggressive)$",
    )
    investment_horizon_years: Optional[int] = Field(None, ge=1, le=50)
    is_tax_aware: Optional[bool] = None


class HoldingResponse(BaseModel):
    """Portfolio holding response."""

    id: str
    symbol: str
    isin: Optional[str] = None
    name: Optional[str] = None
    exchange: str
    asset_class: AssetClass
    quantity: Decimal
    average_price: Decimal
    current_price: Decimal
    invested_value: Decimal
    current_value: Decimal
    unrealized_pnl: Decimal
    unrealized_pnl_percent: Decimal
    day_change: Decimal
    day_change_percent: Decimal
    weight: Decimal = Field(..., description="Weight in portfolio (0-1)")
    sector: Optional[str] = None
    is_ltcg_eligible: bool = False
    holding_days: int

    class Config:
        from_attributes = True


class PortfolioSummary(BaseModel):
    """Portfolio summary statistics."""

    total_invested: Decimal
    current_value: Decimal
    total_pnl: Decimal
    total_pnl_percent: Decimal
    day_change: Decimal
    day_change_percent: Decimal
    realized_pnl_ytd: Decimal
    unrealized_stcg: Decimal
    unrealized_ltcg: Decimal
    cash_balance: Decimal


class PortfolioResponse(BaseModel):
    """Portfolio response with holdings."""

    id: str
    name: str
    description: Optional[str] = None
    user_id: str
    target_value: Optional[Decimal] = None
    risk_tolerance: str
    investment_horizon_years: Optional[int] = None
    is_tax_aware: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    summary: PortfolioSummary
    holdings: list[HoldingResponse]
    holdings_count: int
    asset_allocation: dict[str, Decimal]
    sector_allocation: dict[str, Decimal]

    class Config:
        from_attributes = True


class PortfolioListItem(BaseModel):
    """Portfolio list item (without full holdings)."""

    id: str
    name: str
    description: Optional[str] = None
    current_value: Decimal
    total_pnl: Decimal
    total_pnl_percent: Decimal
    holdings_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None


class PortfolioListResponse(BaseModel):
    """Paginated portfolio list response."""

    items: list[PortfolioListItem]
    total: int
    page: int
    page_size: int
    pages: int


class HoldingImportItem(BaseModel):
    """Single holding for import."""

    symbol: str
    isin: Optional[str] = None
    exchange: str = "NSE"
    quantity: Decimal = Field(..., gt=0)
    average_price: Decimal = Field(..., gt=0)
    purchase_date: Optional[date] = None


class HoldingsImport(BaseModel):
    """Holdings import request."""

    holdings: list[HoldingImportItem]
    replace_existing: bool = False


class HoldingsImportCSV(BaseModel):
    """Holdings import from CSV."""

    csv_content: str
    broker_format: Optional[str] = Field(
        None,
        pattern="^(zerodha|upstox|groww|generic)$",
    )
    replace_existing: bool = False


class PerformanceDataPoint(BaseModel):
    """Single performance data point."""

    date: date
    portfolio_value: Decimal
    invested_value: Decimal
    pnl: Decimal
    pnl_percent: Decimal
    benchmark_value: Optional[Decimal] = None
    benchmark_pnl_percent: Optional[Decimal] = None


class PerformanceMetrics(BaseModel):
    """Portfolio performance metrics."""

    total_return: Decimal
    annualized_return: Decimal
    volatility: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    max_drawdown: Decimal
    max_drawdown_duration_days: int
    calmar_ratio: Decimal
    win_rate: Decimal
    best_month: Decimal
    worst_month: Decimal
    positive_months: int
    negative_months: int
    alpha: Optional[Decimal] = None
    beta: Optional[Decimal] = None
    tracking_error: Optional[Decimal] = None
    information_ratio: Optional[Decimal] = None


class PerformanceResponse(BaseModel):
    """Portfolio performance response."""

    portfolio_id: str
    start_date: date
    end_date: date
    benchmark: Optional[str] = None
    data: list[PerformanceDataPoint]
    metrics: PerformanceMetrics
    period_returns: dict[str, Decimal]  # 1M, 3M, 6M, 1Y, 3Y, 5Y, YTD


class TradeResponse(BaseModel):
    """Trade history response."""

    id: str
    symbol: str
    exchange: str
    side: Literal["buy", "sell"]
    quantity: Decimal
    price: Decimal
    value: Decimal
    fees: Decimal
    executed_at: datetime
    order_id: Optional[str] = None
    tax_type: Optional[str] = None  # STCG/LTCG
    realized_pnl: Optional[Decimal] = None


class TradeHistoryResponse(BaseModel):
    """Trade history list response."""

    items: list[TradeResponse]
    total: int
    page: int
    page_size: int
    pages: int
    total_buy_value: Decimal
    total_sell_value: Decimal
    total_fees: Decimal
    net_realized_pnl: Decimal


# =============================================================================
# Add Holding Schemas
# =============================================================================


class SecurityLookupResponse(BaseModel):
    """Security lookup response from symbol search."""

    symbol: str
    name: str
    isin: Optional[str] = None
    exchange: str = "NSE"
    security_type: AssetClass = AssetClass.EQUITY
    sector: Optional[str] = None
    industry: Optional[str] = None
    is_active: bool = True


class AddHoldingRequest(BaseModel):
    """Request to add a new holding/tax lot."""

    symbol: str = Field(..., min_length=1, max_length=50, description="Stock symbol (e.g., RELIANCE)")
    quantity: Decimal = Field(..., gt=0, description="Number of shares purchased")
    purchase_price: Decimal = Field(..., gt=0, description="Price per share at purchase")
    purchase_date: date = Field(..., description="Date of purchase")

    # Transaction costs (optional, can be auto-calculated)
    brokerage: Optional[Decimal] = Field(None, ge=0, description="Brokerage fees")
    stt: Optional[Decimal] = Field(None, ge=0, description="Securities Transaction Tax")
    stamp_duty: Optional[Decimal] = Field(None, ge=0, description="Stamp duty charges")
    other_charges: Optional[Decimal] = Field(None, ge=0, description="Other transaction charges")

    # Optional fields
    exchange: str = Field("NSE", pattern="^(NSE|BSE)$", description="Exchange (NSE or BSE)")
    notes: Optional[str] = Field(None, max_length=500, description="Optional notes for this lot")

    # For pre-2018 purchases (grandfathering)
    fmv_jan31_2018: Optional[Decimal] = Field(
        None,
        ge=0,
        description="Fair Market Value on Jan 31, 2018 (for pre-2018 purchases)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "symbol": "RELIANCE",
                "quantity": "50",
                "purchase_price": "2450.75",
                "purchase_date": "2024-06-15",
                "brokerage": "20.00",
                "stt": "122.54",
                "stamp_duty": "18.38",
                "exchange": "NSE",
                "notes": "Bought during market dip"
            }
        }


class AddHoldingResponse(BaseModel):
    """Response after successfully adding a holding."""

    id: str
    portfolio_id: str
    symbol: str
    security_name: str
    quantity: Decimal
    purchase_price: Decimal
    purchase_date: date
    cost_basis: Decimal
    cost_per_unit: Decimal

    # Breakdown
    trade_value: Decimal
    brokerage: Decimal
    stt: Decimal
    stamp_duty: Decimal
    other_charges: Decimal
    total_charges: Decimal

    # Tax info
    is_ltcg_eligible: bool
    holding_days: int
    days_to_ltcg: Optional[int]
    fmv_grandfathering: Optional[Decimal] = None

    created_at: datetime

    class Config:
        from_attributes = True


class CalculateChargesRequest(BaseModel):
    """Request to calculate transaction charges."""

    quantity: Decimal = Field(..., gt=0)
    price: Decimal = Field(..., gt=0)
    exchange: str = Field("NSE", pattern="^(NSE|BSE)$")


class CalculateChargesResponse(BaseModel):
    """Response with calculated transaction charges."""

    trade_value: Decimal
    brokerage: Decimal
    stt: Decimal
    stamp_duty: Decimal
    exchange_fees: Decimal
    sebi_fees: Decimal
    gst: Decimal
    total_charges: Decimal
    cost_basis: Decimal
    cost_per_unit: Decimal
