"""
Risk Analytics Schema Definitions.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class RegimeInfo(BaseModel):
    """Market regime information."""

    regime: str
    description: str
    probability: Decimal
    typical_return: Decimal
    typical_volatility: Decimal


class RegimeResponse(BaseModel):
    """Current market regime response."""

    current_regime: str
    regime_probability: Decimal
    all_probabilities: dict[str, Decimal]
    regime_info: RegimeInfo
    prediction_date: date
    confidence: Decimal

    # Regime history
    regime_history: list[dict]  # Last N days with regime probabilities
    regime_duration_days: int  # Days in current regime
    average_regime_duration: dict[str, int]  # Average duration per regime

    # Feature values used for prediction
    features: dict[str, Decimal]


class FactorExposure(BaseModel):
    """Single factor exposure."""

    factor: str
    factor_name: str
    exposure: Decimal  # Beta
    t_statistic: Decimal
    contribution_to_risk: Decimal
    contribution_percent: Decimal


class FactorExposureResponse(BaseModel):
    """Portfolio factor exposures response."""

    portfolio_id: str
    analysis_date: date
    exposures: list[FactorExposure]

    # Risk decomposition
    systematic_risk: Decimal
    idiosyncratic_risk: Decimal
    total_risk: Decimal
    r_squared: Decimal

    # Factor returns
    factor_returns_1m: dict[str, Decimal]
    factor_returns_3m: dict[str, Decimal]
    factor_returns_1y: dict[str, Decimal]


class VaRMetrics(BaseModel):
    """Value at Risk metrics."""

    var_95: Decimal
    var_99: Decimal
    cvar_95: Decimal
    cvar_99: Decimal
    method: str


class RiskMetricsResponse(BaseModel):
    """Portfolio risk metrics response."""

    portfolio_id: str
    analysis_date: date

    # Basic risk metrics
    volatility_daily: Decimal
    volatility_annual: Decimal
    tracking_error: Optional[Decimal] = None
    beta: Decimal
    downside_deviation: Decimal

    # VaR metrics
    var_metrics: VaRMetrics

    # Drawdown metrics
    current_drawdown: Decimal
    max_drawdown: Decimal
    max_drawdown_start: date
    max_drawdown_end: Optional[date] = None
    max_drawdown_recovery: Optional[date] = None
    average_drawdown: Decimal
    drawdown_duration_days: int

    # Higher moments
    skewness: Decimal
    kurtosis: Decimal
    tail_ratio: Decimal  # 95th / 5th percentile ratio

    # Concentration risk
    herfindahl_index: Decimal
    effective_n: Decimal
    top_5_concentration: Decimal
    sector_concentration: dict[str, Decimal]

    # Liquidity risk
    avg_daily_volume: Decimal
    days_to_liquidate: Decimal
    illiquid_holdings_pct: Decimal


class StressScenarioResult(BaseModel):
    """Result for a single stress scenario."""

    scenario_name: str
    scenario_description: str
    portfolio_impact: Decimal
    portfolio_impact_percent: Decimal
    var_post_stress: Decimal

    # Sector impacts
    sector_impacts: dict[str, Decimal]

    # Top contributors
    top_losers: list[dict]  # symbol, impact, weight
    top_gainers: list[dict]


class StressTestResponse(BaseModel):
    """Stress test response."""

    portfolio_id: str
    analysis_date: date
    scenarios: list[StressScenarioResult]

    # Summary
    worst_case_scenario: str
    worst_case_impact: Decimal
    average_impact: Decimal

    # Historical comparison
    historical_max_loss: Decimal
    historical_max_loss_date: date


class CorrelationPair(BaseModel):
    """Correlation between two assets."""

    symbol_1: str
    symbol_2: str
    correlation: Decimal
    correlation_1y: Decimal
    correlation_change: Decimal


class CorrelationResponse(BaseModel):
    """Correlation matrix response."""

    portfolio_id: str
    analysis_date: date
    lookback_days: int
    regime_filter: Optional[str] = None

    # Full correlation matrix
    symbols: list[str]
    correlation_matrix: list[list[Decimal]]

    # Summary statistics
    average_correlation: Decimal
    median_correlation: Decimal
    max_correlation: Decimal
    min_correlation: Decimal

    # Notable pairs
    highest_correlations: list[CorrelationPair]
    lowest_correlations: list[CorrelationPair]
    largest_changes: list[CorrelationPair]

    # Clustering
    clusters: list[list[str]]  # Groups of highly correlated assets


class RiskContributionItem(BaseModel):
    """Risk contribution from single holding."""

    symbol: str
    weight: Decimal
    volatility: Decimal
    marginal_risk: Decimal
    risk_contribution: Decimal
    risk_contribution_percent: Decimal
    diversification_benefit: Decimal


class RiskContributionResponse(BaseModel):
    """Portfolio risk contribution response."""

    portfolio_id: str
    analysis_date: date
    total_risk: Decimal
    contributions: list[RiskContributionItem]

    # Summary
    largest_risk_contributor: str
    largest_risk_contribution: Decimal
    most_diversifying: str
    diversification_ratio: Decimal


class SensitivityAnalysis(BaseModel):
    """Sensitivity to market factors."""

    factor: str
    sensitivity: Decimal  # Change in portfolio value per 1% factor move
    current_exposure: Decimal


class SensitivityResponse(BaseModel):
    """Portfolio sensitivity analysis."""

    portfolio_id: str
    analysis_date: date
    sensitivities: list[SensitivityAnalysis]

    # Key sensitivities
    nifty_sensitivity: Decimal
    inr_sensitivity: Decimal
    rate_sensitivity: Decimal
    oil_sensitivity: Decimal


class TaxRiskMetrics(BaseModel):
    """Tax-related risk metrics."""

    unrealized_stcg: Decimal
    unrealized_ltcg: Decimal
    potential_stcg_tax: Decimal
    potential_ltcg_tax: Decimal
    ltcg_exemption_remaining: Decimal
    positions_near_ltcg_threshold: list[dict]  # Positions within 30 days of LTCG
    wash_sale_risk: list[dict]  # Recently sold positions


class ComprehensiveRiskResponse(BaseModel):
    """Comprehensive risk report."""

    portfolio_id: str
    generated_at: datetime
    risk_metrics: RiskMetricsResponse
    factor_exposures: FactorExposureResponse
    stress_tests: StressTestResponse
    risk_contributions: RiskContributionResponse
    current_regime: RegimeResponse
    tax_risk: TaxRiskMetrics

    # Risk score (0-100)
    overall_risk_score: int
    risk_category: str  # Low, Moderate, High, Very High
    risk_alerts: list[str]  # Notable risk concerns
