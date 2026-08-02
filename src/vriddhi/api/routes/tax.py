"""
Tax management routes.

Handles tax lot tracking, STCG/LTCG calculations, tax-loss harvesting,
and Schedule CG report generation.
"""

import contextlib
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user
from vriddhi.data.models import Portfolio, Price, Security
from vriddhi.data.models import TaxLot as TaxLotModel
from vriddhi.data.models import Trade as TradeModel

from dateutil.relativedelta import relativedelta

from vriddhi.tax import rules
from vriddhi.tax.types import SecurityTaxCategory

logger = structlog.get_logger(__name__)
router = APIRouter()

# Tax rates are statute, not constants: they change by date of transfer.
# Everything here resolves through vriddhi.tax.rules -- never hardcode a rate.
GRANDFATHERING_DATE = rules.GRANDFATHERING_DATE

#: Security category assumed by these endpoints (listed equity, STT paid).
_EQUITY = SecurityTaxCategory.LISTED_EQUITY


def _stcg_rate(as_of: date | None = None) -> Decimal:
    """Equity STCG rate in force on ``as_of`` (default: today)."""
    return rules.equity_stcg_rate(as_of or date.today())


def _ltcg_rate(as_of: date | None = None) -> Decimal:
    """Equity LTCG rate in force on ``as_of`` (default: today)."""
    return rules.equity_ltcg_rate(as_of or date.today())


def _ltcg_exemption(as_of: date | None = None) -> Decimal:
    """Annual equity LTCG exemption in force on ``as_of`` (default: today)."""
    return rules.equity_ltcg_exemption(as_of or date.today())


def _is_ltcg(acquisition_date: date, as_of: date) -> bool:
    """Calendar-accurate long-term test for listed equity."""
    return rules.is_long_term(_EQUITY, acquisition_date, as_of)


def _days_to_ltcg(acquisition_date: date, as_of: date) -> int | None:
    """Days until the lot turns long-term, or None if it already is."""
    return rules.days_until_long_term(_EQUITY, acquisition_date, as_of)


async def get_latest_price(security_id: UUID, db: AsyncSession) -> Decimal | None:
    """Get the latest price for a security."""
    result = await db.execute(
        select(Price.close)
        .where(Price.security_id == security_id)
        .order_by(Price.date.desc())
        .limit(1)
    )
    price = result.scalar_one_or_none()
    return Decimal(str(price)) if price else None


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
    days_to_ltcg: int | None
    fmv_grandfathering: Decimal | None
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
    symbol: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get all tax lots for a portfolio.

    Returns individual purchase lots with FIFO ordering and tax classification.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Build query for tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
    )

    # Filter by closed status
    if not include_closed:
        query = query.where(TaxLotModel.remaining_quantity > 0)

    # Filter by symbol if provided
    if symbol:
        query = query.where(Security.symbol == symbol.upper())

    # Order by purchase date (FIFO)
    query = query.order_by(TaxLotModel.purchase_date, TaxLotModel.created_at)

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    response = []

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            current_price = tax_lot.cost_per_share  # Fallback

        # Calculate values
        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price
        total_cost = remaining_qty * tax_lot.cost_per_share

        # Calculate holding period
        holding_days = (today - tax_lot.acquisition_date).days
        is_ltcg_eligible = _is_ltcg(tax_lot.acquisition_date, today)
        days_to_ltcg = None if is_ltcg_eligible else _days_to_ltcg(tax_lot.acquisition_date, today)

        # Calculate effective cost (with grandfathering)
        effective_cost = tax_lot.cost_per_share
        if tax_lot.acquisition_date < GRANDFATHERING_DATE and tax_lot.grandfathered_value:
            # Grandfathering: cost = min(max(actual_cost, fmv), current_price)
            fmv = Decimal(str(tax_lot.grandfathered_value))
            effective_cost = min(max(tax_lot.cost_per_share, fmv), current_price)

        # Calculate unrealized gain
        unrealized_gain = current_value - (remaining_qty * effective_cost)
        unrealized_gain_pct = (
            (unrealized_gain / total_cost * 100) if total_cost > 0 else Decimal("0")
        )

        response.append(
            TaxLotResponse(
                lot_id=str(tax_lot.id),
                security_id=str(security.id),
                symbol=security.symbol,
                security_name=security.name,
                purchase_date=tax_lot.acquisition_date,
                quantity=tax_lot.quantity,
                remaining_quantity=remaining_qty,
                cost_per_unit=tax_lot.cost_per_share,
                total_cost=total_cost,
                current_price=current_price,
                current_value=current_value,
                unrealized_gain=unrealized_gain,
                unrealized_gain_pct=unrealized_gain_pct.quantize(Decimal("0.01")),
                holding_days=holding_days,
                is_ltcg_eligible=is_ltcg_eligible,
                days_to_ltcg=days_to_ltcg,
                fmv_grandfathering=(
                    Decimal(str(tax_lot.grandfathered_value)) if tax_lot.grandfathered_value else None
                ),
                effective_cost=effective_cost,
            )
        )

    return response


