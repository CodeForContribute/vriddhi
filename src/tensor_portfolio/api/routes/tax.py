"""
Tax management routes.

Handles tax lot tracking, STCG/LTCG calculations, tax-loss harvesting,
and Schedule CG report generation.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from tensor_portfolio.api.routes.auth import get_current_user

logger = structlog.get_logger(__name__)
router = APIRouter()


# Response schemas
class TaxLotResponse(BaseModel):
    """Tax lot details."""

    lot_id: str
    security_id: str
    symbol: str
    security_name: str
    purchase_date: date
    quantity: Decimal
    remaining_quantity: Decimal
    cost_per_unit: Decimal
    total_cost: Decimal
    current_price: Decimal
    current_value: Decimal
    unrealized_gain: Decimal
    unrealized_gain_pct: Decimal
    holding_days: int
    is_ltcg_eligible: bool
    days_to_ltcg: Optional[int]
    fmv_grandfathering: Optional[Decimal]
    effective_cost: Decimal  # After grandfathering


class UnrealizedGainsSummary(BaseModel):
    """Summary of unrealized gains by tax type."""

    stcg_gains: Decimal
    stcg_losses: Decimal
    stcg_net: Decimal
    ltcg_gains: Decimal
    ltcg_losses: Decimal
    ltcg_net: Decimal
    total_unrealized: Decimal


class HarvestOpportunity(BaseModel):
    """Tax-loss harvesting opportunity."""

    lot_id: str
    symbol: str
    security_name: str
    unrealized_loss: Decimal
    potential_tax_savings: Decimal
    holding_days: int
    is_stcg: bool
    replacement_suggestions: list[str]
    wash_sale_risk: bool = False  # India doesn't have wash sale rules


class TaxLiability(BaseModel):
    """Projected tax liability."""

    financial_year: str
    realized_stcg: Decimal
    realized_ltcg: Decimal
    ltcg_exemption_used: Decimal
    ltcg_exemption_remaining: Decimal
    stcg_tax: Decimal
    ltcg_tax: Decimal
    total_tax: Decimal
    effective_rate: Decimal


class RealizedGain(BaseModel):
    """Single realized gain event."""

    trade_date: date
    symbol: str
    quantity: Decimal
    sale_price: Decimal
    cost_basis: Decimal
    gain_loss: Decimal
    tax_type: str
    holding_period_days: int


# Routes
@router.get("/portfolio/{portfolio_id}/lots", response_model=list[TaxLotResponse])
async def get_tax_lots(
    portfolio_id: str,
    include_closed: bool = Query(False),
    symbol: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """
    Get all tax lots for a portfolio.

    Returns individual purchase lots with FIFO ordering and tax classification.
    """
    # TODO: Fetch tax lots from database
    return []


@router.get("/portfolio/{portfolio_id}/unrealized", response_model=UnrealizedGainsSummary)
async def get_unrealized_gains(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Get unrealized gains summary bifurcated by STCG/LTCG.
    """
    # TODO: Calculate unrealized gains
    return UnrealizedGainsSummary(
        stcg_gains=Decimal("0"),
        stcg_losses=Decimal("0"),
        stcg_net=Decimal("0"),
        ltcg_gains=Decimal("0"),
        ltcg_losses=Decimal("0"),
        ltcg_net=Decimal("0"),
        total_unrealized=Decimal("0"),
    )


@router.get("/portfolio/{portfolio_id}/harvest", response_model=list[HarvestOpportunity])
async def get_harvest_opportunities(
    portfolio_id: str,
    min_savings: Decimal = Query(default=Decimal("1000"), ge=0),
    current_user: dict = Depends(get_current_user),
):
    """
    Get tax-loss harvesting opportunities.

    Returns positions with unrealized losses that can be harvested
    to offset gains and reduce tax liability.
    """
    # TODO: Find harvesting opportunities
    return []


