"""
Portfolio Optimization Worker.

Celery tasks for:
- Portfolio optimization (MPS, mean-variance, etc.)
- Backtesting
- Regime detection refresh
"""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import numpy as np
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

from vriddhi.config import get_settings
from vriddhi.data.models import Holding, OptimizationRun, Portfolio, Price, TaxLot
from vriddhi.services.in_app_notifications import notify_optimization_finished
from vriddhi.tax import rules
from vriddhi.tax.types import SecurityTaxCategory
from vriddhi.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)
settings = get_settings()

# Annualisation factor and the risk-free rate, configured in one place.
# See vriddhi.config.IndianMarketSettings.
TRADING_DAYS = settings.market.trading_days_per_year
RISK_FREE_RATE = settings.market.risk_free_rate


def get_db_session():
    """Create a database session for worker tasks."""
    engine = create_async_engine(settings.database.async_url)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@celery_app.task(
    bind=True,
    name="vriddhi.workers.optimization.run_optimization",
    max_retries=2,
    default_retry_delay=30,
    soft_time_limit=1800,  # 30 minutes soft limit for DMRG optimization
    time_limit=1860,  # 31 minutes hard limit
)
def run_optimization(
    self,
    job_id: str,
    portfolio_id: str,
    user_id: str,
    method: str = "mean_variance",
    risk_aversion: float = 2.0,
    tax_aware: bool = False,
    regime_aware: bool = False,
    constraints: dict = None,
    mps_params: dict = None,
):
    """
    Run portfolio optimization.

    Args:
        job_id: Unique job identifier
        portfolio_id: Portfolio to optimize
        user_id: User ID for authorization
        method: Optimization method (mps, mean_variance, etc.)
        risk_aversion: Risk aversion parameter
        tax_aware: Whether to consider tax impact when rebalancing
        regime_aware: Whether to adjust parameters based on market regime
        constraints: Optimization constraints
        mps_params: MPS-specific parameters
    """
    import asyncio

    async def _run():
        session_factory = get_db_session()
        async with session_factory() as db:
            try:
                # Update job status to running
                await _update_job_status(db, job_id, "running", progress=5)

                # Fetch portfolio and holdings
                portfolio = await _fetch_portfolio(db, portfolio_id, user_id)
                if not portfolio:
                    raise ValueError("Portfolio not found")

                holdings = await _fetch_holdings(db, portfolio_id)
                if not holdings:
                    raise ValueError("No holdings in portfolio")

                await _update_job_status(db, job_id, "running", progress=10)

                # Fetch historical prices
                symbols = [h.symbol for h in holdings]
                security_ids = [h.security_id for h in holdings]
                # Build security_id to symbol mapping
                security_id_to_symbol = {str(h.security_id): h.symbol for h in holdings}
                prices = await _fetch_prices(db, security_ids, lookback_days=252)

                await _update_job_status(db, job_id, "running", progress=20)

                # Calculate returns - this will raise InsufficientDataError if data is missing
                try:
                    returns = _calculate_returns(prices, symbols, security_id_to_symbol)
                except InsufficientDataError as e:
                    logger.error(
                        "insufficient_data_for_optimization",
                        job_id=job_id,
                        portfolio_id=portfolio_id,
                        error=str(e),
                    )
                    await _update_job_status(
                        db,
                        job_id,
                        "failed",
                        error=f"Insufficient market data: {str(e)}",
                    )
                    raise

                # Apply constraints
                constraints_obj = _build_constraints(constraints or {}, len(symbols))

                # One shrunk covariance for the whole run: the solver that
                # picks the weights and the metrics that report them must be
                # looking at the same risk model.
                cov_matrix = _covariance(returns)

                # Detect market regime if regime-aware optimization is enabled
                regime_data = None
                effective_risk_aversion = risk_aversion
                if regime_aware:
                    regime_data = _detect_regime(returns, symbols)
                    if regime_data:
                        effective_risk_aversion = _adjust_risk_aversion_for_regime(
                            risk_aversion, regime_data["regime"]
                        )
                        constraints_obj = _adjust_constraints_for_regime(
                            constraints_obj, regime_data["regime"]
                        )
                        # The regime tilt lowers the cap for diversification,
                        # but it must not push it below 1/n: capping every
                        # asset below equal weight leaves no portfolio that
                        # sums to 1, which showed up as weights totalling 0.85
                        # and as an infeasible-constraint failure for MPS.
                        equal_weight = 1.0 / max(len(symbols), 1)
                        if constraints_obj.get("max_weight", 1.0) < equal_weight:
                            logger.info(
                                "regime_max_weight_floored",
                                regime=regime_data["regime"],
                                floored_to=equal_weight,
                            )
                            constraints_obj["max_weight"] = equal_weight
                        logger.info(
                            "regime_detected",
                            regime=regime_data["regime"],
                            risk_level=regime_data["risk_level"],
                            original_risk_aversion=risk_aversion,
                            adjusted_risk_aversion=effective_risk_aversion,
                        )

                # Fetch tax lots if tax-aware optimization is enabled
                tax_lots = []
                tax_data = None
                if tax_aware:
                    tax_lots = await _fetch_tax_lots(db, portfolio_id)
                    logger.info(
                        "tax_lots_fetched",
                        portfolio_id=portfolio_id,
                        num_lots=len(tax_lots),
                    )

                await _update_job_status(db, job_id, "running", progress=30)

                # Calculate current weights for tax impact calculation
                total_value = sum(float(h.current_price * h.quantity) for h in holdings)
                current_weights = np.array(
                    [float(h.current_price * h.quantity) / total_value for h in holdings]
                )

                # Run optimization based on method
                if method == "mps":
                    result = await _run_mps_optimization(
                        returns,
                        symbols,
                        effective_risk_aversion,
                        constraints_obj,
                        mps_params or {},
                        lambda p: asyncio.create_task(
                            _update_job_status(db, job_id, "running", progress=30 + int(p * 50))
                        ),
                        tax_aware=tax_aware,
                        tax_lots=tax_lots,
                        holdings=holdings,
                        current_weights=current_weights,
                        total_value=total_value,
                    )
                elif method == "mean_variance":
                    result = _run_mean_variance_optimization(
                        returns,
                        symbols,
                        effective_risk_aversion,
                        constraints_obj,
                        tax_aware=tax_aware,
                        tax_lots=tax_lots,
                        holdings=holdings,
                        current_weights=current_weights,
                        total_value=total_value,
                        cov_matrix=cov_matrix,
                    )
                elif method == "risk_parity":
                    result = _run_risk_parity_optimization(
                        returns, symbols, constraints_obj, cov_matrix=cov_matrix
                    )
                elif method == "min_variance":
                    result = _run_min_variance_optimization(
                        returns, symbols, constraints_obj, cov_matrix=cov_matrix
                    )
                else:
                    raise ValueError(f"Unknown optimization method: {method}")

                # Add regime data to result if regime-aware
                if regime_aware and regime_data:
                    result["regime_info"] = regime_data

                # Calculate tax impact of the final recommended weights
                if tax_aware and tax_lots:
                    tax_data = _calculate_tax_impact(
                        holdings,
                        tax_lots,
                        current_weights,
                        result["weights"],
                        total_value,
                        symbols,
                    )
                    result["tax_impact"] = tax_data

                await _update_job_status(db, job_id, "running", progress=85)

                # Calculate metrics
                metrics = _calculate_metrics(
                    returns,
                    result["weights"],
                    symbols,
                    holdings,
                    cov_matrix=cov_matrix,
                )

                # Store results
                result_data = {
                    "weights": {
                        s: float(w) for s, w in zip(symbols, result["weights"], strict=False)
                    },
                    # What the portfolio actually looked like when this ran. The
                    # result endpoint used to hardcode a current weight of 0 and
                    # a 10,00,000 portfolio, so every run recommended buying the
                    # full target of something you already held.
                    "current_weights": {
                        s: float(w) for s, w in zip(symbols, current_weights, strict=False)
                    },
                    "portfolio_value": float(total_value),
                    "current_metrics": metrics["current"],
                    "optimized_metrics": metrics["optimized"],
                    "comparison": metrics["comparison"],
                    "convergence_info": result.get("convergence_info"),
                    "tax_impact": result.get("tax_impact"),
                    "tax_aware": tax_aware,
                    "regime_info": result.get("regime_info"),
                    "regime_aware": regime_aware,
                    "effective_risk_aversion": effective_risk_aversion,
                }

                await _update_job_status(
                    db,
                    job_id,
                    "completed",
                    progress=100,
                    result=result_data,
                )

                logger.info(
                    "optimization_completed",
                    job_id=job_id,
                    portfolio_id=portfolio_id,
                    method=method,
                )

                return result_data

            except Exception as e:
                logger.error(
                    "optimization_failed",
                    job_id=job_id,
                    error=str(e),
                    exc_info=True,
                )
                await _update_job_status(
                    db,
                    job_id,
                    "failed",
                    error=str(e),
                )
                raise

    return asyncio.run(_run())


