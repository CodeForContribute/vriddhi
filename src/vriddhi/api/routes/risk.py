"""
Risk analytics routes.

Provides regime detection, factor exposures, VaR/CVaR, and stress testing.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

import numpy as np
import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.config import get_settings
from vriddhi.api.routes.auth import get_current_user
from vriddhi.api.schemas.mobile import (
    MobileFactorExposuresResponse,
    MobileRiskMetricsResponse,
)
from vriddhi.data.models import FactorExposure as FactorExposureModel
from vriddhi.data.models import (
    FIIDIIFlow,
    Holding,
    MarketRegimeState,
    Portfolio,
    Price,
    Security,
)

logger = structlog.get_logger(__name__)
router = APIRouter()

# Regime descriptions
REGIME_DESCRIPTIONS = {
    "bull_low_vol": "Market is in a bullish phase with below-average volatility. FII flows are positive.",
    "bull_high_vol": "Bullish trend but with elevated volatility. Markets may be choppy.",
    "bear_low_vol": "Gradual downtrend with low volatility. Markets grinding lower.",
    "bear_high_vol": "Bearish phase with high volatility. Increased uncertainty.",
    "crisis": "Extreme market stress. Risk-off mode with sharp drawdowns.",
}

REGIME_NAMES = {
    "bull_low_vol": "Bull Market - Low Volatility",
    "bull_high_vol": "Bull Market - High Volatility",
    "bear_low_vol": "Bear Market - Low Volatility",
    "bear_high_vol": "Bear Market - High Volatility",
    "crisis": "Crisis Mode",
}


async def verify_portfolio_ownership(
    portfolio_id: str, user_id: str, db: AsyncSession
) -> Portfolio:
    """Verify user owns the portfolio."""
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    return portfolio


async def get_benchmark_returns(
    days: int, db: AsyncSession, benchmark_symbol: str = "NIFTY 50"
) -> tuple[list[date], list[float]]:
    """
    Get benchmark (Nifty 50) returns for a given period.

    Args:
        days: Number of days of history
        db: Database session
        benchmark_symbol: Benchmark symbol (default: NIFTY 50)

    Returns:
        Tuple of (dates, returns)
    """
    start_date = date.today() - timedelta(days=days + 10)

    # Find the benchmark security (Nifty 50 index)
    benchmark_result = await db.execute(
        select(Security)
        .where(Security.symbol.ilike(f"%{benchmark_symbol.replace(' ', '%')}%"))
        .limit(1)
    )
    benchmark = benchmark_result.scalar_one_or_none()

    if not benchmark:
        # Try alternate symbols
        for alt_symbol in ["^NSEI", "NIFTY", "NIFTY50"]:
            alt_result = await db.execute(
                select(Security).where(Security.symbol.ilike(f"%{alt_symbol}%")).limit(1)
            )
            benchmark = alt_result.scalar_one_or_none()
            if benchmark:
                break

    if not benchmark:
        return [], []

    # Get price history
    prices_result = await db.execute(
        select(Price)
        .where(Price.security_id == benchmark.id)
        .where(Price.date >= start_date)
        .order_by(Price.date)
    )
    prices = prices_result.scalars().all()

    if len(prices) < 2:
        return [], []

    # Calculate returns
    dates_list = []
    returns_list = []
    for i in range(1, len(prices)):
        prev_price = float(prices[i - 1].close)
        curr_price = float(prices[i].close)
        if prev_price > 0:
            ret = (curr_price - prev_price) / prev_price
            returns_list.append(ret)
            dates_list.append(prices[i].date)

    return dates_list[-days:], returns_list[-days:]


def calculate_beta_and_rsquared(
    portfolio_returns: list[float],
    benchmark_returns: list[float],
) -> tuple[float, float, float]:
    """
    Calculate beta, R-squared, and specific risk from portfolio and benchmark returns.

    Args:
        portfolio_returns: Portfolio daily returns
        benchmark_returns: Benchmark daily returns

    Returns:
        Tuple of (beta, r_squared, specific_risk)
    """
    if len(portfolio_returns) < 20 or len(benchmark_returns) < 20:
        return 1.0, 0.0, 0.15  # Default values

    # Align arrays (use minimum length)
    min_len = min(len(portfolio_returns), len(benchmark_returns))
    port_ret = np.array(portfolio_returns[-min_len:])
    bench_ret = np.array(benchmark_returns[-min_len:])

    # Calculate beta: Cov(portfolio, benchmark) / Var(benchmark)
    cov_matrix = np.cov(port_ret, bench_ret)
    if cov_matrix.shape == (2, 2):
        covariance = cov_matrix[0, 1]
        bench_variance = cov_matrix[1, 1]
        beta = covariance / bench_variance if bench_variance > 1e-10 else 1.0
    else:
        beta = 1.0

    # Calculate R-squared: correlation^2
    if len(port_ret) > 1 and np.std(port_ret) > 0 and np.std(bench_ret) > 0:
        correlation = np.corrcoef(port_ret, bench_ret)[0, 1]
        r_squared = correlation**2
    else:
        r_squared = 0.0

    # Calculate specific (idiosyncratic) risk
    # Residual returns = portfolio returns - beta * benchmark returns
    predicted_returns = beta * bench_ret
    residual_returns = port_ret - predicted_returns
    specific_risk = float(np.std(residual_returns) * np.sqrt(252))  # Annualized

    # Clamp values to reasonable ranges
    beta = max(-3.0, min(3.0, beta))
    r_squared = max(0.0, min(1.0, r_squared))
    specific_risk = max(0.0, min(1.0, specific_risk))

    return float(beta), float(r_squared), float(specific_risk)


async def get_portfolio_returns(
    portfolio_id: UUID, days: int, db: AsyncSession
) -> tuple[list[date], list[float]]:
    """Calculate daily portfolio returns from holdings and prices."""
    # Get portfolio holdings
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio_id)
    )
    holdings = holdings_result.all()

    if not holdings:
        return [], []

    # Get price history for all securities
    start_date = date.today() - timedelta(days=days + 10)
    security_ids = [h[1].id for h in holdings]

    prices_result = await db.execute(
        select(Price)
        .where(Price.security_id.in_(security_ids))
        .where(Price.date >= start_date)
        .order_by(Price.date)
    )
    all_prices = prices_result.scalars().all()

    # Build price matrix
    price_by_date_security = {}
    for p in all_prices:
        if p.date not in price_by_date_security:
            price_by_date_security[p.date] = {}
        price_by_date_security[p.date][p.security_id] = float(p.close)

    # Calculate weights from holdings
    total_value = sum(float(h[0].quantity) * float(h[0].average_cost) for h in holdings)
    weights = (
        {h[1].id: float(h[0].quantity) * float(h[0].average_cost) / total_value for h in holdings}
        if total_value > 0
        else {}
    )

    # Calculate portfolio returns
    dates = sorted(price_by_date_security.keys())
    returns = []
    return_dates = []

    for i in range(1, len(dates)):
        prev_date = dates[i - 1]
        curr_date = dates[i]

        portfolio_return = 0.0
        for security_id, weight in weights.items():
            prev_price = price_by_date_security[prev_date].get(security_id)
            curr_price = price_by_date_security[curr_date].get(security_id)
            if prev_price and curr_price and prev_price > 0:
                security_return = (curr_price - prev_price) / prev_price
                portfolio_return += weight * security_return

        returns.append(portfolio_return)
        return_dates.append(curr_date)

    return return_dates[-days:], returns[-days:]


# Response schemas
class RegimeState(BaseModel):
    """Current market regime."""

    date: date
    regime: str
    regime_name: str
    probabilities: dict[str, Decimal]
    description: str


class RegimeHistory(BaseModel):
    """Historical regime data."""

    dates: list[date]
    regimes: list[str]
    transition_dates: list[date]


class FactorExposure(BaseModel):
    """Single factor exposure."""

    factor_name: str
    beta: Decimal
    contribution_to_risk: Decimal
    factor_return_1m: Decimal | None


class PortfolioFactorExposures(BaseModel):
    """Portfolio factor exposures."""

    portfolio_id: str
    as_of_date: date
    exposures: list[FactorExposure]
    specific_risk: Decimal
    r_squared: Decimal


class RiskMetrics(BaseModel):
    """Portfolio risk metrics."""

    portfolio_id: str
    as_of_date: date

    # Volatility
    volatility_1m: Decimal
    volatility_3m: Decimal
    volatility_1y: Decimal

    # Value at Risk
    var_95_1d: Decimal
    var_99_1d: Decimal
    var_95_1m: Decimal

    # Conditional VaR (Expected Shortfall)
    cvar_95_1d: Decimal
    cvar_99_1d: Decimal

    # Drawdown
    current_drawdown: Decimal
    max_drawdown_1y: Decimal

    # Beta
    beta_nifty: Decimal

    # Tracking
    tracking_error: Decimal | None


class StressScenario(BaseModel):
    """Stress test scenario result."""

    scenario_name: str
    description: str
    historical_date: date | None
    portfolio_return: Decimal
    benchmark_return: Decimal | None
    worst_holdings: list[dict]


class StressTestResult(BaseModel):
    """Stress test results."""

    portfolio_id: str
    as_of_date: date
    scenarios: list[StressScenario]


class CorrelationMatrix(BaseModel):
    """Correlation matrix."""

    symbols: list[str]
    matrix: list[list[Decimal]]
    regime: str | None
    as_of_date: date


# Routes
@router.get("/regime", response_model=RegimeState)
async def get_current_regime(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get current market regime classification.

    Based on HMM analysis of India VIX, FII flows, and other signals.
    """
    # Fetch latest regime state from database
    result = await db.execute(
        select(MarketRegimeState).order_by(MarketRegimeState.date.desc()).limit(1)
    )
    regime_state = result.scalar_one_or_none()

    if regime_state:
        regime = regime_state.regime
        return RegimeState(
            date=regime_state.date,
            regime=regime,
            regime_name=REGIME_NAMES.get(regime, regime),
            probabilities={
                "bull_low_vol": Decimal(str(regime_state.prob_bull_low_vol or 0)),
                "bull_high_vol": Decimal(str(regime_state.prob_bull_high_vol or 0)),
                "bear_low_vol": Decimal(str(regime_state.prob_bear_low_vol or 0)),
                "bear_high_vol": Decimal(str(regime_state.prob_bear_high_vol or 0)),
                "crisis": Decimal(str(regime_state.prob_crisis or 0)),
            },
            description=REGIME_DESCRIPTIONS.get(regime, "Unknown regime state."),
        )

    # Return default if no regime data exists
    return RegimeState(
        date=date.today(),
        regime="bull_low_vol",
        regime_name="Bull Market - Low Volatility",
        probabilities={
            "bull_low_vol": Decimal("0.65"),
            "bull_high_vol": Decimal("0.20"),
            "bear_low_vol": Decimal("0.08"),
            "bear_high_vol": Decimal("0.05"),
            "crisis": Decimal("0.02"),
        },
        description=REGIME_DESCRIPTIONS["bull_low_vol"],
    )