@router.get("/portfolio/{portfolio_id}/liability", response_model=TaxLiability)
async def get_tax_liability(
    portfolio_id: str,
    financial_year: Optional[str] = Query(
        None,
        pattern=r"^\d{4}-\d{2}$",
        description="Financial year (e.g., 2023-24)",
    ),
    current_user: dict = Depends(get_current_user),
):
    """
    Get projected tax liability for the financial year.

    Includes realized gains/losses and estimated tax.
    """
    fy = financial_year or "2024-25"

    # TODO: Calculate tax liability
    return TaxLiability(
        financial_year=fy,
        realized_stcg=Decimal("0"),
        realized_ltcg=Decimal("0"),
        ltcg_exemption_used=Decimal("0"),
        ltcg_exemption_remaining=Decimal("125000"),
        stcg_tax=Decimal("0"),
        ltcg_tax=Decimal("0"),
        total_tax=Decimal("0"),
        effective_rate=Decimal("0"),
    )


@router.get("/portfolio/{portfolio_id}/realized", response_model=list[RealizedGain])
async def get_realized_gains(
    portfolio_id: str,
    financial_year: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get realized gains for the portfolio.
    """
    # TODO: Fetch realized gains from trades
    return []


@router.get("/portfolio/{portfolio_id}/schedule-cg")
async def download_schedule_cg(
    portfolio_id: str,
    financial_year: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    current_user: dict = Depends(get_current_user),
):
    """
    Download Schedule CG report for ITR filing.

    Returns a PDF or Excel file with capital gains details
    in the format required for Income Tax Return.
    """
    logger.info(
        "schedule_cg_requested",
        portfolio_id=portfolio_id,
        financial_year=financial_year,
    )

    # TODO: Generate Schedule CG report
    # For now, return a placeholder
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Schedule CG generation not yet implemented",
    )


@router.post("/portfolio/{portfolio_id}/harvest/{lot_id}")
async def execute_harvest(
    portfolio_id: str,
    lot_id: str,
    replacement_symbol: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """
    Execute a tax-loss harvest for a specific lot.

    Optionally purchases a replacement security to maintain exposure.
    """
    logger.info(
        "harvest_requested",
        portfolio_id=portfolio_id,
        lot_id=lot_id,
        replacement=replacement_symbol,
    )

    # TODO: Generate sell order for the lot
    # TODO: Generate buy order for replacement if specified
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Harvest execution not yet implemented",
    )


@router.get("/portfolio/{portfolio_id}/ltcg-transitions")
async def get_ltcg_transitions(
    portfolio_id: str,
    days_ahead: int = Query(default=30, ge=1, le=365),
    current_user: dict = Depends(get_current_user),
):
    """
    Get positions that will become LTCG eligible soon.

    Useful for planning sales to take advantage of lower tax rate.
    """
    # TODO: Find positions near LTCG threshold
    return {
        "transitions": [],
        "days_ahead": days_ahead,
    }


@router.get("/rates")
async def get_tax_rates(
    current_user: dict = Depends(get_current_user),
):
    """
    Get current tax rates for capital gains.
    """
    return {
        "equity": {
            "stcg_rate": 0.15,
            "stcg_description": "15% for holding < 12 months",
            "ltcg_rate": 0.10,
            "ltcg_description": "10% above Rs 1.25 lakh exemption for holding >= 12 months",
            "ltcg_exemption": 125000,
            "holding_period_months": 12,
        },
        "debt_mf": {
            "description": "Taxed at slab rate (no indexation) for purchases after April 2023",
            "old_ltcg_rate": 0.20,
            "old_holding_period_months": 36,
        },
        "transaction_costs": {
            "stt_delivery": 0.001,
            "stamp_duty": 0.00015,
            "gst_on_brokerage": 0.18,
        },
        "grandfathering": {
            "date": "2018-01-31",
            "description": (
                "For equity purchased before Jan 31, 2018, "
                "cost of acquisition is higher of actual cost or "
                "FMV on Jan 31, 2018 (capped at sale price)"
            ),
        },
    }