async def _update_job_status(
    db: AsyncSession,
    job_id: str,
    status: str,
    progress: int = 0,
    result: dict = None,
    error: str = None,
):
    """
    Update optimization job status with proper locking.

    Uses SELECT FOR UPDATE to prevent race conditions when multiple
    workers might update the same job.
    """
    from sqlalchemy import select

    try:
        # Use FOR UPDATE to acquire row-level lock
        stmt = (
            select(OptimizationRun)
            .where(OptimizationRun.id == job_id)
            .with_for_update(nowait=False)
        )

        result_set = await db.execute(stmt)
        job = result_set.scalar_one_or_none()

        if job:
            # Check for state transition validity
            valid_transitions = {
                "pending": ["running", "failed", "cancelled"],
                "running": ["completed", "failed", "cancelled"],
                "completed": [],  # Terminal state
                "failed": [],  # Terminal state
                "cancelled": [],  # Terminal state
            }

            current_status = job.status
            if status not in valid_transitions.get(current_status, [status]):
                logger.warning(
                    "Invalid job status transition",
                    job_id=job_id,
                    current=current_status,
                    requested=status,
                )
                # Allow the transition but log warning
                if current_status in ("completed", "failed", "cancelled"):
                    # Don't update terminal states. Without "cancelled" here a
                    # worker that kept running could resurrect a cancelled job.
                    return

            job.status = status
            job.progress = progress
            # Always update started_at when transitioning to running to fix timezone issues
            if status == "running" and current_status == "pending":
                job.started_at = datetime.now(tz=UTC)
            if status in ("completed", "failed"):
                job.completed_at = datetime.now(tz=UTC)
                if job.started_at:
                    # Ensure both datetimes are timezone-aware for subtraction
                    started = (
                        job.started_at
                        if job.started_at.tzinfo
                        else job.started_at.replace(tzinfo=UTC)
                    )
                    job.duration_seconds = Decimal(
                        str((job.completed_at - started).total_seconds())
                    )
            if result:
                job.result = json.dumps(result)
                # Also update individual columns for API compatibility
                # Truthiness, not key presence: these keys exist with null
                # values for methods that do not produce them, and `in` let a
                # None through into .get().
                if result.get("optimized_metrics"):
                    metrics = result["optimized_metrics"]
                    job.expected_return = Decimal(str(metrics.get("expected_return", 0)))
                    job.expected_volatility = Decimal(str(metrics.get("volatility", 0)))
                    job.sharpe_ratio = Decimal(str(metrics.get("sharpe_ratio", 0)))
                    job.cvar_95 = (
                        Decimal(str(metrics.get("cvar_95", 0))) if metrics.get("cvar_95") else None
                    )
                if result.get("weights"):
                    job.recommended_weights = result["weights"]
                if result.get("convergence_info"):
                    conv = result["convergence_info"]
                    job.convergence_achieved = conv.get("converged", False)
                    if "sweeps" in conv:
                        job.num_sweeps = conv["sweeps"]
                if "tax_impact" in result and result["tax_impact"]:
                    tax = result["tax_impact"]
                    job.estimated_tax_cost = (
                        Decimal(str(tax.get("total_tax", 0))) if tax.get("total_tax") else None
                    )
            if error:
                job.error = error

            if status in ("completed", "failed"):
                await _notify_job_finished(db, job, error)

            await db.commit()
        else:
            logger.warning("Job not found for status update", job_id=job_id)

    except Exception as e:
        logger.error(
            "Failed to update job status",
            job_id=job_id,
            status=status,
            error=str(e),
        )
        await db.rollback()
        raise


async def _notify_job_finished(db: AsyncSession, job, error: str | None) -> None:
    """
    Leave an in-app notification so the user finds the result when they return.

    A run can take minutes, by which time the user has usually navigated away.
    Never let a missing notification fail the job it is reporting on.
    """
    try:
        portfolio = (
            await db.execute(select(Portfolio).where(Portfolio.id == job.portfolio_id))
        ).scalar_one_or_none()
        if portfolio is None:
            return

        await notify_optimization_finished(
            db,
            user_id=portfolio.user_id,
            job_id=job.id,
            portfolio_name=portfolio.name,
            succeeded=job.status == "completed",
            error=error,
        )
    except Exception as exc:  # noqa: BLE001 - notification is best effort
        # Still best effort - a missing notification must not fail the run that
        # produced the result - but logged as an error with a traceback. As a
        # lazy import inside this try, a circular import silently swallowed
        # every notification and only left a warning nobody read.
        logger.error(
            "optimization_notification_failed",
            job_id=str(getattr(job, "id", "")),
            error=str(exc),
            exc_info=True,
        )


async def _fetch_portfolio(db: AsyncSession, portfolio_id: str, user_id: str):
    """Fetch portfolio by ID."""
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


class HoldingWithPrice:
    """Wrapper for Holding with symbol and current_price attributes."""

    def __init__(self, holding: Holding, current_price: Decimal):
        self._holding = holding
        self.current_price = current_price
        self.symbol = holding.security.symbol if holding.security else None
        self.quantity = holding.quantity
        self.average_cost = holding.average_cost
        self.security_id = holding.security_id
        self.portfolio_id = holding.portfolio_id
        self.id = holding.id

    def __getattr__(self, name):
        return getattr(self._holding, name)