@router.get("/regime/history", response_model=RegimeHistory)
async def get_regime_history(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get historical regime classifications.
    """
    # Default to last 1 year if not specified
    if not end_date:
        end_date = date.today()
    if not start_date:
        start_date = end_date - timedelta(days=365)

    # Query regime history
    result = await db.execute(
        select(MarketRegimeState)
        .where(MarketRegimeState.date >= start_date)
        .where(MarketRegimeState.date <= end_date)
        .order_by(MarketRegimeState.date)
    )
    regime_states = result.scalars().all()

    if not regime_states:
        return RegimeHistory(
            dates=[],
            regimes=[],
            transition_dates=[],
        )

    # Extract data
    dates = [rs.date for rs in regime_states]
    regimes = [rs.regime for rs in regime_states]

    # Find transition dates (where regime changed)
    transition_dates = []
    for i in range(1, len(regimes)):
        if regimes[i] != regimes[i - 1]:
            transition_dates.append(dates[i])

    return RegimeHistory(
        dates=dates,
        regimes=regimes,
        transition_dates=transition_dates,
    )


@router.get("/portfolio/{portfolio_id}/risk", response_model=RiskMetrics)
async def get_portfolio_risk(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get portfolio risk metrics.

    Includes volatility, VaR, CVaR, drawdown, and beta calculations.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Get portfolio returns for different periods
    _, returns_1y = await get_portfolio_returns(portfolio.id, 252, db)
    _, returns_3m = await get_portfolio_returns(portfolio.id, 63, db)
    _, returns_1m = await get_portfolio_returns(portfolio.id, 21, db)

    if not returns_1y:
        # Return placeholder metrics if no return data
        return RiskMetrics(
            portfolio_id=portfolio_id,
            as_of_date=date.today(),
            volatility_1m=Decimal("0"),
            volatility_3m=Decimal("0"),
            volatility_1y=Decimal("0"),
            var_95_1d=Decimal("0"),
            var_99_1d=Decimal("0"),
            var_95_1m=Decimal("0"),
            cvar_95_1d=Decimal("0"),
            cvar_99_1d=Decimal("0"),
            current_drawdown=Decimal("0"),
            max_drawdown_1y=Decimal("0"),
            beta_nifty=Decimal("1.0"),
            tracking_error=None,
        )

    returns_arr = np.array(returns_1y)

    # Calculate annualized volatility
    vol_1y = np.std(returns_arr) * np.sqrt(252) if len(returns_arr) > 1 else 0
    vol_3m = np.std(returns_3m) * np.sqrt(252) if len(returns_3m) > 1 else 0
    vol_1m = np.std(returns_1m) * np.sqrt(252) if len(returns_1m) > 1 else 0

    # Calculate VaR (Historical method)
    var_95_1d = np.percentile(returns_arr, 5) if len(returns_arr) > 20 else 0
    var_99_1d = np.percentile(returns_arr, 1) if len(returns_arr) > 20 else 0
    var_95_1m = var_95_1d * np.sqrt(21)  # Scale to 1 month

    # Calculate CVaR (Expected Shortfall)
    cvar_95_1d = np.mean(returns_arr[returns_arr <= var_95_1d]) if len(returns_arr) > 20 else 0
    cvar_99_1d = np.mean(returns_arr[returns_arr <= var_99_1d]) if len(returns_arr) > 20 else 0

    # Calculate drawdown
    cumulative = np.cumprod(1 + returns_arr)
    running_max = np.maximum.accumulate(cumulative)
    drawdowns = (cumulative - running_max) / running_max
    current_drawdown = drawdowns[-1] if len(drawdowns) > 0 else 0
    max_drawdown = np.min(drawdowns) if len(drawdowns) > 0 else 0

    # Beta calculation against Nifty 50
    _, benchmark_returns = await get_benchmark_returns(252, db)
    if benchmark_returns and len(benchmark_returns) >= 20:
        beta, _, _ = calculate_beta_and_rsquared(returns_1y, benchmark_returns)
        beta_nifty = Decimal(str(round(beta, 4)))
    else:
        beta_nifty = Decimal("1.0")  # Default if no benchmark data

    return RiskMetrics(
        portfolio_id=portfolio_id,
        as_of_date=date.today(),
        volatility_1m=Decimal(str(round(vol_1m, 4))),
        volatility_3m=Decimal(str(round(vol_3m, 4))),
        volatility_1y=Decimal(str(round(vol_1y, 4))),
        var_95_1d=Decimal(str(round(abs(var_95_1d), 4))),
        var_99_1d=Decimal(str(round(abs(var_99_1d), 4))),
        var_95_1m=Decimal(str(round(abs(var_95_1m), 4))),
        cvar_95_1d=Decimal(str(round(abs(cvar_95_1d), 4))),
        cvar_99_1d=Decimal(str(round(abs(cvar_99_1d), 4))),
        current_drawdown=Decimal(str(round(current_drawdown, 4))),
        max_drawdown_1y=Decimal(str(round(abs(max_drawdown), 4))),
        beta_nifty=beta_nifty,
        tracking_error=None,
    )


@router.get("/portfolio/{portfolio_id}/factors", response_model=PortfolioFactorExposures)
async def get_factor_exposures(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get portfolio factor exposures.

    Returns exposure to Indian factor model (11 factors).
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Get portfolio holdings with security info
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    holdings = holdings_result.all()

    if not holdings:
        return PortfolioFactorExposures(
            portfolio_id=portfolio_id,
            as_of_date=date.today(),
            exposures=[],
            specific_risk=Decimal("0"),
            r_squared=Decimal("0"),
        )

    # Calculate portfolio weights
    total_value = sum(float(h[0].quantity) * float(h[0].average_cost) for h in holdings)
    weights = (
        {h[1].id: float(h[0].quantity) * float(h[0].average_cost) / total_value for h in holdings}
        if total_value > 0
        else {}
    )

    # The factor_exposures table is wide - one row per security per as_of_date
    # with a column for each factor beta. This block queried it as if it were
    # long (fe.date, fe.factor_name, fe.exposure), none of which exist, so the
    # endpoint answered 500 "type object 'FactorExposure' has no attribute
    # 'date'" for any portfolio that actually had exposures on file.
    FACTOR_COLUMNS = {
        "Market": "market_beta",
        "Size": "size_beta",
        "Value": "value_beta",
        "Momentum": "momentum_beta",
        "Quality": "quality_beta",
        "Low Volatility": "low_vol_beta",
        "FII Ownership": "fii_ownership_beta",
        "Promoter Holding": "promoter_beta",
        "PSU": "psu_beta",
        "Liquidity": "liquidity_beta",
        "Export": "export_beta",
    }

    security_ids = list(weights.keys())
    factor_result = await db.execute(
        select(FactorExposureModel)
        .where(FactorExposureModel.security_id.in_(security_ids))
        .order_by(FactorExposureModel.as_of_date.desc())
    )

    # Newest row per security; the order_by above puts it first.
    latest: dict = {}
    for row in factor_result.scalars().all():
        latest.setdefault(row.security_id, row)

    factor_exposures: dict[str, float] = {}
    for security_id, row in latest.items():
        weight = weights.get(security_id)
        if weight is None:
            continue
        for factor_name, column in FACTOR_COLUMNS.items():
            beta = getattr(row, column, None)
            if beta is None:
                continue
            factor_exposures[factor_name] = factor_exposures.get(factor_name, 0.0) + weight * float(
                beta
            )

    exposures = []
    for factor_name, beta in factor_exposures.items():
        exposures.append(
            FactorExposure(
                factor_name=factor_name,
                beta=Decimal(str(round(beta, 4))),
                contribution_to_risk=Decimal(str(round(abs(beta) * 0.1, 4))),
                factor_return_1m=None,
            )
        )

    # If no factor data, return default Indian factors
    if not exposures:
        default_factors = [
            "Market",
            "Size",
            "Value",
            "Momentum",
            "Quality",
            "Low Volatility",
            "Dividend Yield",
            "Growth",
            "Liquidity",
            "Beta",
            "Leverage",
        ]
        exposures = [
            FactorExposure(
                factor_name=f,
                beta=Decimal("0"),
                contribution_to_risk=Decimal("0"),
                factor_return_1m=None,
            )
            for f in default_factors
        ]

    # Calculate specific risk and R-squared using portfolio vs benchmark returns
    _, portfolio_returns = await get_portfolio_returns(portfolio.id, 252, db)
    _, benchmark_returns = await get_benchmark_returns(252, db)

    if portfolio_returns and benchmark_returns and len(portfolio_returns) >= 20:
        _, r_squared, specific_risk = calculate_beta_and_rsquared(
            portfolio_returns, benchmark_returns
        )
        specific_risk_decimal = Decimal(str(round(specific_risk, 4)))
        r_squared_decimal = Decimal(str(round(r_squared, 4)))
    else:
        # Default values when insufficient data
        specific_risk_decimal = Decimal("0.15")
        r_squared_decimal = Decimal("0.50")

    return PortfolioFactorExposures(
        portfolio_id=portfolio_id,
        as_of_date=date.today(),
        exposures=exposures,
        specific_risk=specific_risk_decimal,
        r_squared=r_squared_decimal,
    )


# Historical crisis scenarios - configurable stress test scenarios
# In production, these could be loaded from a config file or database
CRISIS_SCENARIOS = [
    {
        "name": "2008 Global Financial Crisis",
        "description": "Lehman collapse and global market meltdown",
        "date": date(2008, 10, 1),
        "nifty_return": -0.52,  # Nifty fell ~52% from peak
        "sector_impacts": {
            "Banking": -0.60,
            "Financials": -0.60,
            "NBFC": -0.55,
            "Information Technology": -0.45,
            "IT": -0.45,
            "Auto": -0.50,
            "Automobile": -0.50,
            "Real Estate": -0.55,
            "Realty": -0.55,
            "Oil & Gas": -0.40,
            "Metals": -0.45,
        },
    },
    {
        "name": "2020 COVID Crash",
        "description": "March 2020 pandemic-induced crash",
        "date": date(2020, 3, 23),
        "nifty_return": -0.38,
        "sector_impacts": {
            "Travel": -0.55,
            "Tourism": -0.55,
            "Aviation": -0.60,
            "Banking": -0.42,
            "Financials": -0.40,
            "Pharma": 0.05,
            "Healthcare": 0.08,
            "IT": -0.35,
            "Information Technology": -0.35,
            "FMCG": -0.20,
            "Consumer Goods": -0.20,
        },
    },
    {
        "name": "2016 Demonetization",
        "description": "Sudden demonetization announcement impact",
        "date": date(2016, 11, 8),
        "nifty_return": -0.06,
        "sector_impacts": {
            "Real Estate": -0.15,
            "Realty": -0.15,
            "Banking": -0.10,
            "Financials": -0.08,
            "FMCG": -0.03,
            "Consumer Goods": -0.03,
            "Auto": -0.08,
            "Automobile": -0.08,
        },
    },
    {
        "name": "2018 IL&FS Crisis",
        "description": "Shadow banking crisis in India",
        "date": date(2018, 9, 1),
        "nifty_return": -0.15,
        "sector_impacts": {
            "NBFC": -0.35,
            "Financials": -0.25,
            "Banking": -0.20,
            "Infrastructure": -0.18,
            "Real Estate": -0.22,
            "Realty": -0.22,
        },
    },
    {
        "name": "2022 Russia-Ukraine War",
        "description": "Geopolitical tensions and commodity spike",
        "date": date(2022, 2, 24),
        "nifty_return": -0.08,
        "sector_impacts": {
            "Oil & Gas": 0.10,
            "Energy": 0.08,
            "Metals": 0.05,
            "Mining": 0.05,
            "IT": -0.12,
            "Information Technology": -0.12,
            "Auto": -0.10,
            "Automobile": -0.10,
        },
    },
]


@router.get("/portfolio/{portfolio_id}/stress", response_model=StressTestResult)
async def get_stress_test(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get stress test results for portfolio.

    Tests portfolio against historical crisis scenarios using actual
    holdings data and factor exposures from the database.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Get portfolio holdings with security info
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    holdings = holdings_result.all()

    if not holdings:
        # Return empty scenarios if no holdings
        return StressTestResult(
            portfolio_id=portfolio_id,
            as_of_date=date.today(),
            scenarios=[],
        )

    # Get latest prices for accurate current values
    security_ids = [sec.id for _, sec in holdings]
    prices_query = (
        select(Price.security_id, Price.close)
        .where(Price.security_id.in_(security_ids))
        .order_by(Price.security_id, Price.date.desc())
        .distinct(Price.security_id)
    )
    prices_result = await db.execute(prices_query)
    latest_prices = {row[0]: float(row[1]) for row in prices_result.all()}

    # Get factor exposures (market beta) for securities
    factor_query = (
        select(FactorExposureModel.security_id, FactorExposureModel.market_beta)
        .where(FactorExposureModel.security_id.in_(security_ids))
        # as_of_date, not date - the column is named as_of_date on the table.
        .order_by(FactorExposureModel.security_id, FactorExposureModel.as_of_date.desc())
        .distinct(FactorExposureModel.security_id)
    )
    factor_result = await db.execute(factor_query)
    betas = {row[0]: float(row[1]) if row[1] else 1.0 for row in factor_result.all()}

    # Calculate portfolio weights and collect info
    holdings_info = []
    total_value = Decimal("0")

    for holding, security in holdings:
        # Use latest price if available, otherwise use average cost
        price = latest_prices.get(security.id, float(holding.average_cost))
        value = float(holding.quantity) * price
        total_value += Decimal(str(value))

        holdings_info.append(
            {
                "symbol": security.symbol,
                "sector": security.sector or "Other",
                "value": value,
                "security_id": security.id,
                "beta": betas.get(security.id, 1.0),  # Default beta = 1
            }
        )

    # Calculate weights
    for h in holdings_info:
        h["weight"] = h["value"] / float(total_value) if total_value > 0 else 0

    # Calculate stress scenarios
    scenarios = []
    for crisis in CRISIS_SCENARIOS:
        portfolio_return = 0.0
        holding_impacts = []

        for h in holdings_info:
            # Get sector-specific impact or use market impact adjusted by beta
            sector_impact = crisis["sector_impacts"].get(h["sector"])
            if sector_impact is not None:
                security_return = sector_impact
            else:
                # Use market return adjusted by security's beta
                security_return = crisis["nifty_return"] * h["beta"]

            holding_impact = security_return * h["weight"]
            portfolio_return += holding_impact

            holding_impacts.append(
                {
                    "symbol": h["symbol"],
                    "weight": h["weight"],
                    "return": security_return,
                    "impact": holding_impact,
                }
            )

        # Sort by impact (worst first, i.e., most negative)
        holding_impacts.sort(key=lambda x: x["impact"])

        worst_holdings = [
            {
                "symbol": h["symbol"],
                "weight": round(h["weight"] * 100, 2),
                "estimated_loss": round(h["impact"] * 100, 2),
            }
            for h in holding_impacts[:3]
        ]

        scenarios.append(
            StressScenario(
                scenario_name=crisis["name"],
                description=crisis["description"],
                historical_date=crisis["date"],
                portfolio_return=Decimal(str(round(portfolio_return, 4))),
                benchmark_return=Decimal(str(round(crisis["nifty_return"], 4))),
                worst_holdings=worst_holdings,
            )
        )

    return StressTestResult(
        portfolio_id=portfolio_id,
        as_of_date=date.today(),
        scenarios=scenarios,
    )


@router.get("/correlations", response_model=CorrelationMatrix)
async def get_correlations(
    symbols: str | None = Query(None, description="Comma-separated symbols"),
    regime: str | None = Query(
        None, pattern="^(bull_low_vol|bull_high_vol|bear_low_vol|bear_high_vol|crisis)$"
    ),
    lookback_days: int = Query(default=252, ge=20, le=1260),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get correlation matrix for specified symbols.

    Optionally filter by market regime for regime-conditional correlations.
    """
    symbol_list = [s.strip().upper() for s in symbols.split(",")] if symbols else []

    if len(symbol_list) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 2 symbols required",
        )

    # Get securities by symbol
    securities_result = await db.execute(select(Security).where(Security.symbol.in_(symbol_list)))
    securities = securities_result.scalars().all()

    if len(securities) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 2 valid symbols required",
        )

    security_ids = [s.id for s in securities]
    symbol_map = {s.id: s.symbol for s in securities}

    # Fetch price history
    start_date = date.today() - timedelta(days=lookback_days + 10)
    prices_result = await db.execute(
        select(Price)
        .where(Price.security_id.in_(security_ids))
        .where(Price.date >= start_date)
        .order_by(Price.date)
    )
    all_prices = prices_result.scalars().all()

    # Build price matrix by date and security
    price_by_date = {}
    for p in all_prices:
        if p.date not in price_by_date:
            price_by_date[p.date] = {}
        price_by_date[p.date][p.security_id] = float(p.close)

    # If regime filter is specified, filter dates by regime
    if regime:
        regime_result = await db.execute(
            select(MarketRegimeState)
            .where(MarketRegimeState.date >= start_date)
            .where(MarketRegimeState.regime == regime)
        )
        regime_dates = {rs.date for rs in regime_result.scalars().all()}
        price_by_date = {d: p for d, p in price_by_date.items() if d in regime_dates}

    # Calculate returns for each security
    dates = sorted(price_by_date.keys())
    returns_by_security = {sec_id: [] for sec_id in security_ids}

    for i in range(1, len(dates)):
        prev_date = dates[i - 1]
        curr_date = dates[i]
        for sec_id in security_ids:
            prev_price = price_by_date[prev_date].get(sec_id)
            curr_price = price_by_date[curr_date].get(sec_id)
            if prev_price and curr_price and prev_price > 0:
                ret = (curr_price - prev_price) / prev_price
                returns_by_security[sec_id].append(ret)
            else:
                returns_by_security[sec_id].append(np.nan)

    # Build returns matrix (securities as columns)
    ordered_symbols = [symbol_map[sec_id] for sec_id in security_ids]
    returns_matrix = np.array([returns_by_security[sec_id] for sec_id in security_ids])

    # Calculate correlation matrix
    if returns_matrix.shape[1] > 10:
        # Use pandas-style correlation with nan handling
        corr_matrix = np.corrcoef(returns_matrix)
        # Replace NaN with 0
        corr_matrix = np.nan_to_num(corr_matrix, nan=0.0)
    else:
        # Not enough data, return identity matrix
        corr_matrix = np.eye(len(security_ids))

    # Convert to list of lists with Decimal
    matrix = [
        [Decimal(str(round(corr_matrix[i][j], 4))) for j in range(len(security_ids))]
        for i in range(len(security_ids))
    ]

    return CorrelationMatrix(
        symbols=ordered_symbols,
        matrix=matrix,
        regime=regime,
        as_of_date=date.today(),
    )


