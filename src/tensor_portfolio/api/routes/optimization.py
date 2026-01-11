"""
Portfolio optimization routes.

Handles optimization job submission, status tracking, and results retrieval.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from tensor_portfolio.api.routes.auth import get_current_user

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
    request: OptimizationRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """
    Start a portfolio optimization job.

    Returns immediately with job ID. Use GET /optimize/{job_id} to check status.
    """
    logger.info(
        "optimization_requested",
        portfolio_id=request.portfolio_id,
        risk_aversion=float(request.risk_aversion),
        tax_aware=request.tax_aware,
        bond_dimension=request.bond_dimension,
    )

    # TODO: Validate portfolio exists and belongs to user
    # TODO: Create optimization job in database
    # TODO: Queue Celery task

    job_id = "opt-job-" + str(hash(request.portfolio_id))[:8]

    # Add background task (placeholder)
    # background_tasks.add_task(run_optimization, job_id, request)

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
    current_user: dict = Depends(get_current_user),
):
    """
    Get optimization job status and results.
    """
    # TODO: Fetch from database
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Optimization job not found",
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_optimization(
    job_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Cancel a pending or running optimization job.
    """
    logger.info("optimization_cancelled", job_id=job_id)

    # TODO: Cancel Celery task
    return None


@router.post("/backtest", response_model=OptimizationResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_backtest(
    request: BacktestRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
):
    """
    Start a portfolio backtest.

    Tests the optimization strategy on historical data.
    """
    logger.info(
        "backtest_requested",
        portfolio_id=request.portfolio_id,
        start_date=request.start_date,
        end_date=request.end_date,
        rebalance_frequency=request.rebalance_frequency,
    )

    job_id = "backtest-" + str(hash(request.portfolio_id))[:8]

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
    current_user: dict = Depends(get_current_user),
):
    """
    Get backtest job results.
    """
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Backtest job not found",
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
