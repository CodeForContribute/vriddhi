"""
Optimization Schema Definitions.
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from vriddhi.tax import rules


class OptimizationMethod(str, Enum):
    """Optimization method types."""

    MEAN_VARIANCE = "mean_variance"  # Classic Markowitz -- the default
    MPS = "mps"  # Matrix Product State (tensor network) -- opt-in, experimental
    RISK_PARITY = "risk_parity"
    MIN_VARIANCE = "min_variance"
    MAX_SHARPE = "max_sharpe"
    BLACK_LITTERMAN = "black_litterman"


class RiskMeasure(str, Enum):
    """Risk measure types."""

    VARIANCE = "variance"
    CVAR = "cvar"  # Conditional VaR
    MAX_DRAWDOWN = "max_drawdown"
    VOLATILITY = "volatility"


class OptimizationConstraints(BaseModel):
    """Portfolio optimization constraints."""

    # Weight constraints
    min_weight: Decimal = Field(Decimal("0"), ge=0, le=1)
    max_weight: Decimal = Field(Decimal("0.10"), gt=0, le=1)  # SEBI 10% rule
    min_positions: int = Field(5, ge=1)
    max_positions: int = Field(50, ge=1)

    # Sector constraints
    max_sector_weight: Decimal = Field(Decimal("0.30"), gt=0, le=1)
    sector_weights: dict[str, tuple[Decimal, Decimal]] | None = None  # min, max per sector

    # Asset class constraints
    asset_class_weights: dict[str, tuple[Decimal, Decimal]] | None = None

    # Risk constraints
    max_volatility: Decimal | None = Field(None, gt=0)
    max_var_95: Decimal | None = Field(None, gt=0)
    max_cvar_95: Decimal | None = Field(None, gt=0)
    max_drawdown: Decimal | None = Field(None, gt=0, le=1)

    # Factor constraints
    max_factor_exposure: dict[str, Decimal] | None = None  # Factor name -> max exposure
    min_factor_exposure: dict[str, Decimal] | None = None

    # Turnover constraint
    max_turnover: Decimal | None = Field(None, gt=0, le=2)  # Max two-way turnover

    # Transaction cost threshold
    min_trade_value: Decimal = Field(Decimal("1000"), ge=0)

    # Lot size enforcement
    enforce_lot_sizes: bool = True

    # Tax awareness
    tax_aware: bool = True
    # Default to the statutory rates in force today; callers may override to
    # model a different tax sensitivity.
    stcg_penalty: Decimal = Field(
        default_factory=lambda: rules.equity_stcg_rate(date.today()), ge=0, le=1
    )
    ltcg_penalty: Decimal = Field(
        default_factory=lambda: rules.equity_ltcg_rate(date.today()), ge=0, le=1
    )


class OptimizationRequest(BaseModel):
    """Portfolio optimization request."""

    portfolio_id: str
    method: OptimizationMethod = OptimizationMethod.MEAN_VARIANCE
    risk_aversion: Decimal = Field(Decimal("2.0"), gt=0, le=10)
    risk_measure: RiskMeasure = RiskMeasure.VARIANCE
    constraints: OptimizationConstraints = Field(default_factory=OptimizationConstraints)

    # Target specifications
    target_return: Decimal | None = None
    target_risk: Decimal | None = None

    # MPS-specific parameters
    mps_bond_dimension: int = Field(32, ge=8, le=128)
    mps_physical_dimension: int = Field(40, ge=20, le=100)
    dmrg_max_sweeps: int = Field(10, ge=1, le=50)

    # Historical data period
    lookback_days: int = Field(252, ge=30, le=1260)  # 1-5 years

    # Regime awareness
    regime_conditional: bool = True
    current_regime_weight: Decimal = Field(Decimal("0.5"), ge=0, le=1)

    # Universe
    include_symbols: list[str] | None = None  # Additional symbols to consider
    exclude_symbols: list[str] | None = None


class OptimizationJobStatus(str, Enum):
    """Optimization job status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OptimizationStatus(BaseModel):
    """Optimization job status response."""

    job_id: str
    status: OptimizationJobStatus
    progress: int = Field(..., ge=0, le=100)
    message: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None


class OptimizedWeight(BaseModel):
    """Single optimized weight."""

    symbol: str
    name: str | None = None
    current_weight: Decimal
    target_weight: Decimal
    weight_change: Decimal
    current_value: Decimal
    target_value: Decimal
    trade_value: Decimal
    trade_direction: Literal["buy", "sell", "hold"]
    tax_impact: Decimal | None = None  # Expected tax if selling