@router.get("/correlation/{portfolio_id}", response_model=CorrelationMatrix)
async def get_portfolio_correlation(
    portfolio_id: str,
    lookback_days: int = Query(default=252, ge=20, le=1260),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get correlation matrix for portfolio holdings.

    Calculates correlation between all holdings in the portfolio.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Get portfolio holdings with security info
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    holdings = holdings_result.all()

    if len(holdings) < 2:
        # Need at least 2 securities for correlation
        symbols = [sec.symbol for _, sec in holdings] if holdings else []
        matrix = [[Decimal("1")]] if len(symbols) == 1 else []
        return CorrelationMatrix(
            symbols=symbols,
            matrix=matrix,
            regime=None,
            as_of_date=date.today(),
        )

    security_ids = [sec.id for _, sec in holdings]
    symbol_map = {sec.id: sec.symbol for _, sec in holdings}

    # Fetch price history
    start_date = date.today() - timedelta(days=lookback_days + 10)
    prices_result = await db.execute(
        select(Price)
        .where(Price.security_id.in_(security_ids))
        .where(Price.date >= start_date)
        .order_by(Price.date)
    )
    all_prices = prices_result.scalars().all()

    # Build price matrix by date and security
    price_by_date = {}
    for p in all_prices:
        if p.date not in price_by_date:
            price_by_date[p.date] = {}
        price_by_date[p.date][p.security_id] = float(p.close)

    # Calculate returns for each security
    dates = sorted(price_by_date.keys())
    returns_by_security = {sec_id: [] for sec_id in security_ids}

    for i in range(1, len(dates)):
        prev_date = dates[i - 1]
        curr_date = dates[i]
        for sec_id in security_ids:
            prev_price = price_by_date[prev_date].get(sec_id)
            curr_price = price_by_date[curr_date].get(sec_id)
            if prev_price and curr_price and prev_price > 0:
                ret = (curr_price - prev_price) / prev_price
                returns_by_security[sec_id].append(ret)
            else:
                returns_by_security[sec_id].append(np.nan)

    # Build returns matrix (securities as columns)
    ordered_symbols = [symbol_map[sec_id] for sec_id in security_ids]
    returns_matrix = np.array([returns_by_security[sec_id] for sec_id in security_ids])

    # Calculate correlation matrix
    if returns_matrix.shape[1] > 10:
        corr_matrix = np.corrcoef(returns_matrix)
        corr_matrix = np.nan_to_num(corr_matrix, nan=0.0)
    else:
        # Not enough data, return identity matrix
        corr_matrix = np.eye(len(security_ids))

    # Convert to list of lists with Decimal
    matrix = [
        [Decimal(str(round(corr_matrix[i][j], 4))) for j in range(len(security_ids))]
        for i in range(len(security_ids))
    ]

    return CorrelationMatrix(
        symbols=ordered_symbols,
        matrix=matrix,
        regime=None,
        as_of_date=date.today(),
    )


@router.get("/vix")
async def get_india_vix(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get India VIX historical data.
    """
    # Default to last 30 days
    if not end_date:
        end_date = date.today()
    if not start_date:
        start_date = end_date - timedelta(days=30)

    # Try to fetch VIX security (symbol: INDIAVIX or ^INDIAVIX)
    vix_result = await db.execute(
        select(Security).where(Security.symbol.in_(["INDIAVIX", "^INDIAVIX", "INDIA VIX"]))
    )
    vix_security = vix_result.scalar_one_or_none()

    history = []
    current_vix = 15.5  # Default
    percentile_1y = 45  # Default

    if vix_security:
        # Fetch VIX price history
        prices_result = await db.execute(
            select(Price)
            .where(Price.security_id == vix_security.id)
            .where(Price.date >= start_date)
            .where(Price.date <= end_date)
            .order_by(Price.date.desc())
        )
        prices = prices_result.scalars().all()

        if prices:
            current_vix = float(prices[0].close)
            history = [
                {
                    "date": p.date.isoformat(),
                    "value": float(p.close),
                    "change": float(p.close - p.open) if p.open else 0,
                }
                for p in reversed(prices)
            ]

            # Calculate 1Y percentile
            prices_1y_result = await db.execute(
                select(Price.close)
                .where(Price.security_id == vix_security.id)
                .where(Price.date >= date.today() - timedelta(days=365))
            )
            vix_1y = [float(p[0]) for p in prices_1y_result.fetchall()]
            if vix_1y:
                percentile_1y = int(sum(1 for v in vix_1y if v <= current_vix) / len(vix_1y) * 100)

    return {
        "current": round(current_vix, 2),
        "percentile_1y": percentile_1y,
        "high_52w": max([h["value"] for h in history], default=current_vix),
        "low_52w": min([h["value"] for h in history], default=current_vix),
        "history": history,
    }


@router.get("/fii-dii")
async def get_fii_dii_flows(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get FII/DII flow data.

    Returns Foreign Institutional Investor and Domestic Institutional Investor
    net flows in Indian equity markets.
    """
    # Default to last 30 days
    if not end_date:
        end_date = date.today()
    if not start_date:
        start_date = end_date - timedelta(days=30)

    # Query FII/DII flow data
    flows_result = await db.execute(
        select(FIIDIIFlow)
        .where(FIIDIIFlow.date >= start_date)
        .where(FIIDIIFlow.date <= end_date)
        .order_by(FIIDIIFlow.date.desc())
    )
    flows = flows_result.scalars().all()

    # Calculate today's values (most recent)
    fii_net_today = 0.0
    dii_net_today = 0.0
    if flows:
        latest = flows[0]
        fii_net_today = float(latest.fii_net or 0)
        dii_net_today = float(latest.dii_net or 0)

    # Calculate MTD values
    month_start = date.today().replace(day=1)
    mtd_flows = [f for f in flows if f.date >= month_start]
    fii_net_mtd = sum(float(f.fii_net or 0) for f in mtd_flows)
    dii_net_mtd = sum(float(f.dii_net or 0) for f in mtd_flows)

    # Calculate YTD values
    year_start = date.today().replace(month=1, day=1)
    ytd_result = await db.execute(
        select(
            func.sum(FIIDIIFlow.fii_net).label("fii_ytd"),
            func.sum(FIIDIIFlow.dii_net).label("dii_ytd"),
        ).where(FIIDIIFlow.date >= year_start)
    )
    ytd_row = ytd_result.fetchone()
    fii_net_ytd = float(ytd_row.fii_ytd or 0) if ytd_row else 0
    dii_net_ytd = float(ytd_row.dii_ytd or 0) if ytd_row else 0

    # Build history
    history = [
        {
            "date": f.date.isoformat(),
            "fii_net": float(f.fii_net or 0),
            "dii_net": float(f.dii_net or 0),
            "fii_buy": float(f.fii_buy or 0),
            "fii_sell": float(f.fii_sell or 0),
            "dii_buy": float(f.dii_buy or 0),
            "dii_sell": float(f.dii_sell or 0),
        }
        for f in reversed(flows)
    ]

    return {
        "fii_net_today": round(fii_net_today, 2),
        "dii_net_today": round(dii_net_today, 2),
        "fii_net_mtd": round(fii_net_mtd, 2),
        "dii_net_mtd": round(dii_net_mtd, 2),
        "fii_net_ytd": round(fii_net_ytd, 2),
        "dii_net_ytd": round(dii_net_ytd, 2),
        "currency": "INR Crores",
        "history": history,
    }


# ============================================================================
# Mobile Compatibility Endpoints
# ============================================================================
# These endpoints provide aliases for Android app compatibility.
# Android calls: GET risk/metrics/{portfolioId}
# Backend has:   GET risk/portfolio/{portfolio_id}/risk


@router.get("/metrics/{portfolio_id}", response_model=MobileRiskMetricsResponse)
async def get_risk_metrics_mobile(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get portfolio risk metrics (mobile-compatible format).

    This is an alias endpoint for Android app compatibility.
    Maps backend field names to Android expected format.
    """
    # Reuse the existing get_portfolio_risk logic
    risk_metrics = await get_portfolio_risk(portfolio_id, db, current_user)

    # Calculate Sharpe ratio: (portfolio_return - risk_free_rate) / volatility
    # against the one configured rate - see vriddhi.config.IndianMarketSettings
    risk_free_rate = Decimal(str(get_settings().market.risk_free_rate))
    volatility = risk_metrics.volatility_1y

    # Estimate annualized return from drawdown recovery (simplified)
    # In production, would use actual portfolio returns
    estimated_return = Decimal("0.12")  # Default 12% assumption

    if volatility > 0:
        sharpe_ratio = (estimated_return - risk_free_rate) / volatility
        sharpe_ratio = max(Decimal("-3.0"), min(Decimal("3.0"), sharpe_ratio))
    else:
        sharpe_ratio = Decimal("0.0")

    return MobileRiskMetricsResponse(
        portfolio_id=portfolio_id,
        var_95=risk_metrics.var_95_1d,
        cvar_95=risk_metrics.cvar_95_1d,
        volatility=risk_metrics.volatility_1y,
        beta=risk_metrics.beta_nifty,
        sharpe_ratio=Decimal(str(round(sharpe_ratio, 4))),
        max_drawdown=risk_metrics.max_drawdown_1y,
    )


@router.get("/factors/{portfolio_id}", response_model=MobileFactorExposuresResponse)
async def get_factor_exposures_mobile(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get portfolio factor exposures (mobile-compatible format).

    This is an alias endpoint for Android app compatibility.
    Returns exposures as a dict (factor_name -> beta) instead of a list.
    """
    # Reuse the existing get_factor_exposures logic
    factor_exposures = await get_factor_exposures(portfolio_id, db, current_user)

    # Convert list of FactorExposure objects to dict
    exposures_dict = {fe.factor_name: fe.beta for fe in factor_exposures.exposures}

    return MobileFactorExposuresResponse(
        portfolio_id=portfolio_id,
        exposures=exposures_dict,
    )