async def _fetch_holdings(db: AsyncSession, portfolio_id: str):
    """Fetch holdings for portfolio with security relationship and current prices."""
    # Fetch holdings with security eagerly loaded
    result = await db.execute(
        select(Holding)
        .where(Holding.portfolio_id == portfolio_id)
        .options(selectinload(Holding.security))
    )
    holdings = result.scalars().all()

    if not holdings:
        return []

    # Get unique security IDs and fetch their latest prices
    security_ids = [h.security_id for h in holdings]

    # Fetch latest price for each security_id
    prices_result = await db.execute(
        select(Price).where(Price.security_id.in_(security_ids)).order_by(Price.date.desc())
    )
    all_prices = prices_result.scalars().all()

    # Build security_id -> latest price mapping
    security_to_price = {}
    for price in all_prices:
        if price.security_id not in security_to_price:
            security_to_price[price.security_id] = price.close

    # Create wrapped holdings with current prices
    wrapped_holdings = []
    for holding in holdings:
        if holding.security:
            current_price = security_to_price.get(holding.security_id, holding.average_cost)
            wrapped_holdings.append(HoldingWithPrice(holding, current_price))

    return wrapped_holdings


async def _fetch_prices(db: AsyncSession, security_ids: list, lookback_days: int = TRADING_DAYS):
    """
    Fetch historical prices for security IDs.

    lookback_days counts *trading* days. The window asked for 252 calendar
    days, which on the NSE calendar is about 173 sessions - a third less
    history than intended - so widen the query and let _calculate_returns
    trim to the last `lookback_days` rows.
    """
    calendar_span = int(lookback_days * 365 / TRADING_DAYS) + 10
    start_date = date.today() - timedelta(days=calendar_span)
    result = await db.execute(
        select(Price)
        .where(
            Price.security_id.in_(security_ids),
            Price.date >= start_date,
            Price.is_trading_day.is_(True),
        )
        .order_by(Price.date)
    )
    return result.scalars().all()


async def _fetch_tax_lots(db: AsyncSession, portfolio_id: str) -> list:
    """Fetch open tax lots for portfolio."""
    result = await db.execute(
        select(TaxLot).where(
            TaxLot.portfolio_id == portfolio_id,
            # .is_(False), not `not`: Python's `not` on a column evaluates
            # eagerly to False and SQLAlchemy renders the whole clause as
            # WHERE false, so tax-aware runs silently saw zero lots.
            TaxLot.is_closed.is_(False),
        )
    )
    return result.scalars().all()


def _calculate_tax_impact(
    holdings: list,
    tax_lots: list,
    current_weights: np.ndarray,
    target_weights: np.ndarray,
    total_value: float,
    symbols: list[str],
) -> dict:
    """
    Calculate tax impact of rebalancing from current to target weights.

    Uses India tax rates:
    - STCG (< 12 months): 15%
    - LTCG (>= 12 months): 10% above Rs 1.25 lakh exemption

    Args:
        holdings: Current holdings
        tax_lots: Tax lots for the portfolio
        current_weights: Current portfolio weights
        target_weights: Target portfolio weights
        total_value: Total portfolio value
        symbols: List of symbols in order

    Returns:
        Dictionary with:
        - tax_cost: Total estimated tax from rebalancing
        - stcg_tax: Tax from short-term gains
        - ltcg_tax: Tax from long-term gains
        - per_symbol: Per-symbol tax breakdown
    """
    # Rates resolve by date of transfer; these estimates assume a sale today.
    _today = date.today()
    STCG_RATE = float(rules.equity_stcg_rate(_today))
    LTCG_RATE = float(rules.equity_ltcg_rate(_today))
    LTCG_EXEMPTION = float(rules.equity_ltcg_exemption(_today))
    LTCG_HOLDING_MONTHS = rules.required_holding_months(
        SecurityTaxCategory.LISTED_EQUITY, rules.resolve_regime(_today)
    )

    # Build mapping from symbol to holdings and tax lots
    symbol_to_holding = {h.symbol: h for h in holdings}
    symbol_to_lots = {}
    for lot in tax_lots:
        # Get symbol from security relationship or from holding
        lot_symbol = None
        for h in holdings:
            if str(h.security_id) == str(lot.security_id):
                lot_symbol = h.symbol
                break
        if lot_symbol:
            if lot_symbol not in symbol_to_lots:
                symbol_to_lots[lot_symbol] = []
            symbol_to_lots[lot_symbol].append(lot)

    total_stcg_gains = Decimal("0")
    total_ltcg_gains = Decimal("0")
    per_symbol_tax = {}

    today = date.today()

    for i, symbol in enumerate(symbols):
        weight_change = target_weights[i] - current_weights[i]

        # Only calculate tax for sales (weight decrease)
        if weight_change >= 0:
            per_symbol_tax[symbol] = {
                "action": "buy" if weight_change > 0 else "hold",
                "weight_change": float(weight_change),
                "tax": 0.0,
                "stcg_tax": 0.0,
                "ltcg_tax": 0.0,
            }
            continue

        # Calculate value to sell
        sell_value = Decimal(str(abs(weight_change) * total_value))

        holding = symbol_to_holding.get(symbol)
        if not holding:
            per_symbol_tax[symbol] = {
                "action": "sell",
                "weight_change": float(weight_change),
                "tax": 0.0,
                "stcg_tax": 0.0,
                "ltcg_tax": 0.0,
            }
            continue

        current_price = Decimal(str(holding.current_price))
        lots = symbol_to_lots.get(symbol, [])

        if not lots:
            # No tax lot data - assume no tax (conservative for optimization)
            per_symbol_tax[symbol] = {
                "action": "sell",
                "weight_change": float(weight_change),
                "tax": 0.0,
                "stcg_tax": 0.0,
                "ltcg_tax": 0.0,
                "note": "no_tax_lots",
            }
            continue

        # Sort lots by acquisition date (FIFO)
        lots = sorted(lots, key=lambda x: x.purchase_date)

        symbol_stcg = Decimal("0")
        symbol_ltcg = Decimal("0")
        remaining_sell = sell_value

        for lot in lots:
            if remaining_sell <= 0:
                break

            lot_value = lot.remaining_quantity * current_price
            sell_from_lot = min(remaining_sell, lot_value)

            if sell_from_lot <= 0:
                continue

            # Calculate gain
            quantity_sold = sell_from_lot / current_price
            cost_basis = quantity_sold * lot.cost_per_unit

            # Apply grandfathering if applicable
            effective_cost = cost_basis
            if lot.fmv_grandfathering is not None:
                # Grandfathered cost = max(actual cost, FMV) capped at sale price
                grandfathered_per_share = max(lot.cost_per_unit, lot.fmv_grandfathering)
                if grandfathered_per_share > current_price:
                    grandfathered_per_share = current_price
                effective_cost = quantity_sold * grandfathered_per_share

            gain = sell_from_lot - effective_cost

            if gain > 0:
                # Check holding period
                from dateutil.relativedelta import relativedelta

                ltcg_date = lot.purchase_date + relativedelta(months=LTCG_HOLDING_MONTHS)

                if today >= ltcg_date:
                    total_ltcg_gains += gain
                    symbol_ltcg += gain
                else:
                    total_stcg_gains += gain
                    symbol_stcg += gain

            remaining_sell -= sell_from_lot

        # Calculate tax for this symbol
        stcg_tax = float(symbol_stcg) * STCG_RATE
        ltcg_tax = float(symbol_ltcg) * LTCG_RATE

        per_symbol_tax[symbol] = {
            "action": "sell",
            "weight_change": float(weight_change),
            "stcg_gains": float(symbol_stcg),
            "ltcg_gains": float(symbol_ltcg),
            "stcg_tax": stcg_tax,
            "ltcg_tax": ltcg_tax,
            "tax": stcg_tax + ltcg_tax,
        }

    # Calculate total tax with LTCG exemption applied at portfolio level
    total_stcg_tax = float(total_stcg_gains) * STCG_RATE

    # LTCG exemption applies to total LTCG gains
    taxable_ltcg = max(0, float(total_ltcg_gains) - LTCG_EXEMPTION)
    total_ltcg_tax = taxable_ltcg * LTCG_RATE

    total_tax = total_stcg_tax + total_ltcg_tax

    logger.info(
        "tax_impact_calculated",
        total_stcg_gains=float(total_stcg_gains),
        total_ltcg_gains=float(total_ltcg_gains),
        stcg_tax=total_stcg_tax,
        ltcg_tax=total_ltcg_tax,
        total_tax=total_tax,
    )

    return {
        "tax_cost": total_tax,
        "stcg_gains": float(total_stcg_gains),
        "ltcg_gains": float(total_ltcg_gains),
        "stcg_tax": total_stcg_tax,
        "ltcg_tax": total_ltcg_tax,
        "ltcg_exemption_used": min(float(total_ltcg_gains), LTCG_EXEMPTION),
        "per_symbol": per_symbol_tax,
    }


