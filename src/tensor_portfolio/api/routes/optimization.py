"""
Portfolio optimization routes.

Handles optimization job submission, status tracking, and results retrieval.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID, uuid4
import json

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.api.dependencies import get_db
from tensor_portfolio.data.models import Portfolio, OptimizationJob
from tensor_portfolio.workers.optimization import run_optimization, run_backtest

logger = structlog.get_logger(__name__)
router = APIRouter()


# Request/Response schemas
class OptimizationConstraints(BaseModel):
    """Optimization constraints."""

    max_single_stock: Decimal = Field(default=Decimal("0.10"), ge=0, le=1)
    max_sector: Decimal = Field(default=Decimal("0.30"), ge=0, le=1)
    min_stocks: int = Field(default=10, ge=1)
    max_stocks: Optional[int] = None
    excluded_symbols: list[str] = Field(default_factory=list)
    excluded_sectors: list[str] = Field(default_factory=list)
    long_only: bool = True
    turnover_limit: Optional[Decimal] = None


class OptimizationRequest(BaseModel):
    """Optimization job request."""

    portfolio_id: str
    risk_aversion: Decimal = Field(default=Decimal("2.0"), ge=0, le=10)
    tax_aware: bool = True
    constraints: Optional[OptimizationConstraints] = None
    bond_dimension: int = Field(default=32, ge=4, le=64)
    regime_aware: bool = True


class OptimizationResponse(BaseModel):
    """Optimization job response."""

    job_id: str
    portfolio_id: str
    status: str  # pending, running, completed, failed
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class OptimizationStatusResponse(BaseModel):
    """Simple status response for mobile clients."""

    job_id: str
    status: str  # pending, running, completed, failed
    progress: Optional[int] = None  # Progress percentage 0-100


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
    cvar_95: Optional[Decimal]

    # Tax impact
    estimated_tax_cost: Optional[Decimal]
    tax_savings_vs_naive: Optional[Decimal]

    # Tensor network info
    bond_dimension: int
    num_sweeps: int
    convergence_achieved: bool
    truncation_error: Optional[Decimal]

    # Recommended weights
    recommended_weights: list[RecommendedWeight]

    # Execution details
    duration_seconds: Optional[Decimal]
    completed_at: Optional[datetime]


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
    benchmark_return: Optional[Decimal]
    alpha: Optional[Decimal]
    beta: Optional[Decimal]

    # Tax metrics
    total_tax_paid: Decimal
    tax_efficiency: Decimal

    # Trade metrics
    total_trades: int
    turnover: Decimal

    # Time series (dates and values)
    dates: list[str]
    portfolio_values: list[Decimal]
    benchmark_values: Optional[list[Decimal]]


# Routes
@router.post("/", response_model=OptimizationResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_optimization(
    request: Optional[OptimizationRequest] = None,
    portfolio_id: Optional[str] = Query(None, description="Portfolio ID (query param for mobile)"),
    risk_aversion: Optional[float] = Query(None, ge=0, le=10, description="Risk aversion (query param for mobile)"),
    tax_awareness: Optional[bool] = Query(None, description="Tax awareness (query param for mobile)"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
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
            risk_aversion=Decimal(str(risk_aversion)) if risk_aversion is not None else Decimal("2.0"),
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

    # Create optimization job in database
    job_id = str(uuid4())
    job = OptimizationJob(
        id=UUID(job_id),
        portfolio_id=portfolio_uuid,
        user_id=UUID(user_id),
        status="pending",
        method="mps" if request.bond_dimension else "mean_variance",
        parameters=json.dumps({
            "risk_aversion": float(request.risk_aversion),
            "tax_aware": request.tax_aware,
            "bond_dimension": request.bond_dimension,
            "regime_aware": request.regime_aware,
            "constraints": request.constraints.model_dump() if request.constraints else None,
        }),
    )
    db.add(job)
    await db.flush()

    # Queue Celery task
    run_optimization.delay(
        job_id=job_id,
        portfolio_id=request.portfolio_id,
        user_id=user_id,
        method="mps" if request.bond_dimension else "mean_variance",
        risk_aversion=float(request.risk_aversion),
        constraints=request.constraints.model_dump() if request.constraints else None,
        mps_params={"bond_dimension": request.bond_dimension} if request.bond_dimension else None,
    )

    logger.info("optimization_job_created", job_id=job_id, portfolio_id=request.portfolio_id)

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

    result = await db.execute(
        select(OptimizationJob).where(
            OptimizationJob.id == job_uuid,
            OptimizationJob.user_id == UUID(user_id),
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
    sharpe_ratio = Decimal("0")
    cvar_95 = None
    estimated_tax_cost = None
    tax_savings = None
    bond_dim = 32
    num_sweeps = 0
    convergence_achieved = False
    truncation_error = None
    duration_seconds = None

    if job.result and job.status == "completed":
        result_data = json.loads(job.result) if isinstance(job.result, str) else job.result

        # Extract weights
        weights = result_data.get("weights", {})
        for symbol, weight in weights.items():
            recommended_weights.append(
                RecommendedWeight(
                    symbol=symbol,
                    security_id="",
                    current_weight=Decimal("0"),
                    target_weight=Decimal(str(round(weight, 4))),
                    change=Decimal("0"),
                )
            )

        # Extract metrics
        optimized = result_data.get("optimized_metrics", {})
        expected_return = Decimal(str(optimized.get("expected_return", 0)))
        expected_volatility = Decimal(str(optimized.get("volatility", 0)))
        sharpe_ratio = Decimal(str(optimized.get("sharpe_ratio", 0)))
        cvar_95 = Decimal(str(optimized.get("cvar_95", 0))) if optimized.get("cvar_95") else None

        # Extract convergence info
        conv_info = result_data.get("convergence_info", {})
        num_sweeps = conv_info.get("sweeps", 0)
        convergence_achieved = conv_info.get("converged", False)

    # Parse parameters
    params = json.loads(job.parameters) if job.parameters else {}
    bond_dim = params.get("bond_dimension", 32)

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

    result = await db.execute(
        select(OptimizationJob).where(
            OptimizationJob.id == job_uuid,
            OptimizationJob.user_id == UUID(user_id),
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
    from tensor_portfolio.workers.celery_app import celery_app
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

    result = await db.execute(
        select(OptimizationJob).where(
            OptimizationJob.id == job_uuid,
            OptimizationJob.user_id == UUID(user_id),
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
        progress = 50  # In real implementation, track actual progress
    elif job.status == "completed":
        progress = 100
    elif job.status in ("failed", "cancelled"):
        progress = None

    return OptimizationStatusResponse(
        job_id=job_id,
        status=job.status,
        progress=progress,
    )


@router.get("/{job_id}/result", response_model=OptimizationResult)
async def get_optimization_result_endpoint(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get optimization job results (separate endpoint for mobile clients).

    This is an alias for GET /{job_id} for mobile compatibility.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    try:
        job_uuid = UUID(job_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job ID format",
        )

    result = await db.execute(
        select(OptimizationJob).where(
            OptimizationJob.id == job_uuid,
            OptimizationJob.user_id == UUID(user_id),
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
    sharpe_ratio = Decimal("0")
    cvar_95 = None
    estimated_tax_cost = None
    tax_savings = None
    bond_dim = 32
    num_sweeps = 0
    convergence_achieved = False
    truncation_error = None
    duration_seconds = None

    if job.result and job.status == "completed":
        result_data = json.loads(job.result) if isinstance(job.result, str) else job.result

        # Extract weights
        weights = result_data.get("weights", {})
        for symbol, weight in weights.items():
            recommended_weights.append(
                RecommendedWeight(
                    symbol=symbol,
                    security_id="",
                    current_weight=Decimal("0"),
                    target_weight=Decimal(str(round(weight, 4))),
                    change=Decimal("0"),
                )
            )

        # Extract metrics
        optimized = result_data.get("optimized_metrics", {})
        expected_return = Decimal(str(optimized.get("expected_return", 0)))
        expected_volatility = Decimal(str(optimized.get("volatility", 0)))
        sharpe_ratio = Decimal(str(optimized.get("sharpe_ratio", 0)))
        cvar_95 = Decimal(str(optimized.get("cvar_95", 0))) if optimized.get("cvar_95") else None

        # Extract convergence info
        conv_info = result_data.get("convergence_info", {})
        num_sweeps = conv_info.get("sweeps", 0)
        convergence_achieved = conv_info.get("converged", False)

    # Parse parameters
    params = json.loads(job.parameters) if job.parameters else {}
    bond_dim = params.get("bond_dimension", 32)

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
    job = OptimizationJob(
        id=UUID(job_id),
        portfolio_id=portfolio_uuid,
        user_id=UUID(user_id),
        status="pending",
        method="backtest",
        parameters=json.dumps({
            "start_date": request.start_date,
            "end_date": request.end_date,
            "rebalance_frequency": request.rebalance_frequency,
            "tax_aware": request.tax_aware,
            "risk_aversion": float(request.risk_aversion),
        }),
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
        method="mps",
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

    result = await db.execute(
        select(OptimizationJob).where(
            OptimizationJob.id == job_uuid,
            OptimizationJob.user_id == UUID(user_id),
            OptimizationJob.method == "backtest",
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

    # Parse result
    result_data = json.loads(job.result) if isinstance(job.result, str) else (job.result or {})

    return BacktestResult(
        job_id=job_id,
        portfolio_id=str(job.portfolio_id),
        total_return=Decimal(str(result_data.get("total_return", 0))),
        annualized_return=Decimal(str(result_data.get("annualized_return", 0))),
        volatility=Decimal(str(result_data.get("volatility", 0))),
        sharpe_ratio=Decimal(str(result_data.get("sharpe_ratio", 0))),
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