class OptimizationMetrics(BaseModel):
    """Optimization result metrics."""

    expected_return: Decimal
    expected_volatility: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    var_95: Decimal
    cvar_95: Decimal
    max_drawdown: Decimal
    diversification_ratio: Decimal
    effective_n: Decimal  # Effective number of positions
    herfindahl_index: Decimal
    turnover: Decimal
    transaction_cost: Decimal
    tax_cost: Decimal


class ComparisonMetrics(BaseModel):
    """Before/after comparison metrics."""

    metric: str
    current: Decimal
    optimized: Decimal
    change: Decimal
    change_percent: Decimal


class OptimizationResponse(BaseModel):
    """Portfolio optimization response."""

    job_id: str
    portfolio_id: str
    method: OptimizationMethod
    status: OptimizationJobStatus
    created_at: datetime
    completed_at: datetime | None = None

    # Current portfolio state
    current_value: Decimal

    # Optimized weights
    weights: list[OptimizedWeight]

    # Performance metrics
    current_metrics: OptimizationMetrics
    optimized_metrics: OptimizationMetrics
    comparison: list[ComparisonMetrics]

    # Regime information
    current_regime: str | None = None
    regime_probabilities: dict[str, Decimal] | None = None

    # Execution summary
    total_buy_value: Decimal
    total_sell_value: Decimal
    net_cash_flow: Decimal
    estimated_fees: Decimal
    estimated_tax: Decimal

    # Convergence info (for MPS)
    convergence_info: dict | None = None


class BacktestRequest(BaseModel):
    """Backtest request."""

    portfolio_id: str | None = None  # If None, use provided weights
    initial_weights: dict[str, Decimal] | None = None  # Symbol -> weight
    method: OptimizationMethod = OptimizationMethod.MEAN_VARIANCE
    constraints: OptimizationConstraints = Field(default_factory=OptimizationConstraints)

    # Backtest period
    start_date: date
    end_date: date

    # Rebalancing
    rebalance_frequency: Literal["daily", "weekly", "monthly", "quarterly"] = "monthly"
    rebalance_threshold: Decimal = Field(Decimal("0.05"), ge=0)  # 5% drift threshold

    # Parameters
    initial_capital: Decimal = Field(Decimal("1000000"), gt=0)
    include_transaction_costs: bool = True
    include_tax: bool = True

    # Benchmark
    benchmark: str = "NIFTY50"


class BacktestPeriodMetrics(BaseModel):
    """Metrics for a backtest period."""

    date: date
    portfolio_value: Decimal
    benchmark_value: Decimal
    portfolio_return: Decimal
    benchmark_return: Decimal
    cumulative_return: Decimal
    benchmark_cumulative_return: Decimal
    drawdown: Decimal
    regime: str | None = None


class BacktestTradeLog(BaseModel):
    """Backtest trade log entry."""

    date: date
    symbol: str
    side: Literal["buy", "sell"]
    quantity: Decimal
    price: Decimal
    value: Decimal
    fees: Decimal
    tax: Decimal | None = None
    reason: str  # "rebalance", "threshold", "tax_harvest"


class BacktestResponse(BaseModel):
    """Backtest response."""

    request: BacktestRequest
    started_at: datetime
    completed_at: datetime

    # Summary metrics
    final_value: Decimal
    total_return: Decimal
    annualized_return: Decimal
    volatility: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    max_drawdown: Decimal
    calmar_ratio: Decimal

    # Benchmark comparison
    benchmark_return: Decimal
    benchmark_volatility: Decimal
    benchmark_sharpe: Decimal
    alpha: Decimal
    beta: Decimal
    tracking_error: Decimal
    information_ratio: Decimal

    # Costs
    total_transaction_costs: Decimal
    total_tax_paid: Decimal
    total_rebalances: int

    # Time series
    periods: list[BacktestPeriodMetrics]
    trades: list[BacktestTradeLog]

    # Regime analysis
    regime_returns: dict[str, Decimal]  # Return per regime
    regime_periods: dict[str, int]  # Days in each regime


class EfficientFrontierPoint(BaseModel):
    """Single point on efficient frontier."""

    expected_return: Decimal
    volatility: Decimal
    sharpe_ratio: Decimal
    weights: dict[str, Decimal]


class EfficientFrontierResponse(BaseModel):
    """Efficient frontier response."""

    portfolio_id: str
    method: OptimizationMethod
    points: list[EfficientFrontierPoint]
    current_portfolio: EfficientFrontierPoint
    optimal_portfolio: EfficientFrontierPoint  # Max Sharpe
    min_variance_portfolio: EfficientFrontierPoint