def _detect_regime(returns: np.ndarray, symbols: list[str]) -> dict | None:
    """
    Detect current market regime from return data.

    Uses rule-based approach based on recent volatility and returns.
    Falls back gracefully if insufficient data.

    Args:
        returns: Historical returns array (n_days, n_assets)
        symbols: List of symbols

    Returns:
        Dict with regime info or None if detection fails
    """
    try:
        from vriddhi.risk.regime_detector import RegimeDetector, RegimeFeatures

        n_days = returns.shape[0]
        if n_days < 60:
            logger.warning("Insufficient data for regime detection", n_days=n_days)
            return None

        # Calculate portfolio-level metrics for regime detection
        # Use equal-weighted portfolio as proxy for market
        portfolio_returns = np.mean(returns, axis=1)

        # Calculate features from available data
        vol_20d = float(np.std(portfolio_returns[-20:]) * np.sqrt(252))
        ret_20d = float(np.sum(portfolio_returns[-20:]))
        ret_60d = float(np.sum(portfolio_returns[-60:]))

        # Estimate VIX-like measure from realized volatility
        # Scale: typical India VIX is around 15-25
        estimated_vix = vol_20d * 100  # Rough scaling

        # VIX percentile based on historical volatility
        all_20d_vols = []
        for i in range(20, n_days):
            all_20d_vols.append(np.std(portfolio_returns[i - 20 : i]))
        if all_20d_vols:
            current_vol = np.std(portfolio_returns[-20:])
            vix_percentile = float(
                np.sum(np.array(all_20d_vols) < current_vol) / len(all_20d_vols) * 100
            )
        else:
            vix_percentile = 50.0

        # Create features with available data
        # Missing data (FII/DII flows, etc.) use neutral defaults
        features = RegimeFeatures(
            nifty_volatility_20d=vol_20d,
            india_vix=estimated_vix,
            vix_percentile=vix_percentile,
            fii_flow_5d=0.0,  # Not available
            dii_flow_5d=0.0,  # Not available
            net_flow_5d=0.0,  # Not available
            advance_decline_ratio=1.0,  # Neutral
            percent_above_200dma=50.0,  # Neutral
            sector_dispersion=vol_20d,  # Use portfolio vol as proxy
            nifty_sp500_correlation=0.6,  # Historical average
            inr_usd_change_5d=0.0,  # Not available
            crude_change_5d=0.0,  # Not available
            nifty_return_20d=ret_20d,
            nifty_return_60d=ret_60d,
        )

        # Use detector with rule-based fallback (no fitted HMM)
        detector = RegimeDetector()
        prediction = detector.predict_regime(features)

        logger.info(
            "regime_prediction_complete",
            regime=prediction.regime.value,
            probability=prediction.probability,
            confidence=prediction.confidence,
            volatility_20d=vol_20d,
            return_20d=ret_20d,
        )

        return {
            "regime": prediction.regime.value,
            "regime_display": prediction.regime.display_name,
            "probability": prediction.probability,
            "confidence": prediction.confidence,
            "risk_level": prediction.regime.risk_level,
            "recommended_equity": prediction.regime.recommended_equity_allocation,
            "features": {
                "volatility_20d": vol_20d,
                "return_20d": ret_20d,
                "return_60d": ret_60d,
                "vix_percentile": vix_percentile,
            },
        }

    except Exception as e:
        logger.error("regime_detection_failed", error=str(e))
        return None


def _adjust_risk_aversion_for_regime(
    base_risk_aversion: float,
    regime: str,
) -> float:
    """
    Adjust risk aversion based on market regime.

    In volatile/bear regimes, increase risk aversion to be more defensive.
    In calm bull regimes, use the base risk aversion.

    Args:
        base_risk_aversion: User's base risk aversion
        regime: Detected market regime

    Returns:
        Adjusted risk aversion
    """
    # Risk aversion multipliers by regime
    # Higher multiplier = more conservative (penalize volatility more)
    REGIME_MULTIPLIERS = {
        "bull_low_vol": 0.8,  # Be slightly more aggressive
        "bull_high_vol": 1.2,  # More cautious
        "bear_low_vol": 1.3,  # Defensive
        "bear_high_vol": 1.5,  # Very defensive
        "crisis": 2.0,  # Maximum defensiveness
    }

    multiplier = REGIME_MULTIPLIERS.get(regime, 1.0)
    adjusted = base_risk_aversion * multiplier

    # Clamp to reasonable range
    adjusted = max(0.5, min(adjusted, 10.0))

    return adjusted


