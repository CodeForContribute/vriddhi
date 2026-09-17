"""
Portfolio optimization routes.

Handles optimization job submission, status tracking, and results retrieval.
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user, get_verified_current_user
from vriddhi.data.models import Holding, OptimizationRun, Portfolio, Price
from vriddhi.workers.optimization import run_backtest, run_optimization

logger = structlog.get_logger(__name__)
router = APIRouter()


# Request/Response schemas
class OptimizationConstraints(BaseModel):
    """Optimization constraints."""

    max_single_stock: Decimal = Field(default=Decimal("0.10"), ge=0, le=1)
    max_sector: Decimal = Field(default=Decimal("0.30"), ge=0, le=1)
    min_stocks: int = Field(default=10, ge=1)
    max_stocks: int | None = None
    excluded_symbols: list[str] = Field(default_factory=list)
    excluded_sectors: list[str] = Field(default_factory=list)
    long_only: bool = True
    turnover_limit: Decimal | None = None


OPTIMIZATION_METHODS = ("mean_variance", "min_variance", "risk_parity", "mps")


class OptimizationRequest(BaseModel):
    """Optimization job request."""

    portfolio_id: str
    # The technique the user picked. This field did not exist, so the value the
    # UI sent was silently dropped and every run used the same method.
    method: Literal["mean_variance", "min_variance", "risk_parity", "mps"] = "mean_variance"
    risk_aversion: Decimal = Field(default=Decimal("2.0"), ge=0, le=10)
    tax_aware: bool = True
    constraints: OptimizationConstraints | None = None
    bond_dimension: int = Field(default=32, ge=4, le=64)
    regime_aware: bool = True


class OptimizationResponse(BaseModel):
    """Optimization job response."""

    job_id: str
    portfolio_id: str
    status: str  # pending, running, completed, failed
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class OptimizationStatusResponse(BaseModel):
    """Simple status response for mobile clients."""

    job_id: str
    status: str  # pending, running, completed, failed
    progress: int | None = None  # Progress percentage 0-100
    error: str | None = None  # Error message if failed
    error_code: str | None = None  # Error code for client handling (e.g., "NO_HOLDINGS")


class RecommendedWeight(BaseModel):
    """Recommended portfolio weight."""

    symbol: str
    security_id: str
    current_weight: Decimal
    target_weight: Decimal
    change: Decimal


class OptimizationResult(BaseModel):
    """Optimization result."""

    job_id: str
    status: str
    portfolio_id: str

    # Portfolio metrics
    expected_return: Decimal
    expected_volatility: Decimal
    sharpe_ratio: Decimal
    cvar_95: Decimal | None

    # Tax impact
    estimated_tax_cost: Decimal | None
    tax_savings_vs_naive: Decimal | None

    # Tensor network info
    bond_dimension: int
    num_sweeps: int
    convergence_achieved: bool
    truncation_error: Decimal | None

    # Recommended weights
    recommended_weights: list[RecommendedWeight]

    # Execution details
    duration_seconds: Decimal | None
    completed_at: datetime | None


class BacktestRequest(BaseModel):
    """Backtest request."""

    portfolio_id: str
    start_date: str  # YYYY-MM-DD
    end_date: str
    rebalance_frequency: str = Field(
        default="monthly", pattern="^(daily|weekly|monthly|quarterly)$"
    )
    tax_aware: bool = True
    risk_aversion: Decimal = Field(default=Decimal("2.0"))


class BacktestResult(BaseModel):
    """Backtest result."""

    job_id: str
    portfolio_id: str

    # Performance metrics
    total_return: Decimal
    annualized_return: Decimal
    volatility: Decimal
    sharpe_ratio: Decimal
    sortino_ratio: Decimal
    max_drawdown: Decimal
    calmar_ratio: Decimal

    # Comparison
    benchmark_return: Decimal | None
    alpha: Decimal | None
    beta: Decimal | None

    # Tax metrics
    total_tax_paid: Decimal
    tax_efficiency: Decimal

    # Trade metrics
    total_trades: int
    turnover: Decimal

    # Time series (dates and values)
    dates: list[str]
    portfolio_values: list[Decimal]
    benchmark_values: list[Decimal] | None


# Routes
@router.post("/", response_model=OptimizationResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_optimization(
    request: OptimizationRequest | None = None,
    portfolio_id: str | None = Query(None, description="Portfolio ID (query param for mobile)"),
    risk_aversion: float | None = Query(
        None, ge=0, le=10, description="Risk aversion (query param for mobile)"
    ),
    tax_awareness: bool | None = Query(None, description="Tax awareness (query param for mobile)"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_verified_current_user),
):
    """
    Start a portfolio optimization job.

    Returns immediately with job ID. Use GET /optimize/{job_id} to check status.

    Supports both:
    - JSON body request (OptimizationRequest) for web clients
    - Query parameters (portfolio_id, risk_aversion, tax_awareness) for mobile clients
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Handle mobile query parameter style
    if request is None and portfolio_id is not None:
        request = OptimizationRequest(
            portfolio_id=portfolio_id,
            risk_aversion=(
                Decimal(str(risk_aversion)) if risk_aversion is not None else Decimal("2.0")
            ),
            tax_aware=tax_awareness if tax_awareness is not None else True,
        )
    elif request is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either request body or portfolio_id query parameter is required",
        )

    logger.info(
        "optimization_requested",
        portfolio_id=request.portfolio_id,
        risk_aversion=float(request.risk_aversion),
        tax_aware=request.tax_aware,
        bond_dimension=request.bond_dimension,
    )

    # Validate portfolio exists and belongs to user
    try:
        portfolio_uuid = UUID(request.portfolio_id)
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

    # One run at a time per portfolio. Two runs would fight over the same
    # result and double the solver load; a partial unique index enforces the
    # same rule in the database, this check produces the friendly answer.
    active = await db.execute(
        select(OptimizationRun).where(
            OptimizationRun.portfolio_id == portfolio_uuid,
            OptimizationRun.status.in_(("pending", "running")),
        )
    )
    running = active.scalars().first()
    if running is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "optimization_already_running",
                "message": "An optimization is already running for this portfolio. "
                "Wait for it to finish, or cancel it first.",
                "job_id": str(running.id),
                "method": running.method,
            },
        )

    # Decimal survives model_dump() but neither JSONB nor Celery's JSON
    # serializer can encode it, so any request that actually set constraints
    # used to fail on insert.
    # Translate into the worker's vocabulary. The worker reads max_weight and
    # min_positions; sending the API's own names meant every request silently
    # fell back to the default 10% cap, whatever the user asked for. Decimal
    # also has to go: neither JSONB nor Celery's JSON serializer accepts it.
    constraints_payload: dict = {}
    if request.constraints:
        constraints_payload = {
            "max_weight": float(request.constraints.max_single_stock),
            "max_sector": float(request.constraints.max_sector),
            "min_positions": request.constraints.min_stocks,
            "max_positions": request.constraints.max_stocks,
            "excluded_symbols": request.constraints.excluded_symbols,
            "excluded_sectors": request.constraints.excluded_sectors,
            "long_only": request.constraints.long_only,
            "turnover_limit": (
                float(request.constraints.turnover_limit)
                if request.constraints.turnover_limit is not None
                else None
            ),
        }

    # Create optimization run in database
    job_id = str(uuid4())
    job = OptimizationRun(
        id=UUID(job_id),
        portfolio_id=portfolio_uuid,
        method=request.method,
        risk_aversion=request.risk_aversion,
        tax_awareness=request.tax_aware,
        constraints=constraints_payload,
        bond_dimension=request.bond_dimension,
        num_sweeps=100,
        convergence_achieved=False,
        expected_return=Decimal("0"),
        expected_volatility=Decimal("0"),
        sharpe_ratio=Decimal("0"),
        recommended_weights={},
        status="pending",
        started_at=datetime.utcnow(),
    )
    db.add(job)
    # Commit before dispatching: the worker starts immediately and must be able
    # to see the row it is meant to update.
    await db.commit()

    # task_id is set to the job id so that cancelling can actually revoke the
    # task; revoke() was previously called with an id Celery had never seen.
    run_optimization.apply_async(
        task_id=job_id,
        kwargs={
            "job_id": job_id,
            "portfolio_id": request.portfolio_id,
            "user_id": user_id,
            "method": request.method,
            "risk_aversion": float(request.risk_aversion),
            "tax_aware": request.tax_aware,
            "regime_aware": request.regime_aware,
            "constraints": constraints_payload or None,
            "mps_params": (
                {"bond_dimension": request.bond_dimension} if request.method == "mps" else None
            ),
        },
    )

    logger.info(
        "optimization_job_created",
        job_id=job_id,
        portfolio_id=request.portfolio_id,
        method=request.method,
    )

    return OptimizationResponse(
        job_id=job_id,
        portfolio_id=request.portfolio_id,
        status="pending",
        created_at=datetime.utcnow(),
        started_at=None,
        completed_at=None,
    )