@router.get("/portfolio/{portfolio_id}/unrealized", response_model=UnrealizedGainsSummary)
async def get_unrealized_gains(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get unrealized gains summary bifurcated by STCG/LTCG.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch all open tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    stcg_gains = Decimal("0")
    stcg_losses = Decimal("0")
    ltcg_gains = Decimal("0")
    ltcg_losses = Decimal("0")

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            continue  # Skip if no price available

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price

        # Calculate effective cost (with grandfathering)
        effective_cost = tax_lot.cost_per_share
        if tax_lot.acquisition_date < GRANDFATHERING_DATE and tax_lot.grandfathered_value:
            fmv = Decimal(str(tax_lot.grandfathered_value))
            effective_cost = min(max(tax_lot.cost_per_share, fmv), current_price)

        cost_basis = remaining_qty * effective_cost
        unrealized_gain = current_value - cost_basis

        # Classify as STCG or LTCG
        is_ltcg = _is_ltcg(tax_lot.acquisition_date, today)

        if is_ltcg:
            if unrealized_gain >= 0:
                ltcg_gains += unrealized_gain
            else:
                ltcg_losses += abs(unrealized_gain)
        else:
            if unrealized_gain >= 0:
                stcg_gains += unrealized_gain
            else:
                stcg_losses += abs(unrealized_gain)

    stcg_net = stcg_gains - stcg_losses
    ltcg_net = ltcg_gains - ltcg_losses
    total_unrealized = stcg_net + ltcg_net

    return UnrealizedGainsSummary(
        stcg_gains=stcg_gains,
        stcg_losses=stcg_losses,
        stcg_net=stcg_net,
        ltcg_gains=ltcg_gains,
        ltcg_losses=ltcg_losses,
        ltcg_net=ltcg_net,
        total_unrealized=total_unrealized,
    )


@router.get("/portfolio/{portfolio_id}/harvest", response_model=list[HarvestOpportunity])
async def get_harvest_opportunities(
    portfolio_id: str,
    min_savings: Decimal = Query(default=Decimal("1000"), ge=0),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get tax-loss harvesting opportunities.

    Returns positions with unrealized losses that can be harvested
    to offset gains and reduce tax liability.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch all open tax lots with losses
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    opportunities = []

    # Replacement suggestions by sector
    sector_replacements = {
        "Banking": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK"],
        "Information Technology": ["TCS", "INFY", "WIPRO", "HCLTECH", "TECHM"],
        "Automobile": ["MARUTI", "TATAMOTORS", "M&M", "BAJAJ-AUTO"],
        "Oil & Gas": ["RELIANCE", "ONGC", "BPCL", "IOC"],
        "Pharmaceuticals": ["SUNPHARMA", "DRREDDY", "CIPLA", "DIVISLAB"],
        "default": ["NIFTYBEES", "BANKBEES", "ITBEES"],  # ETFs as fallback
    }

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            continue

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price

        # Calculate effective cost (with grandfathering)
        effective_cost = tax_lot.cost_per_share
        if tax_lot.acquisition_date < GRANDFATHERING_DATE and tax_lot.grandfathered_value:
            fmv = Decimal(str(tax_lot.grandfathered_value))
            effective_cost = min(max(tax_lot.cost_per_share, fmv), current_price)

        cost_basis = remaining_qty * effective_cost
        unrealized_gain = current_value - cost_basis

        # Only include positions with losses
        if unrealized_gain >= 0:
            continue

        unrealized_loss = abs(unrealized_gain)

        # Determine tax type and savings rate
        holding_days = (today - tax_lot.acquisition_date).days
        is_stcg = not _is_ltcg(tax_lot.acquisition_date, today)

        # Calculate potential tax savings
        # STCL can offset STCG (15%) and LTCG (10%), use higher rate
        effective_rate = _stcg_rate(today) if is_stcg else _ltcg_rate(today)
        potential_savings = unrealized_loss * effective_rate

        # Filter by minimum savings threshold
        if potential_savings < min_savings:
            continue

        # Get replacement suggestions
        sector = security.sector or "default"
        replacements = sector_replacements.get(sector, sector_replacements["default"])
        # Exclude the current symbol from replacements
        replacements = [r for r in replacements if r != security.symbol][:3]

        opportunities.append(
            HarvestOpportunity(
                lot_id=str(tax_lot.id),
                symbol=security.symbol,
                security_name=security.name,
                unrealized_loss=unrealized_loss,
                potential_tax_savings=potential_savings.quantize(Decimal("0.01")),
                holding_days=holding_days,
                is_stcg=is_stcg,
                replacement_suggestions=replacements,
                wash_sale_risk=False,  # India doesn't have wash sale rules
            )
        )

    # Sort by potential tax savings (highest first)
    opportunities.sort(key=lambda x: x.potential_tax_savings, reverse=True)

    return opportunities


@router.get("/portfolio/{portfolio_id}/liability", response_model=TaxLiability)
async def get_tax_liability(
    portfolio_id: str,
    financial_year: str | None = Query(
        None,
        pattern=r"^\d{4}-\d{2}$",
        description="Financial year (e.g., 2023-24)",
    ),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get projected tax liability for the financial year.

    Includes realized gains/losses and estimated tax.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Parse financial year (e.g., "2024-25" means Apr 2024 to Mar 2025)
    fy = financial_year or "2024-25"
    fy_start_year = int(fy.split("-")[0])
    fy_start = date(fy_start_year, 4, 1)  # April 1
    fy_end = date(fy_start_year + 1, 3, 31)  # March 31

    # Fetch realized gains from trades in this FY
    query = (
        select(TradeModel, Security)
        .join(Security, TradeModel.security_id == Security.id)
        .where(TradeModel.portfolio_id == portfolio.id)
        .where(TradeModel.side == "sell")
        .where(TradeModel.trade_date >= fy_start)
        .where(TradeModel.trade_date <= fy_end)
    )

    result = await db.execute(query)
    trades_with_securities = result.all()

    realized_stcg = Decimal("0")
    realized_ltcg = Decimal("0")

    for trade, _security in trades_with_securities:
        # Get the realized gain from the trade record
        gain = trade.realized_gain if trade.realized_gain else Decimal("0")
        tax_type = trade.tax_type if trade.tax_type else "stcg"

        if tax_type == "ltcg":
            realized_ltcg += gain
        else:
            realized_stcg += gain

    # Calculate LTCG exemption usage
    ltcg_exemption_used = min(max(realized_ltcg, Decimal("0")), _ltcg_exemption(fy_end))
    ltcg_exemption_remaining = _ltcg_exemption(fy_end) - ltcg_exemption_used
    taxable_ltcg = max(realized_ltcg - _ltcg_exemption(fy_end), Decimal("0"))

    # Calculate taxes
    # STCG tax at 15% (losses can offset)
    stcg_tax = max(realized_stcg * _stcg_rate(fy_end), Decimal("0"))

    # LTCG tax at 10% on amount above exemption
    ltcg_tax = taxable_ltcg * _ltcg_rate(fy_end)

    # Apply 4% health & education cess
    cess_rate = Decimal("0.04")
    stcg_tax_with_cess = stcg_tax * (1 + cess_rate)
    ltcg_tax_with_cess = ltcg_tax * (1 + cess_rate)

    total_tax = stcg_tax_with_cess + ltcg_tax_with_cess

    # Calculate effective rate
    total_gains = realized_stcg + realized_ltcg
    effective_rate = (total_tax / total_gains * 100) if total_gains > 0 else Decimal("0")

    return TaxLiability(
        financial_year=fy,
        realized_stcg=realized_stcg,
        realized_ltcg=realized_ltcg,
        ltcg_exemption_used=ltcg_exemption_used,
        ltcg_exemption_remaining=ltcg_exemption_remaining,
        stcg_tax=stcg_tax_with_cess.quantize(Decimal("0.01")),
        ltcg_tax=ltcg_tax_with_cess.quantize(Decimal("0.01")),
        total_tax=total_tax.quantize(Decimal("0.01")),
        effective_rate=effective_rate.quantize(Decimal("0.01")),
    )


@router.get("/portfolio/{portfolio_id}/realized", response_model=list[RealizedGain])
async def get_realized_gains(
    portfolio_id: str,
    financial_year: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get realized gains for the portfolio.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Parse financial year
    fy = financial_year or "2024-25"
    fy_start_year = int(fy.split("-")[0])
    fy_start = date(fy_start_year, 4, 1)
    fy_end = date(fy_start_year + 1, 3, 31)

    # Fetch sell trades for this FY
    query = (
        select(TradeModel, Security)
        .join(Security, TradeModel.security_id == Security.id)
        .where(TradeModel.portfolio_id == portfolio.id)
        .where(TradeModel.side == "sell")
        .where(TradeModel.trade_date >= fy_start)
        .where(TradeModel.trade_date <= fy_end)
        .order_by(TradeModel.trade_date)
    )

    result = await db.execute(query)
    trades_with_securities = result.all()

    realized_gains = []
    for trade, security in trades_with_securities:
        # Get cost basis and holding period from trade record
        cost_basis = trade.cost_basis if trade.cost_basis else Decimal("0")
        gain_loss = trade.realized_gain if trade.realized_gain else Decimal("0")
        holding_period = trade.holding_period_days if trade.holding_period_days else 0
        tax_type = trade.tax_type if trade.tax_type else "stcg"

        realized_gains.append(
            RealizedGain(
                trade_date=trade.trade_date,
                symbol=security.symbol,
                quantity=trade.quantity,
                sale_price=trade.price,
                cost_basis=cost_basis,
                gain_loss=gain_loss,
                tax_type=tax_type,
                holding_period_days=holding_period,
            )
        )

    return realized_gains


@router.get("/portfolio/{portfolio_id}/schedule-cg")
async def download_schedule_cg(
    portfolio_id: str,
    financial_year: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Download Schedule CG report for ITR filing.

    Returns a JSON report with capital gains details
    in the format required for Income Tax Return.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    logger.info(
        "schedule_cg_requested",
        portfolio_id=portfolio_id,
        financial_year=financial_year,
    )

    # Parse financial year
    fy_start_year = int(financial_year.split("-")[0])
    fy_start = date(fy_start_year, 4, 1)
    fy_end = date(fy_start_year + 1, 3, 31)

    # Fetch sell trades for this FY
    query = (
        select(TradeModel, Security)
        .join(Security, TradeModel.security_id == Security.id)
        .where(TradeModel.portfolio_id == portfolio.id)
        .where(TradeModel.side == "sell")
        .where(TradeModel.trade_date >= fy_start)
        .where(TradeModel.trade_date <= fy_end)
        .order_by(TradeModel.trade_date)
    )

    result = await db.execute(query)
    trades_with_securities = result.all()

    # Schedule CG structure for ITR
    schedule_cg = {
        "financial_year": financial_year,
        "assessment_year": f"{fy_start_year + 1}-{str(fy_start_year + 2)[2:]}",
        "part_a_stcg": {
            "section_111a": [],  # Equity with STT @ 15%
            "other_stcg": [],  # Other STCG @ slab rate
            "total_stcg": Decimal("0"),
        },
        "part_b_ltcg": {
            "section_112a": [],  # Equity with STT @ 10%
            "other_ltcg": [],  # Other LTCG @ 20%
            "total_ltcg": Decimal("0"),
            "exemption_claimed": Decimal("0"),
            "taxable_ltcg": Decimal("0"),
        },
        "summary": {
            "total_stcg_tax": Decimal("0"),
            "total_ltcg_tax": Decimal("0"),
            "cess": Decimal("0"),
            "total_tax": Decimal("0"),
        },
    }

    total_stcg = Decimal("0")
    total_ltcg = Decimal("0")

    for trade, security in trades_with_securities:
        gain = trade.realized_gain if trade.realized_gain else Decimal("0")
        tax_type = trade.tax_type if trade.tax_type else "stcg"

        entry = {
            "isin": security.isin or "",
            "symbol": security.symbol,
            "name": security.name,
            "sale_date": trade.trade_date.isoformat(),
            "quantity": float(trade.quantity),
            "sale_value": float(trade.quantity * trade.price),
            "cost_of_acquisition": float(trade.cost_basis) if trade.cost_basis else 0,
            "gain_loss": float(gain),
        }

        if tax_type == "ltcg":
            schedule_cg["part_b_ltcg"]["section_112a"].append(entry)
            total_ltcg += gain
        else:
            schedule_cg["part_a_stcg"]["section_111a"].append(entry)
            total_stcg += gain

    # Calculate totals and taxes
    schedule_cg["part_a_stcg"]["total_stcg"] = float(total_stcg)
    schedule_cg["part_b_ltcg"]["total_ltcg"] = float(total_ltcg)

    # Apply LTCG exemption
    exemption = min(max(total_ltcg, Decimal("0")), _ltcg_exemption(fy_end))
    taxable_ltcg = max(total_ltcg - _ltcg_exemption(fy_end), Decimal("0"))
    schedule_cg["part_b_ltcg"]["exemption_claimed"] = float(exemption)
    schedule_cg["part_b_ltcg"]["taxable_ltcg"] = float(taxable_ltcg)

    # Calculate taxes
    stcg_tax = max(total_stcg * _stcg_rate(fy_end), Decimal("0"))
    ltcg_tax = taxable_ltcg * _ltcg_rate(fy_end)
    cess = (stcg_tax + ltcg_tax) * Decimal("0.04")
    total_tax = stcg_tax + ltcg_tax + cess

    schedule_cg["summary"]["total_stcg_tax"] = float(stcg_tax)
    schedule_cg["summary"]["total_ltcg_tax"] = float(ltcg_tax)
    schedule_cg["summary"]["cess"] = float(cess)
    schedule_cg["summary"]["total_tax"] = float(total_tax)

    return schedule_cg


class HarvestRequest(BaseModel):
    """Request to harvest a specific lot."""

    replacement_symbol: str | None = None


class HarvestResult(BaseModel):
    """Result of a harvest operation."""

    lot_id: str
    symbol: str
    quantity: Decimal
    sell_price: Decimal
    realized_loss: Decimal
    tax_savings: Decimal
    replacement_symbol: str | None = None
    replacement_quantity: Decimal | None = None
    status: str = "completed"


class HarvestAllRequest(BaseModel):
    """Request to harvest all opportunities."""

    lot_ids: list[str] | None = None  # If None, harvest all
    include_replacements: bool = True


class HarvestAllResult(BaseModel):
    """Result of harvesting all opportunities."""

    harvested_count: int
    total_realized_loss: Decimal
    total_tax_savings: Decimal
    results: list[HarvestResult]
    status: str = "completed"


@router.post("/portfolio/{portfolio_id}/harvest/{lot_id}", response_model=HarvestResult)
async def execute_harvest(
    portfolio_id: str,
    lot_id: str,
    request: HarvestRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Execute a tax-loss harvest for a specific lot.

    Creates a sell trade, updates the tax lot, and optionally records a replacement purchase.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    logger.info(
        "harvest_requested",
        portfolio_id=portfolio_id,
        lot_id=lot_id,
        replacement=request.replacement_symbol if request else None,
    )

    # Parse lot_id as UUID
    try:
        lot_uuid = UUID(lot_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid lot ID format",
        )

    # Get the tax lot with security info
    lot_result = await db.execute(
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(
            TaxLotModel.id == lot_uuid,
            TaxLotModel.portfolio_id == portfolio.id,
            TaxLotModel.remaining_quantity > 0,
        )
    )
    row = lot_result.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tax lot {lot_id} not found or already fully sold",
        )

    tax_lot, security = row

    # Get current price
    current_price = await get_latest_price(security.id, db)
    if not current_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No price data available for {security.symbol}",
        )

    # Calculate realized loss
    quantity = tax_lot.remaining_quantity
    sell_value = quantity * current_price
    cost_basis = quantity * tax_lot.cost_per_share
    realized_loss = sell_value - cost_basis

    # Only harvest if there's a loss
    if realized_loss >= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Position has unrealized gain of {realized_loss}, cannot harvest for tax loss",
        )

    # Calculate tax savings (use STCG rate for simplicity, actual depends on holding period)
    today = date.today()
    tax_rate = _stcg_rate(today) if not _is_ltcg(tax_lot.acquisition_date, today) else _ltcg_rate(today)
    tax_savings = abs(realized_loss) * tax_rate

    # Create sell trade record
    from vriddhi.data.models import OrderType, TradeType

    sell_trade = TradeModel(
        portfolio_id=portfolio.id,
        security_id=security.id,
        trade_type=TradeType.SELL,
        order_type=OrderType.MARKET,
        quantity=quantity,
        price=current_price,
        total_value=sell_value,
        net_value=sell_value,  # Simplified, should subtract charges
        trade_date=today,
        notes=f"Tax-loss harvest from lot {lot_id}",
    )
    db.add(sell_trade)

    # Update tax lot - mark as closed
    tax_lot.remaining_quantity = Decimal("0")
    tax_lot.is_closed = True
    tax_lot.closed_at = datetime.utcnow()

    await db.commit()

    logger.info(
        "harvest_completed",
        portfolio_id=portfolio_id,
        lot_id=lot_id,
        symbol=security.symbol,
        realized_loss=float(realized_loss),
        tax_savings=float(tax_savings),
    )

    return HarvestResult(
        lot_id=lot_id,
        symbol=security.symbol,
        quantity=quantity,
        sell_price=current_price,
        realized_loss=realized_loss,
        tax_savings=tax_savings,
        replacement_symbol=request.replacement_symbol if request else None,
        replacement_quantity=quantity if request and request.replacement_symbol else None,
        status="completed",
    )


@router.post("/portfolio/{portfolio_id}/harvest-all", response_model=HarvestAllResult)
async def execute_harvest_all(
    portfolio_id: str,
    request: HarvestAllRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Execute tax-loss harvesting for all opportunities.

    Harvests all positions with unrealized losses in a single operation.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    logger.info(
        "harvest_all_requested",
        portfolio_id=portfolio_id,
        lot_ids=request.lot_ids if request else None,
    )

    # Get all tax lots with unrealized losses
    lots_query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(
            TaxLotModel.portfolio_id == portfolio.id,
            TaxLotModel.remaining_quantity > 0,
        )
    )
    lots_result = await db.execute(lots_query)
    lots_with_securities = lots_result.all()

    # Filter if specific lot_ids provided
    if request and request.lot_ids:
        lot_uuids = []
        for lid in request.lot_ids:
            with contextlib.suppress(ValueError):
                lot_uuids.append(UUID(lid))
        lots_with_securities = [
            (lot, sec) for lot, sec in lots_with_securities if lot.id in lot_uuids
        ]

    include_replacements = request.include_replacements if request else True
    today = date.today()

    results = []
    total_loss = Decimal("0")
    total_savings = Decimal("0")

    from vriddhi.data.models import OrderType, TradeType

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if not current_price:
            continue  # Skip if no price data

        # Calculate realized loss
        quantity = tax_lot.remaining_quantity
        sell_value = quantity * current_price
        cost_basis = quantity * tax_lot.cost_per_share
        realized_loss = sell_value - cost_basis

        # Only harvest if there's a loss
        if realized_loss >= 0:
            continue

        # Calculate tax savings
        tax_rate = _stcg_rate(today) if not _is_ltcg(tax_lot.acquisition_date, today) else _ltcg_rate(today)
        tax_savings = abs(realized_loss) * tax_rate

        # Create sell trade record
        sell_trade = TradeModel(
            portfolio_id=portfolio.id,
            security_id=security.id,
            trade_type=TradeType.SELL,
            order_type=OrderType.MARKET,
            quantity=quantity,
            price=current_price,
            total_value=sell_value,
            net_value=sell_value,
            trade_date=today,
            notes=f"Tax-loss harvest from lot {tax_lot.id}",
        )
        db.add(sell_trade)

        # Update tax lot - mark as closed
        tax_lot.remaining_quantity = Decimal("0")
        tax_lot.is_closed = True
        tax_lot.closed_at = datetime.utcnow()

        result = HarvestResult(
            lot_id=str(tax_lot.id),
            symbol=security.symbol,
            quantity=quantity,
            sell_price=current_price,
            realized_loss=realized_loss,
            tax_savings=tax_savings,
            replacement_symbol=None,  # Could suggest replacements based on sector
            replacement_quantity=quantity if include_replacements else None,
            status="completed",
        )
        results.append(result)
        total_loss += realized_loss
        total_savings += tax_savings

    await db.commit()

    logger.info(
        "harvest_all_completed",
        portfolio_id=portfolio_id,
        harvested_count=len(results),
        total_loss=float(total_loss),
        total_savings=float(total_savings),
    )

    return HarvestAllResult(
        harvested_count=len(results),
        total_realized_loss=total_loss,
        total_tax_savings=total_savings,
        results=results,
        status="completed",
    )


@router.get("/portfolio/{portfolio_id}/ltcg-transitions")
async def get_ltcg_transitions(
    portfolio_id: str,
    days_ahead: int = Query(default=30, ge=1, le=365),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get positions that will become LTCG eligible soon.

    Useful for planning sales to take advantage of lower tax rate.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch open tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
        .order_by(TaxLotModel.purchase_date)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    transitions = []

    for tax_lot, security in lots_with_securities:
        # Calculate holding days and days to LTCG
        days_to_ltcg = _days_to_ltcg(tax_lot.acquisition_date, today)

        # Only include positions approaching LTCG threshold.
        # None means the lot is already long-term.
        if days_to_ltcg is None or days_to_ltcg <= 0 or days_to_ltcg > days_ahead:
            continue

        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            current_price = tax_lot.cost_per_share

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price
        cost_basis = remaining_qty * tax_lot.cost_per_share
        unrealized_gain = current_value - cost_basis

        # Calculate LTCG transition date (calendar months, not a day count)
        ltcg_date = tax_lot.acquisition_date + relativedelta(
            months=rules.required_holding_months(_EQUITY, rules.resolve_regime(today))
        )

        # Calculate tax savings from waiting
        # STCG @ 15% vs LTCG @ 10% = 5% savings
        if unrealized_gain > 0:
            stcg_tax = unrealized_gain * _stcg_rate(today)
            ltcg_tax = max(unrealized_gain - _ltcg_exemption(today), Decimal("0")) * _ltcg_rate(today)
            potential_savings = stcg_tax - ltcg_tax
        else:
            potential_savings = Decimal("0")

        transitions.append(
            {
                "lot_id": str(tax_lot.id),
                "symbol": security.symbol,
                "security_name": security.name,
                "purchase_date": tax_lot.acquisition_date.isoformat(),
                "ltcg_eligible_date": ltcg_date.isoformat(),
                "days_to_ltcg": days_to_ltcg,
                "quantity": float(remaining_qty),
                "current_value": float(current_value),
                "unrealized_gain": float(unrealized_gain),
                "potential_tax_savings": float(potential_savings) if potential_savings > 0 else 0,
            }
        )

    # Sort by days to LTCG (soonest first)
    transitions.sort(key=lambda x: x["days_to_ltcg"])

    return {
        "transitions": transitions,
        "days_ahead": days_ahead,
        "total_potential_savings": sum(t["potential_tax_savings"] for t in transitions),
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


# ============================================================================
# Frontend Compatibility Endpoints
# ============================================================================
# These endpoints match the frontend API client's expected routes.


class SimpleTaxLot(BaseModel):
    """Simplified tax lot for frontend display."""

    id: str
    symbol: str
    purchase_date: str
    quantity: int
    cost_basis: float
    current_value: float
    unrealized_gain: float
    holding_days: int


class TaxLotsResponse(BaseModel):
    """Response containing tax lots for frontend."""

    lots: list[SimpleTaxLot]


@router.get("/lots/{portfolio_id}", response_model=TaxLotsResponse)
async def get_tax_lots_simple(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get tax lots in simplified format for frontend.

    This endpoint matches the frontend's expected route and response format.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Build query for tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
        .order_by(TaxLotModel.purchase_date, TaxLotModel.created_at)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    lots = []

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            current_price = tax_lot.cost_per_share

        # Calculate values
        holding_days = (today - tax_lot.acquisition_date).days
        remaining_qty = float(tax_lot.remaining_quantity)
        cost_basis = remaining_qty * float(tax_lot.cost_per_share)
        current_value = remaining_qty * float(current_price)
        unrealized_gain = current_value - cost_basis

        lots.append(
            SimpleTaxLot(
                id=str(tax_lot.id),
                symbol=security.symbol,
                purchase_date=tax_lot.acquisition_date.isoformat(),
                quantity=int(remaining_qty),
                cost_basis=round(cost_basis, 2),
                current_value=round(current_value, 2),
                unrealized_gain=round(unrealized_gain, 2),
                holding_days=holding_days,
            )
        )

    return TaxLotsResponse(lots=lots)


class UnrealizedGainsResponse(BaseModel):
    """Unrealized gains summary for frontend."""

    unrealized_stcg: float
    unrealized_ltcg: float
    realized_stcg_ytd: float
    realized_ltcg_ytd: float
    stcg_tax_liability: float
    ltcg_tax_liability: float
    ltcg_exemption_used: float
    ltcg_exemption_remaining: float


@router.get("/unrealized-gains/{portfolio_id}", response_model=UnrealizedGainsResponse)
async def get_unrealized_gains_simple(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get unrealized gains summary for frontend.

    This endpoint matches the frontend's expected route and response format.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch all open tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    unrealized_stcg = Decimal("0")
    unrealized_ltcg = Decimal("0")

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            continue

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price
        cost_basis = remaining_qty * tax_lot.cost_per_share
        unrealized_gain = current_value - cost_basis

        # Classify as STCG or LTCG
        is_ltcg = _is_ltcg(tax_lot.acquisition_date, today)

        if is_ltcg:
            unrealized_ltcg += unrealized_gain
        else:
            unrealized_stcg += unrealized_gain

    # Get realized gains for YTD (current financial year)
    fy_start = date(today.year if today.month >= 4 else today.year - 1, 4, 1)

    trades_query = (
        select(TradeModel)
        .where(TradeModel.portfolio_id == portfolio.id)
        .where(TradeModel.side == "sell")
        .where(TradeModel.trade_date >= fy_start)
    )

    trades_result = await db.execute(trades_query)
    trades = trades_result.scalars().all()

    realized_stcg_ytd = Decimal("0")
    realized_ltcg_ytd = Decimal("0")

    for trade in trades:
        gain = trade.realized_gain if trade.realized_gain else Decimal("0")
        tax_type = trade.tax_type if trade.tax_type else "stcg"

        if tax_type == "ltcg":
            realized_ltcg_ytd += gain
        else:
            realized_stcg_ytd += gain

    # Calculate tax liabilities
    stcg_tax = max(unrealized_stcg * _stcg_rate(today), Decimal("0"))
    ltcg_exemption_used = min(max(unrealized_ltcg, Decimal("0")), _ltcg_exemption(today))
    ltcg_exemption_remaining = _ltcg_exemption(today) - ltcg_exemption_used
    taxable_ltcg = max(unrealized_ltcg - _ltcg_exemption(today), Decimal("0"))
    ltcg_tax = taxable_ltcg * _ltcg_rate(today)

    return UnrealizedGainsResponse(
        unrealized_stcg=float(unrealized_stcg),
        unrealized_ltcg=float(unrealized_ltcg),
        realized_stcg_ytd=float(realized_stcg_ytd),
        realized_ltcg_ytd=float(realized_ltcg_ytd),
        stcg_tax_liability=float(stcg_tax),
        ltcg_tax_liability=float(ltcg_tax),
        ltcg_exemption_used=float(ltcg_exemption_used),
        ltcg_exemption_remaining=float(ltcg_exemption_remaining),
    )


class SimpleHarvestOpportunity(BaseModel):
    """Simplified harvesting opportunity for frontend."""

    symbol: str
    name: str | None = None
    quantity: int
    cost_basis: float
    current_value: float
    unrealized_loss: float
    tax_savings: float
    replacement_suggestion: str | None = None


@router.get("/harvesting/{portfolio_id}", response_model=list[SimpleHarvestOpportunity])
async def get_harvesting_simple(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get tax-loss harvesting opportunities for frontend.

    This endpoint matches the frontend's expected route and response format.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch all open tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    opportunities = []

    # Replacement suggestions by sector
    sector_replacements = {
        "Banking": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK"],
        "Information Technology": ["TCS", "INFY", "WIPRO", "HCLTECH"],
        "Automobile": ["MARUTI", "TATAMOTORS", "M&M"],
        "Oil & Gas": ["RELIANCE", "ONGC", "BPCL"],
        "Pharmaceuticals": ["SUNPHARMA", "DRREDDY", "CIPLA"],
    }

    for tax_lot, security in lots_with_securities:
        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            continue

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price
        cost_basis = remaining_qty * tax_lot.cost_per_share
        unrealized_gain = current_value - cost_basis

        # Only include positions with losses
        if unrealized_gain >= 0:
            continue

        unrealized_loss = abs(unrealized_gain)

        # Calculate potential tax savings
        is_stcg = not _is_ltcg(tax_lot.acquisition_date, today)
        effective_rate = _stcg_rate(today) if is_stcg else _ltcg_rate(today)
        tax_savings = unrealized_loss * effective_rate

        # Get replacement suggestion
        sector = security.sector or ""
        replacements = sector_replacements.get(sector, [])
        replacement = None
        for r in replacements:
            if r != security.symbol:
                replacement = r
                break

        opportunities.append(
            SimpleHarvestOpportunity(
                symbol=security.symbol,
                name=security.name,
                quantity=int(remaining_qty),
                cost_basis=float(cost_basis),
                current_value=float(current_value),
                unrealized_loss=float(unrealized_loss),
                tax_savings=float(tax_savings),
                replacement_suggestion=replacement,
            )
        )

    # Sort by tax savings (highest first)
    opportunities.sort(key=lambda x: x.tax_savings, reverse=True)

    return opportunities


class NearLTCGItem(BaseModel):
    """Position approaching LTCG threshold."""

    symbol: str
    quantity: int
    daysRemaining: int
    unrealizedGain: float
    potentialSaving: float


@router.get("/near-ltcg/{portfolio_id}", response_model=list[NearLTCGItem])
async def get_near_ltcg_simple(
    portfolio_id: str,
    days_ahead: int = 30,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get positions approaching LTCG threshold for frontend.

    This endpoint matches the frontend's expected route and response format.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio = await verify_portfolio_ownership(portfolio_id, user_id, db)

    # Fetch open tax lots
    query = (
        select(TaxLotModel, Security)
        .join(Security, TaxLotModel.security_id == Security.id)
        .where(TaxLotModel.portfolio_id == portfolio.id)
        .where(TaxLotModel.remaining_quantity > 0)
        .order_by(TaxLotModel.purchase_date)
    )

    result = await db.execute(query)
    lots_with_securities = result.all()

    today = date.today()
    near_ltcg = []

    for tax_lot, security in lots_with_securities:
        # Calculate holding days and days to LTCG
        days_to_ltcg = _days_to_ltcg(tax_lot.acquisition_date, today)

        # Only include positions approaching LTCG threshold.
        # None means the lot is already long-term.
        if days_to_ltcg is None or days_to_ltcg <= 0 or days_to_ltcg > days_ahead:
            continue

        # Get current price
        current_price = await get_latest_price(security.id, db)
        if current_price is None:
            current_price = tax_lot.cost_per_share

        remaining_qty = tax_lot.remaining_quantity
        current_value = remaining_qty * current_price
        cost_basis = remaining_qty * tax_lot.cost_per_share
        unrealized_gain = current_value - cost_basis

        # Calculate tax savings from waiting
        if unrealized_gain > 0:
            stcg_tax = unrealized_gain * _stcg_rate(today)
            ltcg_tax = max(unrealized_gain - _ltcg_exemption(today), Decimal("0")) * _ltcg_rate(today)
            potential_savings = stcg_tax - ltcg_tax
        else:
            potential_savings = Decimal("0")

        near_ltcg.append(
            NearLTCGItem(
                symbol=security.symbol,
                quantity=int(remaining_qty),
                daysRemaining=days_to_ltcg,
                unrealizedGain=float(unrealized_gain),
                potentialSaving=float(potential_savings) if potential_savings > 0 else 0,
            )
        )

    # Sort by days remaining (soonest first)
    near_ltcg.sort(key=lambda x: x.daysRemaining)

    return near_ltcg