def _adjust_constraints_for_regime(
    constraints: dict,
    regime: str,
) -> dict:
    """
    Adjust optimization constraints based on market regime.

    In volatile regimes, reduce max_weight to enforce more diversification.
    In crisis, enforce higher minimum positions.

    Args:
        constraints: Base constraints dict
        regime: Detected market regime

    Returns:
        Adjusted constraints dict
    """
    adjusted = constraints.copy()

    # Adjust max_weight based on regime
    # More volatile regimes = lower max weight = more diversification
    MAX_WEIGHT_FACTORS = {
        "bull_low_vol": 1.0,  # No adjustment
        "bull_high_vol": 0.9,  # Slightly reduce concentration
        "bear_low_vol": 0.85,  # More diversification
        "bear_high_vol": 0.8,  # Significant diversification
        "crisis": 0.7,  # Maximum diversification
    }

    factor = MAX_WEIGHT_FACTORS.get(regime, 1.0)
    adjusted["max_weight"] = constraints.get("max_weight", 0.10) * factor

    # Adjust min_positions based on regime
    # More volatile regimes = higher minimum positions
    MIN_POSITIONS_ADDITIONS = {
        "bull_low_vol": 0,
        "bull_high_vol": 1,
        "bear_low_vol": 2,
        "bear_high_vol": 3,
        "crisis": 5,
    }

    addition = MIN_POSITIONS_ADDITIONS.get(regime, 0)
    adjusted["min_positions"] = constraints.get("min_positions", 5) + addition

    logger.info(
        "constraints_adjusted_for_regime",
        regime=regime,
        original_max_weight=constraints.get("max_weight"),
        adjusted_max_weight=adjusted["max_weight"],
        original_min_positions=constraints.get("min_positions"),
        adjusted_min_positions=adjusted["min_positions"],
    )

    return adjusted


class InsufficientDataError(ValueError):
    """Raised when there is insufficient price data for optimization."""

    pass


def _adjusted_close(price) -> float:
    """
    Split- and dividend-adjusted close.

    Raw close treats a corporate action as a real return: a 1:5 split reads as
    a -80% day, which poisons the mean and inflates the covariance for every
    stock that split during the window. Falls back to close only for price
    sources that carry no adjusted series.
    """
    adjusted = getattr(price, "adj_close", None)
    return float(adjusted if adjusted is not None else price.close)


def _calculate_returns(
    prices,
    symbols: list[str],
    security_id_to_symbol: dict = None,
    lookback_days: int = TRADING_DAYS,
) -> np.ndarray:
    """
    Calculate daily returns from prices.

    Args:
        prices: List of Price objects
        symbols: List of symbols to include
        security_id_to_symbol: Mapping from security_id to symbol (for prices without symbol attr)

    Returns:
        numpy array of shape (n_days, n_symbols) with daily returns

    Raises:
        InsufficientDataError: If price data is missing or insufficient
    """
    import pandas as pd

    MIN_TRADING_DAYS = 60  # Minimum days required for meaningful optimization

    # Build price DataFrame
    # Handle both old format (price.symbol) and new format (price.security_id)
    price_data = []
    for p in prices:
        symbol = getattr(p, "symbol", None)
        if not symbol and security_id_to_symbol:
            symbol = security_id_to_symbol.get(str(p.security_id))
        if symbol:
            price_data.append({"date": p.date, "symbol": symbol, "close": _adjusted_close(p)})

    df = pd.DataFrame(price_data)

    if df.empty:
        raise InsufficientDataError(
            f"No price data available for symbols: {symbols}. "
            "Cannot perform optimization without historical data."
        )

    pivot = df.pivot(index="date", columns="symbol", values="close")
    returns = pivot.pct_change().dropna()

    # _fetch_prices deliberately over-fetches calendar days to land at least
    # `lookback_days` sessions; keep the most recent ones.
    if lookback_days and len(returns) > lookback_days:
        returns = returns.iloc[-lookback_days:]

    # Check for missing symbols
    missing_symbols = [s for s in symbols if s not in returns.columns]
    if missing_symbols:
        raise InsufficientDataError(
            f"Missing price data for symbols: {missing_symbols}. "
            f"Available symbols: {list(returns.columns)}"
        )

    # Check for sufficient data
    if len(returns) < MIN_TRADING_DAYS:
        raise InsufficientDataError(
            f"Insufficient price data: only {len(returns)} days available, "
            f"minimum {MIN_TRADING_DAYS} required for reliable optimization."
        )

    # Check for data quality issues
    returns_subset = returns[symbols]

    # Check for excessive NaN values
    nan_pct = returns_subset.isna().sum().sum() / returns_subset.size
    if nan_pct > 0.1:  # More than 10% NaN
        raise InsufficientDataError(
            f"Too many missing values in price data ({nan_pct:.1%}). "
            "Please ensure continuous price history for all symbols."
        )

    # Fill remaining NaN with 0 (assumes no change on missing days)
    returns_subset = returns_subset.fillna(0)

    # Check for extreme values that might indicate data errors
    max_return = returns_subset.abs().max().max()
    if max_return > 0.5:  # 50% daily return is suspicious
        logger.warning(
            "Extreme daily returns detected in data",
            max_return=float(max_return),
            message="This may indicate data quality issues",
        )

    logger.info(
        "Returns calculated successfully",
        n_days=len(returns_subset),
        n_symbols=len(symbols),
    )

    return returns_subset.values


# SLSQP stops when the objective improves by less than ftol. On a daily
# covariance the objective is around 1e-8, i.e. already "converged" at the
# starting point, so the solvers below annualise first and ask for a tighter
# tolerance. Without this they returned their starting guess - equal weight -
# whatever the data said.
_SLSQP_OPTIONS = {"ftol": 1e-12, "maxiter": 1000}


def _covariance(returns: np.ndarray, *, shrink: bool = True) -> np.ndarray:
    """
    Annualised covariance, Ledoit-Wolf shrunk by default.

    The sample covariance of ~250 days over a portfolio of similar size is
    badly conditioned, and a minimum-variance solver will happily pour weight
    into whichever pair of assets the noise made look most hedged. Shrinking
    toward a scaled identity is the standard fix and risk/covariance.py
    already implements it; it was simply never wired up.

    shrink=False gives the raw sample estimate, which is what the closed-form
    unit tests check against.
    """
    if not shrink or returns.shape[0] <= returns.shape[1]:
        return np.cov(returns.T) * TRADING_DAYS

    from vriddhi.risk.covariance import CovarianceEstimator, ShrinkageMethod

    estimate = CovarianceEstimator(
        method=ShrinkageMethod.LEDOIT_WOLF,
        annualize=True,
        trading_days=TRADING_DAYS,
    ).estimate(returns)
    logger.info(
        "covariance_estimated",
        method=estimate.method.value,
        shrinkage=round(float(estimate.shrinkage_intensity), 4),
        condition_number=round(float(estimate.condition_number), 1),
    )
    return estimate.covariance


def _weight_bounds(constraints: dict, n_assets: int) -> tuple[float, float]:
    """
    Per-asset weight bounds, relaxed to something a portfolio can satisfy.

    A cap below 1/n leaves no set of weights that sums to 1, and a floor above
    1/n is equally impossible.
    """
    min_weight = float(constraints.get("min_weight", 0.0) or 0.0)
    max_weight = float(constraints.get("max_weight", 1.0) or 1.0)
    equal_weight = 1.0 / max(n_assets, 1)

    if max_weight < equal_weight:
        logger.warning(
            "max_weight_relaxed_for_feasibility", requested=max_weight, relaxed_to=equal_weight
        )
        max_weight = equal_weight
    if min_weight > equal_weight:
        logger.warning(
            "min_weight_relaxed_for_feasibility", requested=min_weight, relaxed_to=equal_weight
        )
        min_weight = equal_weight

    return min_weight, min(max_weight, 1.0)