@router.get("/{job_id}", response_model=OptimizationResult)
async def get_optimization_result(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get optimization job status and results.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch job from database
    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    # Query optimization run with portfolio ownership check
    result = await db.execute(
        select(OptimizationRun)
        .join(Portfolio, OptimizationRun.portfolio_id == Portfolio.id)
        .where(
            OptimizationRun.id == job_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization job not found",
        )

    # Parse result if completed
    recommended_weights = []
    expected_return = Decimal("0")
    expected_volatility = Decimal("0")
    # Use fields directly from the model
    expected_return = job.expected_return or Decimal("0")
    expected_volatility = job.expected_volatility or Decimal("0")
    sharpe_ratio = job.sharpe_ratio or Decimal("0")
    cvar_95 = job.cvar_95
    estimated_tax_cost = job.estimated_tax_cost
    tax_savings = None
    bond_dim = job.bond_dimension
    num_sweeps = job.num_sweeps
    convergence_achieved = job.convergence_achieved
    truncation_error = float(job.truncation_error) if job.truncation_error else None
    duration_seconds = float(job.duration_seconds) if job.duration_seconds else None

    # Extract weights from recommended_weights field
    if job.recommended_weights and job.status == "completed":
        weights = job.recommended_weights
        for symbol, weight in weights.items():
            recommended_weights.append(
                RecommendedWeight(
                    symbol=symbol,
                    security_id="",
                    current_weight=Decimal("0"),
                    target_weight=Decimal(str(round(float(weight), 4))),
                    change=Decimal("0"),
                )
            )

    return OptimizationResult(
        job_id=job_id,
        status=job.status,
        portfolio_id=str(job.portfolio_id),
        expected_return=expected_return,
        expected_volatility=expected_volatility,
        sharpe_ratio=sharpe_ratio,
        cvar_95=cvar_95,
        estimated_tax_cost=estimated_tax_cost,
        tax_savings_vs_naive=tax_savings,
        bond_dimension=bond_dim,
        num_sweeps=num_sweeps,
        convergence_achieved=convergence_achieved,
        truncation_error=truncation_error,
        recommended_weights=recommended_weights,
        duration_seconds=duration_seconds,
        completed_at=job.completed_at,
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_optimization(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Cancel a pending or running optimization job.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch job from database
    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    # Query optimization run with portfolio ownership check
    result = await db.execute(
        select(OptimizationRun)
        .join(Portfolio, OptimizationRun.portfolio_id == Portfolio.id)
        .where(
            OptimizationRun.id == job_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization job not found",
        )

    if job.status in ("completed", "failed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel job with status: {job.status}",
        )

    # Update job status to cancelled
    job.status = "cancelled"
    job.completed_at = datetime.utcnow()
    job.error = "Cancelled by user"
    await db.flush()

    # Revoke Celery task if running
    from vriddhi.workers.celery_app import celery_app

    celery_app.control.revoke(job_id, terminate=True)

    logger.info("optimization_cancelled", job_id=job_id, user_id=user_id)

    return None


@router.get("/{job_id}/status", response_model=OptimizationStatusResponse)
async def get_optimization_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get simple optimization job status (for mobile polling).

    Returns just job_id, status, and progress.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    # Query optimization run with portfolio ownership check
    result = await db.execute(
        select(OptimizationRun)
        .join(Portfolio, OptimizationRun.portfolio_id == Portfolio.id)
        .where(
            OptimizationRun.id == job_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization job not found",
        )

    # Calculate progress based on status
    progress = None
    if job.status == "pending":
        progress = 0
    elif job.status == "running":
        progress = job.progress if job.progress else 50  # Use actual progress if available
    elif job.status == "completed":
        progress = 100
    elif job.status in ("failed", "cancelled"):
        progress = None

    # Determine error code for client handling
    error_code = None
    error_message = job.error
    if job.error:
        if "No holdings" in job.error or "no holdings" in job.error.lower():
            error_code = "NO_HOLDINGS"
            error_message = (
                "No holdings found in portfolio. Please add holdings before running optimization."
            )
        elif "Insufficient" in job.error or "insufficient" in job.error.lower():
            error_code = "INSUFFICIENT_DATA"
            error_message = "Insufficient market data for optimization. Please ensure your holdings have price history."
        elif "Portfolio not found" in job.error:
            error_code = "PORTFOLIO_NOT_FOUND"

    return OptimizationStatusResponse(
        job_id=job_id,
        status=job.status,
        progress=progress,
        error=error_message,
        error_code=error_code,
    )


async def _current_portfolio_state(
    db: AsyncSession, portfolio_id: UUID
) -> tuple[dict[str, float], float]:
    """
    Current weight per symbol and the portfolio's market value.

    Only used for runs recorded before the worker started storing this, so
    the numbers may have moved since. Returns ({}, 0.0) for an empty
    portfolio, which makes the caller show weights without rupee amounts
    rather than amounts derived from a guess.
    """
    from sqlalchemy.orm import selectinload

    holdings = (
        (
            await db.execute(
                select(Holding)
                .where(Holding.portfolio_id == portfolio_id)
                .options(selectinload(Holding.security))
            )
        )
        .scalars()
        .all()
    )
    if not holdings:
        return {}, 0.0

    latest: dict[UUID, Decimal] = {}
    prices = (
        (
            await db.execute(
                select(Price)
                .where(Price.security_id.in_([h.security_id for h in holdings]))
                .order_by(Price.date.desc())
            )
        )
        .scalars()
        .all()
    )
    for price in prices:
        latest.setdefault(price.security_id, price.close)

    values: dict[str, float] = {}
    for holding in holdings:
        if not holding.security:
            continue
        price = latest.get(holding.security_id, holding.average_cost)
        values[holding.security.symbol] = float(holding.quantity * price)

    total = sum(values.values())
    if total <= 0:
        return {}, 0.0
    return {symbol: value / total for symbol, value in values.items()}, total


@router.get("/{job_id}/result")
async def get_optimization_result_endpoint(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get optimization job results in the format expected by the frontend.

    Returns the full result including current_metrics, optimized_metrics,
    comparison, and weight details for the UI.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    # Query optimization run with portfolio ownership check
    result = await db.execute(
        select(OptimizationRun)
        .join(Portfolio, OptimizationRun.portfolio_id == Portfolio.id)
        .where(
            OptimizationRun.id == job_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Optimization job not found",
        )

    if job.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Job status is '{job.status}'. Results available when completed.",
        )

    # Parse the full result from the result JSON field
    if job.result:
        import json

        try:
            result_data = json.loads(job.result)
        except json.JSONDecodeError:
            result_data = {}
    else:
        result_data = {}

    # Transform weights to frontend format
    weights = result_data.get("weights") or {}
    current_metrics = result_data.get("current_metrics") or {}
    optimized_metrics = result_data.get("optimized_metrics") or {}

    # Build weights array with trade info
    weights_list = []
    total_buy = 0.0
    total_sell = 0.0

    # What the portfolio held when the run started, recorded by the worker.
    # Older runs predate these keys; fall back to the holdings we can still
    # read rather than to the invented numbers this used to use.
    current_weights = result_data.get("current_weights") or {}
    portfolio_value = float(result_data.get("portfolio_value") or 0.0)
    if not current_weights or portfolio_value <= 0:
        current_weights, portfolio_value = await _current_portfolio_state(db, job.portfolio_id)

    # Below this, a rupee amount is only shown if we know the portfolio's value.
    HOLD_THRESHOLD = 0.005  # half a percent: not worth a trade or a brokerage

    for symbol, target_weight in weights.items():
        current_weight = float(current_weights.get(symbol, 0.0))
        weight_change = target_weight - current_weight
        if abs(weight_change) < HOLD_THRESHOLD:
            trade_direction = "hold"
        else:
            trade_direction = "buy" if weight_change > 0 else "sell"
        trade_value = abs(weight_change) * portfolio_value

        if trade_direction == "buy":
            total_buy += trade_value
        elif trade_direction == "sell":
            total_sell += trade_value

        weights_list.append(
            {
                "symbol": symbol,
                "name": symbol,
                "current_weight": current_weight,
                "target_weight": target_weight,
                "weight_change": weight_change,
                "trade_direction": trade_direction,
                "trade_value": trade_value,
            }
        )

    # Get tax impact if available
    tax_impact = result_data.get("tax_impact") or {}

    return {
        "job_id": job_id,
        "status": job.status,
        "portfolio_id": str(job.portfolio_id),
        "method": job.method,
        "weights": weights_list,
        "current_metrics": current_metrics,
        "optimized_metrics": optimized_metrics,
        "comparison": result_data.get("comparison") or [],
        "portfolio_value": portfolio_value,
        "total_buy_value": total_buy,
        "total_sell_value": total_sell,
        "estimated_fees": (total_buy + total_sell) * 0.004,  # ~0.4% transaction cost
        "estimated_tax": tax_impact.get("tax_cost", 0),
        "tax_aware": result_data.get("tax_aware", False),
        "regime_info": result_data.get("regime_info"),
        "convergence_info": result_data.get("convergence_info"),
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.post("/backtest", response_model=OptimizationResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_backtest(
    request: BacktestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Start a portfolio backtest.

    Tests the optimization strategy on historical data.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Validate portfolio exists and belongs to user
    try:
        portfolio_uuid = UUID(request.portfolio_id)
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

    logger.info(
        "backtest_requested",
        portfolio_id=request.portfolio_id,
        start_date=request.start_date,
        end_date=request.end_date,
        rebalance_frequency=request.rebalance_frequency,
    )

    # Create backtest job in database
    job_id = str(uuid4())
    job = OptimizationRun(
        id=UUID(job_id),
        portfolio_id=portfolio_uuid,
        risk_aversion=request.risk_aversion,
        tax_awareness=request.tax_aware,
        constraints={
            "backtest": True,
            "start_date": request.start_date,
            "end_date": request.end_date,
            "rebalance_frequency": request.rebalance_frequency,
        },
        bond_dimension=32,
        num_sweeps=100,
        convergence_achieved=False,
        expected_return=Decimal("0"),
        expected_volatility=Decimal("0"),
        sharpe_ratio=Decimal("0"),
        recommended_weights={},
        status="pending",
        started_at=datetime.utcnow(),
    )
    db.add(job)
    await db.flush()

    # Queue Celery task
    run_backtest.delay(
        job_id=job_id,
        user_id=user_id,
        start_date=request.start_date,
        end_date=request.end_date,
        initial_weights={},  # Will be loaded from portfolio
        method="mean_variance",
        rebalance_frequency=request.rebalance_frequency,
    )

    return OptimizationResponse(
        job_id=job_id,
        portfolio_id=request.portfolio_id,
        status="pending",
        created_at=datetime.utcnow(),
        started_at=None,
        completed_at=None,
    )


@router.get("/backtest/{job_id}", response_model=BacktestResult)
async def get_backtest_result(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get backtest job results.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch job from database
    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    # Query backtest run with portfolio ownership check
    result = await db.execute(
        select(OptimizationRun)
        .join(Portfolio, OptimizationRun.portfolio_id == Portfolio.id)
        .where(
            OptimizationRun.id == job_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backtest job not found",
        )

    if job.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Backtest job status: {job.status}. Results available when completed.",
        )

    # Parse result from recommended_weights (used to store backtest results)
    result_data = job.recommended_weights or {}

    return BacktestResult(
        job_id=job_id,
        portfolio_id=str(job.portfolio_id),
        total_return=Decimal(str(result_data.get("total_return", 0))),
        annualized_return=Decimal(str(result_data.get("annualized_return", 0))),
        volatility=job.expected_volatility or Decimal("0"),
        sharpe_ratio=job.sharpe_ratio or Decimal("0"),
        sortino_ratio=Decimal(str(result_data.get("sortino_ratio", 0))),
        max_drawdown=Decimal(str(result_data.get("max_drawdown", 0))),
        calmar_ratio=Decimal(str(result_data.get("calmar_ratio", 0))),
        benchmark_return=None,
        alpha=None,
        beta=None,
        total_tax_paid=Decimal(str(result_data.get("total_tax_paid", 0))),
        tax_efficiency=Decimal(str(result_data.get("tax_efficiency", 0))),
        total_trades=result_data.get("total_trades", 0),
        turnover=Decimal(str(result_data.get("turnover", 0))),
        dates=[],
        portfolio_values=[],
        benchmark_values=None,
    )


@router.get("/constraints")
async def get_available_constraints(
    current_user: dict = Depends(get_current_user),
):
    """
    Get available optimization constraints and their defaults.
    """
    return {
        "max_single_stock": {
            "description": "Maximum weight in a single stock",
            "default": 0.10,
            "min": 0.01,
            "max": 1.0,
        },
        "max_sector": {
            "description": "Maximum weight in a single sector",
            "default": 0.30,
            "min": 0.05,
            "max": 1.0,
        },
        "min_stocks": {
            "description": "Minimum number of stocks to hold",
            "default": 10,
            "min": 1,
        },
        "long_only": {
            "description": "Only allow long positions (no shorting)",
            "default": True,
        },
        "available_sectors": [
            "Financial Services",
            "Information Technology",
            "Consumer Goods",
            "Pharma",
            "Automobile",
            "Oil & Gas",
            "Metal",
            "Power",
            "Telecom",
            "Cement & Construction",
        ],
    }