def _build_constraints(constraints: dict, n_assets: int):
    """Build optimization constraints."""
    max_weight = constraints.get("max_weight", 0.10)
    if n_assets > 0 and max_weight * n_assets < 1.0:
        # A cap below 1/n leaves no feasible portfolio; the tightest feasible cap
        # is equal weight. Relax to it rather than fail the job.
        logger.warning(
            "max_weight_relaxed_for_feasibility",
            requested=max_weight,
            relaxed_to=1.0 / n_assets,
            n_assets=n_assets,
        )
        max_weight = 1.0 / n_assets
    return {
        "min_weight": constraints.get("min_weight", 0.0),
        "max_weight": max_weight,
        "min_positions": constraints.get("min_positions", 5),
        "max_positions": constraints.get("max_positions", n_assets),
    }


async def _run_mps_optimization(
    returns: np.ndarray,
    symbols: list[str],
    risk_aversion: float,
    constraints: dict,
    mps_params: dict,
    progress_callback,
    tax_aware: bool = False,
    tax_lots: list = None,
    holdings: list = None,
    current_weights: np.ndarray = None,
    total_value: float = 0,
):
    """
    Run MPS-based optimization with optional tax awareness.

    When tax_aware=True, the optimization considers the tax cost of selling
    positions and penalizes high-turnover solutions accordingly.
    """
    from vriddhi.core.dmrg_optimizer import DMRGOptimizer
    from vriddhi.core.mps import MatrixProductState

    n_assets = len(symbols)
    # Reduced defaults for faster computation (original: 32, 40, 10)
    # Increase these for more accurate results at the cost of longer computation time
    bond_dim = mps_params.get("bond_dimension", 16)
    physical_dim = mps_params.get("physical_dimension", 20)
    max_sweeps = mps_params.get("max_sweeps", 3)

    # Build MPS from returns
    mps = MatrixProductState(
        num_assets=n_assets,
        physical_dim=physical_dim,
        bond_dim=bond_dim,
    )
    mps.fit(returns)

    await progress_callback(0.2)

    # Create weight discretization for MPOs
    # Weight values should span 0 to max_weight
    max_weight = constraints.get("max_weight", 0.10)
    np.linspace(0, min(max_weight * 1.5, 1.0), physical_dim)

    # Build constraint configuration for DMRG optimizer
    from vriddhi.core.mpo import ConstraintConfig

    constraint_config = ConstraintConfig(
        max_single_stock=max_weight,
        min_stocks=constraints.get("min_positions", 5),
        long_only=True,
        budget_tolerance=0.01,
    )

    # Run DMRG optimization with constraint config (not MPOs)
    optimizer = DMRGOptimizer(
        mps=mps,
        constraints=constraint_config,
        risk_aversion=risk_aversion,
        risk_free_rate=RISK_FREE_RATE,
    )

    # Initial weights (equal weight)
    initial_weights = np.ones(n_assets) / n_assets

    result = optimizer.optimize(
        initial_weights=initial_weights,
        max_sweeps=max_sweeps,
    )

    await progress_callback(1.0)

    return {
        "weights": result.weights,
        "convergence_info": {
            "sweeps": result.num_sweeps,
            "final_energy": float(result.objective_value),
            "converged": result.convergence_achieved,
            "sharpe_ratio": float(result.sharpe_ratio),
            "expected_return": float(result.expected_return),
            "volatility": float(result.volatility),
        },
    }


def _run_mean_variance_optimization(
    returns: np.ndarray,
    symbols: list[str],
    risk_aversion: float,
    constraints: dict,
    tax_aware: bool = False,
    tax_lots: list = None,
    holdings: list = None,
    current_weights: np.ndarray = None,
    total_value: float = 0,
    cov_matrix: np.ndarray | None = None,
):
    """
    Run classic mean-variance optimization with optional tax awareness.

    When tax_aware=True, the objective includes a tax penalty for selling
    positions with embedded capital gains.
    """
    from scipy.optimize import minimize

    n_assets = len(symbols)
    mean_returns = np.mean(returns, axis=0)
    if cov_matrix is None:
        cov_matrix = _covariance(returns, shrink=False)

    # Annual expected return (for comparing with tax cost)
    annual_return_factor = TRADING_DAYS

    # Tax penalty coefficient - how much to penalize tax cost vs return
    # A value of 1.0 means 1 rupee of tax is equivalent to 1 rupee of lost return
    TAX_PENALTY = 1.0

    def objective(weights):
        port_return = np.dot(weights, mean_returns) * annual_return_factor
        port_var = np.dot(weights, np.dot(cov_matrix, weights))

        # Base mean-variance objective
        base_objective = -(port_return - risk_aversion * port_var)

        # Add tax penalty if tax-aware
        if tax_aware and tax_lots and holdings and current_weights is not None and total_value > 0:
            tax_impact = _calculate_tax_impact(
                holdings,
                tax_lots,
                current_weights,
                weights,
                total_value,
                symbols,
            )
            # Normalize tax cost as fraction of portfolio value
            tax_cost_fraction = tax_impact["tax_cost"] / total_value
            base_objective += TAX_PENALTY * tax_cost_fraction

        return base_objective

    # Constraints
    cons = [
        {"type": "eq", "fun": lambda w: np.sum(w) - 1},  # Budget
    ]

    # Bounds
    bounds = [(constraints["min_weight"], constraints["max_weight"])] * n_assets

    # Initial point - start from current weights if tax-aware (less turnover)
    if tax_aware and current_weights is not None:
        x0 = current_weights
    else:
        x0 = np.ones(n_assets) / n_assets

    # Optimize
    result = minimize(
        objective,
        x0=x0,
        method="SLSQP",
        bounds=bounds,
        constraints=cons,
        options={"maxiter": 200},
    )

    logger.info(
        "mean_variance_optimization_complete",
        tax_aware=tax_aware,
        converged=result.success,
        iterations=result.nit,
    )

    return {"weights": result.x}


def _run_risk_parity_optimization(
    returns: np.ndarray,
    symbols: list[str],
    constraints: dict,
    cov_matrix: np.ndarray | None = None,
):
    """
    Equal risk contribution: every holding contributes the same share of
    portfolio risk, which tilts away from the volatile names.

    Honours the caller's weight bounds. It used to hardcode (0.01, 0.25) and
    ignore the constraints it was handed.
    """
    from scipy.optimize import minimize

    n_assets = len(symbols)
    if cov_matrix is None:
        cov_matrix = _covariance(returns, shrink=False)
    min_weight, max_weight = _weight_bounds(constraints, n_assets)

    def objective(weights):
        port_var = float(weights @ cov_matrix @ weights)
        if port_var <= 0:
            return 0.0
        # Each asset's share of total risk; these sum to 1, so the objective is
        # dimensionless and the solver's tolerance means the same thing for any
        # portfolio size or volatility.
        share = weights * (cov_matrix @ weights) / port_var
        return float(np.sum((share - 1.0 / n_assets) ** 2))

    result = minimize(
        objective,
        x0=np.ones(n_assets) / n_assets,
        method="SLSQP",
        bounds=[(min_weight, max_weight)] * n_assets,
        constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1}],
        options=_SLSQP_OPTIONS,
    )

    weights = _solver_weights(result, n_assets, method="risk_parity")
    return {"weights": weights}


def _solver_weights(result, n_assets: int, *, method: str) -> np.ndarray:
    """
    Take the solver's answer, or fall back to equal weight if it failed.

    Returning the starting guess silently is what made every method look
    identical, so a fallback is logged rather than hidden.
    """
    if not result.success:
        logger.warning(
            "optimizer_did_not_converge",
            method=method,
            message=str(getattr(result, "message", "")),
            iterations=int(getattr(result, "nit", 0)),
        )
        if result.x is None or not np.all(np.isfinite(result.x)):
            return np.ones(n_assets) / n_assets

    weights = np.clip(np.asarray(result.x, dtype=float), 0.0, 1.0)
    total = weights.sum()
    return weights / total if total > 0 else np.ones(n_assets) / n_assets


def _run_min_variance_optimization(
    returns: np.ndarray,
    symbols: list[str],
    constraints: dict,
    cov_matrix: np.ndarray | None = None,
):
    """Run minimum variance optimization."""
    from scipy.optimize import minimize

    n_assets = len(symbols)
    # Annualised so the objective is O(0.01) rather than O(1e-4): on the daily
    # covariance SLSQP's default tolerance was larger than any improvement it
    # could make, so it returned equal weight every time.
    if cov_matrix is None:
        cov_matrix = _covariance(returns, shrink=False)
    min_weight, max_weight = _weight_bounds(constraints, n_assets)

    def objective(weights):
        return float(weights @ cov_matrix @ weights)

    result = minimize(
        objective,
        x0=np.ones(n_assets) / n_assets,
        method="SLSQP",
        bounds=[(min_weight, max_weight)] * n_assets,
        constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1}],
        options=_SLSQP_OPTIONS,
    )

    weights = _solver_weights(result, n_assets, method="min_variance")
    return {"weights": weights}


def _calculate_metrics(
    returns: np.ndarray,
    optimal_weights: np.ndarray,
    symbols: list[str],
    holdings,
    cov_matrix: np.ndarray | None = None,
):
    """
    Calculate portfolio metrics for current and optimized portfolios.

    cov_matrix is the *annualised* covariance the solver used. Reporting the
    risk of a portfolio under a different risk model than the one that chose
    it is how an optimizer ends up recommending a portfolio it then rates
    worse than the one you already hold.
    """
    # Current weights from holdings
    total_value = sum(float(h.current_price * h.quantity) for h in holdings)
    current_weights = np.array(
        [float(h.current_price * h.quantity) / total_value for h in holdings]
    )

    mean_returns = np.mean(returns, axis=0)
    if cov_matrix is None:
        cov_matrix = _covariance(returns, shrink=False)

    def calc_metrics(weights):
        port_return = float(np.dot(weights, mean_returns)) * TRADING_DAYS
        port_vol = float(np.sqrt(np.dot(weights, np.dot(cov_matrix, weights))))
        # Sharpe is excess return over the risk-free rate, not raw return. This
        # reported a number the DMRG solver was not optimising: the solver
        # subtracts the rate, the report did not.
        sharpe = (port_return - RISK_FREE_RATE) / port_vol if port_vol > 0 else 0

        # Calculate VaR/CVaR
        port_returns = np.dot(returns, weights)
        var_95 = float(np.percentile(port_returns, 5))
        cvar_95 = float(np.mean(port_returns[port_returns <= var_95]))

        # Diversification
        effective_n = 1 / np.sum(weights**2)

        return {
            "expected_return": round(port_return, 4),
            "volatility": round(port_vol, 4),
            "sharpe_ratio": round(sharpe, 4),
            "var_95": round(var_95, 4),
            "cvar_95": round(cvar_95, 4),
            "effective_n": round(effective_n, 2),
        }

    current = calc_metrics(current_weights)
    optimized = calc_metrics(optimal_weights)

    comparison = []
    for key in current:
        comparison.append(
            {
                "metric": key,
                "current": current[key],
                "optimized": optimized[key],
                "change": round(optimized[key] - current[key], 4),
            }
        )

    return {
        "current": current,
        "optimized": optimized,
        "comparison": comparison,
    }


@celery_app.task(
    bind=True,
    name="vriddhi.workers.optimization.run_backtest",
    max_retries=2,
)
def run_backtest(
    self,
    job_id: str,
    user_id: str,
    start_date: str,
    end_date: str,
    initial_weights: dict,
    method: str = "mean_variance",
    rebalance_frequency: str = "monthly",
    initial_capital: float = 1000000,
    transaction_cost_bps: float = 40,
):
    """
    Run portfolio backtest with transaction costs.

    Args:
        job_id: Unique job identifier
        user_id: User ID
        start_date: Backtest start date (ISO format)
        end_date: Backtest end date (ISO format)
        initial_weights: Initial portfolio weights
        method: Rebalancing method
        rebalance_frequency: How often to rebalance ('daily', 'weekly', 'monthly', 'quarterly')
        initial_capital: Starting capital
        transaction_cost_bps: Transaction cost in basis points for rebalancing (default: 40 bps)
            India typical costs: ~40 bps includes brokerage, STT, stamp duty, GST
    """
    import asyncio

    async def _run():
        session_factory = get_db_session()
        async with session_factory() as db:
            try:
                await _update_job_status(db, job_id, "running", progress=5)

                symbols = list(initial_weights.keys())
                weights = np.array(list(initial_weights.values()))

                # Fetch historical prices
                prices = await _fetch_prices(db, symbols, lookback_days=1260)  # 5 years

                await _update_job_status(db, job_id, "running", progress=20)

                # Run backtest simulation with transaction costs
                result = _simulate_backtest(
                    prices,
                    symbols,
                    weights,
                    initial_capital,
                    start_date,
                    end_date,
                    rebalance_frequency,
                    transaction_cost_bps=transaction_cost_bps,
                )

                await _update_job_status(
                    db,
                    job_id,
                    "completed",
                    progress=100,
                    result=result,
                )

                return result

            except Exception as e:
                logger.error("backtest_failed", job_id=job_id, error=str(e))
                await _update_job_status(db, job_id, "failed", error=str(e))
                raise

    return asyncio.run(_run())


def _simulate_backtest(
    prices,
    symbols: list[str],
    initial_weights: np.ndarray,
    initial_capital: float,
    start_date: str,
    end_date: str,
    rebalance_frequency: str,
    transaction_cost_bps: float = 40,  # 40 bps = 0.4% round trip (India)
    security_id_to_symbol: dict = None,
):
    """
    Simulate portfolio backtest with realistic transaction costs.

    India transaction costs (approximate per trade):
    - Brokerage: 0.03% (discount broker)
    - STT: 0.1% on sell side
    - Exchange/SEBI: ~0.0035%
    - GST on brokerage: 18%
    - Stamp duty: 0.015% on buy
    Total: ~0.2% per trade, ~0.4% for buy+sell (rebalance)

    Args:
        prices: List of Price objects
        symbols: List of symbols
        initial_weights: Target weights
        initial_capital: Starting capital
        start_date: Backtest start
        end_date: Backtest end
        rebalance_frequency: 'daily', 'weekly', 'monthly', 'quarterly'
        transaction_cost_bps: Transaction cost in basis points for full rebalance
        security_id_to_symbol: Mapping from security_id to symbol
    """
    import pandas as pd

    # Transaction cost as decimal
    TC = transaction_cost_bps / 10000

    # Rebalance period mapping (trading days)
    REBALANCE_PERIODS = {
        "daily": 1,
        "weekly": 5,
        "monthly": 21,
        "quarterly": 63,
        "yearly": 252,
    }
    rebalance_period = REBALANCE_PERIODS.get(rebalance_frequency, 21)

    # Build price DataFrame - handle both old format (price.symbol) and new format (price.security_id)
    price_data = []
    for p in prices:
        symbol = getattr(p, "symbol", None)
        if not symbol and security_id_to_symbol:
            symbol = security_id_to_symbol.get(str(p.security_id))
        if symbol:
            price_data.append({"date": p.date, "symbol": symbol, "close": _adjusted_close(p)})

    df = pd.DataFrame(price_data)

    if df.empty:
        return {"error": "No price data available"}

    pivot = df.pivot(index="date", columns="symbol", values="close")
    returns = pivot.pct_change().dropna()

    # Ensure symbols are in correct order
    returns = returns[symbols]

    # Filter date range
    start = pd.to_datetime(start_date).date()
    end = pd.to_datetime(end_date).date()
    returns = returns[(returns.index >= start) & (returns.index <= end)]

    if returns.empty:
        return {"error": "No data in specified date range"}

    # Simulation tracking
    portfolio_values = [initial_capital]
    target_weights = initial_weights.copy()
    weights = initial_weights.copy()
    dates = [returns.index[0]]

    # Cost tracking
    total_transaction_costs = 0
    num_rebalances = 0
    rebalance_dates = []
    days_since_rebalance = 0

    for _i, (date, row) in enumerate(returns.iterrows()):
        # Calculate daily return
        daily_return = np.dot(weights, row.values)
        new_value = portfolio_values[-1] * (1 + daily_return)

        # Update weights based on price movements (drift)
        drifted_weights = weights * (1 + row.values)
        drifted_weights = drifted_weights / drifted_weights.sum()

        days_since_rebalance += 1

        # Check if rebalancing is needed
        if days_since_rebalance >= rebalance_period:
            # Calculate turnover (sum of absolute weight changes)
            turnover = np.sum(np.abs(target_weights - drifted_weights))

            # Apply transaction costs proportional to turnover
            # Turnover of 1 means 100% of portfolio traded
            rebalance_cost = new_value * turnover * TC

            # Deduct transaction cost from portfolio
            new_value -= rebalance_cost
            total_transaction_costs += rebalance_cost

            # Reset to target weights
            weights = target_weights.copy()
            num_rebalances += 1
            rebalance_dates.append(date)
            days_since_rebalance = 0
        else:
            # Keep drifted weights
            weights = drifted_weights

        portfolio_values.append(new_value)
        dates.append(date)

    # Calculate metrics
    total_return = portfolio_values[-1] / initial_capital - 1
    returns_series = pd.Series(portfolio_values).pct_change().dropna()

    # Calculate metrics without transaction costs for comparison
    portfolio_no_tc = [initial_capital]
    weights_no_tc = initial_weights.copy()
    days_since_rebalance_no_tc = 0

    for _i, (date, row) in enumerate(returns.iterrows()):
        daily_return = np.dot(weights_no_tc, row.values)
        new_value_no_tc = portfolio_no_tc[-1] * (1 + daily_return)

        drifted = weights_no_tc * (1 + row.values)
        drifted = drifted / drifted.sum()

        days_since_rebalance_no_tc += 1

        if days_since_rebalance_no_tc >= rebalance_period:
            weights_no_tc = initial_weights.copy()
            days_since_rebalance_no_tc = 0
        else:
            weights_no_tc = drifted

        portfolio_no_tc.append(new_value_no_tc)

    return_no_tc = portfolio_no_tc[-1] / initial_capital - 1
    tc_drag = return_no_tc - total_return

    # Annualize
    n_years = len(returns) / 252

    logger.info(
        "backtest_completed",
        num_rebalances=num_rebalances,
        total_transaction_costs=round(total_transaction_costs, 2),
        tc_drag_pct=round(tc_drag * 100, 4),
        periods=len(returns),
    )

    return {
        "final_value": round(portfolio_values[-1], 2),
        "total_return": round(total_return * 100, 2),
        "annualized_return": (
            round((1 + total_return) ** (1 / n_years) - 1, 4) * 100 if n_years > 0 else 0
        ),
        "volatility": round(returns_series.std() * np.sqrt(TRADING_DAYS) * 100, 2),
        "sharpe_ratio": (
            round(
                (returns_series.mean() - RISK_FREE_RATE / TRADING_DAYS)
                / returns_series.std()
                * np.sqrt(TRADING_DAYS),
                2,
            )
            if returns_series.std() > 0
            else 0
        ),
        "max_drawdown": round(_calculate_max_drawdown(portfolio_values) * 100, 2),
        "periods": len(returns),
        "num_rebalances": num_rebalances,
        "transaction_costs": {
            "total": round(total_transaction_costs, 2),
            "as_pct_of_initial": round(total_transaction_costs / initial_capital * 100, 4),
            "cost_per_rebalance": round(total_transaction_costs / max(num_rebalances, 1), 2),
            "drag_on_return_pct": round(tc_drag * 100, 4),
            "cost_bps_used": transaction_cost_bps,
        },
        "return_without_tc": round(return_no_tc * 100, 2),
        "rebalance_frequency": rebalance_frequency,
    }


def _calculate_max_drawdown(values):
    """Calculate maximum drawdown."""
    peak = values[0]
    max_dd = 0
    for v in values:
        if v > peak:
            peak = v
        dd = (peak - v) / peak
        if dd > max_dd:
            max_dd = dd
    return max_dd


@celery_app.task(name="vriddhi.workers.optimization.refresh_regime_detection")
def refresh_regime_detection():
    """Refresh regime detection model with latest data."""
    import asyncio

    async def _run():
        session_factory = get_db_session()
        async with session_factory():
            try:
                from vriddhi.risk.regime_detector import RegimeDetector

                # Fetch features data
                # This would fetch VIX, FII/DII flows, etc.

                RegimeDetector()
                # detector.fit(features)
                # detector.save_model()

                logger.info("regime_detection_refreshed")
                return {"status": "success"}

            except Exception as e:
                logger.error("regime_refresh_failed", error=str(e))
                raise

    return asyncio.run(_run())
