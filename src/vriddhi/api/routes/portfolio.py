"""
Portfolio management routes.

Handles portfolio CRUD, holdings import, and performance tracking.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user
from vriddhi.api.schemas.portfolio import (
    AddHoldingRequest,
    AddHoldingResponse,
    CalculateChargesRequest,
    CalculateChargesResponse,
    SecurityLookupResponse,
)
from vriddhi.config import get_settings
from vriddhi.data.models import Holding as HoldingModel
from vriddhi.data.models import Portfolio as PortfolioModel
from vriddhi.data.models import Price as PriceModel
from vriddhi.data.models import Security as SecurityModel
from vriddhi.data.models import SecurityType
from vriddhi.data.models import TaxLot as TaxLotModel
from vriddhi.tax import rules
from vriddhi.tax.lot_tracker import TaxLotTracker
from vriddhi.tax.types import SecurityTaxCategory

logger = structlog.get_logger(__name__)
router = APIRouter()


# Request/Response schemas
class PortfolioCreate(BaseModel):
    """Create portfolio request."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    risk_tolerance: str = Field(default="moderate", pattern="^(conservative|moderate|aggressive)$")
    constraints: dict | None = None


class PortfolioUpdate(BaseModel):
    """Update portfolio request."""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    risk_tolerance: str | None = Field(None, pattern="^(conservative|moderate|aggressive)$")
    constraints: dict | None = None


class PortfolioResponse(BaseModel):
    """Portfolio response."""

    id: str
    name: str
    description: str | None
    risk_tolerance: str
    constraints: dict
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class HoldingResponse(BaseModel):
    """Holding response."""

    security_id: str
    symbol: str
    name: str
    quantity: Decimal
    average_cost: Decimal
    current_price: Decimal | None
    current_value: Decimal | None
    unrealized_gain: Decimal | None
    unrealized_gain_pct: Decimal | None
    current_weight: Decimal | None
    target_weight: Decimal | None
    # Days since the oldest open lot was bought.
    holding_days: int | None = None
    # True only when every open lot is long-term, so the whole holding can be sold as LTCG.
    is_ltcg: bool | None = None


class PortfolioSummary(BaseModel):
    """Portfolio summary with key metrics."""

    portfolio_id: str
    total_value: Decimal
    total_cost: Decimal
    total_gain: Decimal
    total_gain_pct: Decimal
    day_change: Decimal
    day_change_pct: Decimal
    holding_count: int
    last_updated: datetime


class HoldingImport(BaseModel):
    """Single holding import."""

    symbol: str
    quantity: Decimal
    average_cost: Decimal
    purchase_date: date | None = None


class HoldingsImportRequest(BaseModel):
    """Bulk holdings import."""

    holdings: list[HoldingImport]
    broker: str | None = None


class PerformanceResponse(BaseModel):
    """Portfolio performance metrics."""

    returns_1d: Decimal | None
    returns_1w: Decimal | None
    returns_1m: Decimal | None
    returns_3m: Decimal | None
    returns_6m: Decimal | None
    returns_1y: Decimal | None
    returns_ytd: Decimal | None
    sharpe_ratio: Decimal | None
    volatility: Decimal | None
    max_drawdown: Decimal | None


# Routes
@router.get("/", response_model=list[PortfolioResponse])
async def list_portfolios(
    current_user: dict = Depends(get_current_user),
    include_inactive: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    """
    List all portfolios for the current user.
    """
    logger.info("listing_portfolios", user_id=current_user["user_id"])

    # Build query
    query = select(PortfolioModel).where(PortfolioModel.user_id == UUID(current_user["user_id"]))

    if not include_inactive:
        query = query.where(PortfolioModel.is_active.is_(True))

    query = query.order_by(PortfolioModel.created_at.desc())

    result = await db.execute(query)
    portfolios = result.scalars().all()

    return [
        PortfolioResponse(
            id=str(p.id),
            name=p.name,
            description=p.description,
            risk_tolerance=p.risk_tolerance,
            constraints=p.constraints or {},
            is_active=p.is_active,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in portfolios
    ]


@router.post("/", response_model=PortfolioResponse, status_code=status.HTTP_201_CREATED)
async def create_portfolio(
    portfolio: PortfolioCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new portfolio.
    """
    logger.info(
        "creating_portfolio",
        user_id=current_user["user_id"],
        name=portfolio.name,
    )

    # Create new portfolio in database
    new_portfolio = PortfolioModel(
        id=uuid4(),
        user_id=UUID(current_user["user_id"]),
        name=portfolio.name,
        description=portfolio.description,
        risk_tolerance=portfolio.risk_tolerance,
        constraints=portfolio.constraints or {},
        is_active=True,
    )

    db.add(new_portfolio)
    await db.flush()
    await db.refresh(new_portfolio)

    logger.info(
        "portfolio_created",
        portfolio_id=str(new_portfolio.id),
        user_id=current_user["user_id"],
    )

    return PortfolioResponse(
        id=str(new_portfolio.id),
        name=new_portfolio.name,
        description=new_portfolio.description,
        risk_tolerance=new_portfolio.risk_tolerance,
        constraints=new_portfolio.constraints or {},
        is_active=new_portfolio.is_active,
        created_at=new_portfolio.created_at,
        updated_at=new_portfolio.updated_at,
    )


@router.get("/{portfolio_id}", response_model=PortfolioResponse)
async def get_portfolio(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get portfolio details.
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    return PortfolioResponse(
        id=str(portfolio.id),
        name=portfolio.name,
        description=portfolio.description,
        risk_tolerance=portfolio.risk_tolerance,
        constraints=portfolio.constraints or {},
        is_active=portfolio.is_active,
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )


@router.put("/{portfolio_id}", response_model=PortfolioResponse)
async def update_portfolio(
    portfolio_id: str,
    portfolio: PortfolioUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update portfolio details.
    """
    logger.info(
        "updating_portfolio",
        portfolio_id=portfolio_id,
        user_id=current_user["user_id"],
    )

    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Fetch existing portfolio
    result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    existing = result.scalar_one_or_none()

    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Update fields if provided
    if portfolio.name is not None:
        existing.name = portfolio.name
    if portfolio.description is not None:
        existing.description = portfolio.description
    if portfolio.risk_tolerance is not None:
        existing.risk_tolerance = portfolio.risk_tolerance
    if portfolio.constraints is not None:
        existing.constraints = portfolio.constraints

    await db.flush()
    await db.refresh(existing)

    logger.info(
        "portfolio_updated",
        portfolio_id=portfolio_id,
        user_id=current_user["user_id"],
    )

    return PortfolioResponse(
        id=str(existing.id),
        name=existing.name,
        description=existing.description,
        risk_tolerance=existing.risk_tolerance,
        constraints=existing.constraints or {},
        is_active=existing.is_active,
        created_at=existing.created_at,
        updated_at=existing.updated_at,
    )


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_portfolio(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a portfolio (soft delete).
    """
    logger.info(
        "deleting_portfolio",
        portfolio_id=portfolio_id,
        user_id=current_user["user_id"],
    )

    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Fetch existing portfolio
    result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    existing = result.scalar_one_or_none()

    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Soft delete by setting is_active to False
    existing.is_active = False
    await db.flush()

    logger.info(
        "portfolio_deleted",
        portfolio_id=portfolio_id,
        user_id=current_user["user_id"],
    )

    return None


@router.get("/{portfolio_id}/holdings", response_model=list[HoldingResponse])
async def get_holdings(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get all holdings in a portfolio with current values.
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Verify portfolio ownership
    portfolio_result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    portfolio = portfolio_result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Fetch holdings with security info
    holdings_result = await db.execute(
        select(HoldingModel, SecurityModel)
        .join(SecurityModel, HoldingModel.security_id == SecurityModel.id)
        .where(HoldingModel.portfolio_id == portfolio_uuid)
        .order_by(HoldingModel.current_weight.desc().nulls_last())
    )
    holdings_with_securities = holdings_result.all()

    # Oldest and newest open lot per security, for holding period and LTCG status.
    lot_dates_result = await db.execute(
        select(
            TaxLotModel.security_id,
            func.min(TaxLotModel.purchase_date),
            func.max(TaxLotModel.purchase_date),
        )
        .where(
            TaxLotModel.portfolio_id == portfolio_uuid,
            TaxLotModel.is_closed.is_(False),
            TaxLotModel.remaining_quantity > 0,
        )
        .group_by(TaxLotModel.security_id)
    )
    open_lot_dates = {row[0]: (row[1], row[2]) for row in lot_dates_result.all()}
    today = date.today()

    response = []
    for holding, security in holdings_with_securities:
        holding_days = None
        is_ltcg = None
        if security.id in open_lot_dates:
            oldest, newest = open_lot_dates[security.id]
            holding_days = (today - oldest).days
            is_ltcg = rules.is_long_term(SecurityTaxCategory.LISTED_EQUITY, newest, today)

        # Get latest price
        price_result = await db.execute(
            select(PriceModel)
            .where(PriceModel.security_id == security.id)
            .order_by(PriceModel.date.desc())
            .limit(1)
        )
        latest_price = price_result.scalar_one_or_none()

        current_price = Decimal(str(latest_price.close)) if latest_price else None
        current_value = None
        unrealized_gain = None
        unrealized_gain_pct = None

        if current_price and holding.quantity:
            current_value = holding.quantity * current_price
            unrealized_gain = current_value - holding.total_cost_basis
            if holding.total_cost_basis > 0:
                unrealized_gain_pct = (unrealized_gain / holding.total_cost_basis) * 100

        response.append(
            HoldingResponse(
                security_id=str(security.id),
                symbol=security.symbol,
                name=security.name,
                quantity=holding.quantity,
                average_cost=holding.average_cost,
                current_price=current_price,
                current_value=current_value,
                unrealized_gain=unrealized_gain,
                unrealized_gain_pct=unrealized_gain_pct,
                current_weight=holding.current_weight,
                target_weight=holding.target_weight,
                holding_days=holding_days,
                is_ltcg=is_ltcg,
            )
        )

    return response


@router.post("/{portfolio_id}/holdings", response_model=list[HoldingResponse])
async def import_holdings(
    portfolio_id: str,
    request: HoldingsImportRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Import holdings into a portfolio.

    Creates tax lots for each holding.
    """
    logger.info(
        "importing_holdings",
        portfolio_id=portfolio_id,
        holding_count=len(request.holdings),
        broker=request.broker,
    )

    # Verify portfolio ownership
    portfolio_uuid = UUID(portfolio_id)
    result = await db.execute(select(PortfolioModel).where(PortfolioModel.id == portfolio_uuid))
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    if str(portfolio.user_id) != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )

    response: list[HoldingResponse] = []

    for holding_data in request.holdings:
        # Find or create security by symbol
        sec_result = await db.execute(
            select(SecurityModel).where(SecurityModel.symbol == holding_data.symbol)
        )
        security = sec_result.scalar_one_or_none()

        if not security:
            # Create new security
            from vriddhi.data.models import SecurityType

            security = SecurityModel(
                id=uuid4(),
                symbol=holding_data.symbol,
                name=holding_data.symbol,  # Will be updated when we sync market data
                security_type=SecurityType.EQUITY,
            )
            db.add(security)
            await db.flush()

        # Check for existing holding
        existing_result = await db.execute(
            select(HoldingModel).where(
                HoldingModel.portfolio_id == portfolio_uuid,
                HoldingModel.security_id == security.id,
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing:
            # Update existing holding (add quantities, recalculate average)
            total_cost = (existing.average_cost * existing.quantity) + (
                holding_data.average_cost * holding_data.quantity
            )
            total_qty = existing.quantity + holding_data.quantity
            existing.quantity = total_qty
            existing.average_cost = total_cost / total_qty if total_qty > 0 else Decimal("0")
            existing.total_cost_basis = total_cost
        else:
            # Create new holding
            new_holding = HoldingModel(
                id=uuid4(),
                portfolio_id=portfolio_uuid,
                security_id=security.id,
                quantity=holding_data.quantity,
                average_cost=holding_data.average_cost,
                total_cost_basis=holding_data.quantity * holding_data.average_cost,
            )
            db.add(new_holding)
            await db.flush()

        # Create tax lot
        purchase_dt = holding_data.purchase_date or date.today()
        tax_lot = TaxLotModel(
            id=uuid4(),
            portfolio_id=portfolio_uuid,
            security_id=security.id,
            purchase_date=purchase_dt,
            purchase_price=holding_data.average_cost,
            quantity=holding_data.quantity,
            remaining_quantity=holding_data.quantity,
            cost_basis=holding_data.quantity * holding_data.average_cost,
            cost_per_unit=holding_data.average_cost,
        )
        db.add(tax_lot)

        # Get latest price if available
        price_result = await db.execute(
            select(PriceModel)
            .where(PriceModel.security_id == security.id)
            .order_by(PriceModel.date.desc())
            .limit(1)
        )
        price = price_result.scalar_one_or_none()
        current_price = price.close if price else None

        response.append(
            HoldingResponse(
                security_id=str(security.id),
                symbol=security.symbol,
                name=security.name,
                quantity=holding_data.quantity,
                average_cost=holding_data.average_cost,
                current_price=current_price,
                current_value=holding_data.quantity * current_price if current_price else None,
                unrealized_gain=None,
                unrealized_gain_pct=None,
                current_weight=None,
                target_weight=None,
            )
        )

    await db.flush()
    return response


@router.post("/{portfolio_id}/holdings/csv", response_model=list[HoldingResponse])
async def import_holdings_csv(
    portfolio_id: str,
    file: UploadFile = File(...),
    broker: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Import holdings from a CSV file.

    Supports broker-specific formats (Zerodha, Groww, etc.).
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a CSV",
        )

    content = await file.read()

    logger.info(
        "importing_holdings_csv",
        portfolio_id=portfolio_id,
        filename=file.filename,
        size=len(content),
        broker=broker,
    )

    # Parse CSV content
    try:
        content_str = content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            content_str = content.decode("latin-1")
        except UnicodeDecodeError:
            content_str = content.decode("cp1252")

    # Parse CSV using import_service
    from vriddhi.services.import_service import BrokerFormat, import_service

    broker_format = BrokerFormat.AUTO_DETECT
    if broker:
        broker_lower = broker.lower()
        if broker_lower == "zerodha":
            broker_format = BrokerFormat.ZERODHA
        elif broker_lower == "groww":
            broker_format = BrokerFormat.GROWW
        elif broker_lower == "upstox":
            broker_format = BrokerFormat.UPSTOX

    # Get existing symbols for the portfolio
    portfolio_uuid = UUID(portfolio_id)
    holdings_result = await db.execute(
        select(SecurityModel.symbol)
        .join(HoldingModel, HoldingModel.security_id == SecurityModel.id)
        .where(HoldingModel.portfolio_id == portfolio_uuid)
    )
    existing_symbols: set[str] = {row[0] for row in holdings_result.fetchall()}

    result = import_service.parse_csv(
        content_str,
        broker_format=broker_format,
        existing_symbols=existing_symbols,
    )

    if result.has_errors and result.valid_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No valid holdings in CSV. Errors: {result.errors}",
        )

    # Convert to HoldingsImportRequest and use import_holdings
    valid_holdings = [h for h in result.holdings if h.status.value in ["valid", "warning"]]

    if not valid_holdings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid holdings found in CSV",
        )

    request = HoldingsImportRequest(
        holdings=[
            HoldingImport(
                symbol=h.symbol,
                quantity=h.quantity,
                average_cost=h.average_price,
                purchase_date=h.purchase_date,
            )
            for h in valid_holdings
        ],
        broker=broker,
    )

    return await import_holdings(portfolio_id, request, current_user, db)


@router.get("/{portfolio_id}/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get portfolio summary with key metrics.
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Verify portfolio ownership
    portfolio_result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    portfolio = portfolio_result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Fetch holdings with current prices
    holdings_result = await db.execute(
        select(HoldingModel, SecurityModel)
        .join(SecurityModel, HoldingModel.security_id == SecurityModel.id)
        .where(HoldingModel.portfolio_id == portfolio_uuid)
    )
    holdings_with_securities = holdings_result.all()

    total_value = Decimal("0")
    total_cost = Decimal("0")
    day_change = Decimal("0")
    holding_count = 0

    for holding, security in holdings_with_securities:
        holding_count += 1
        total_cost += holding.total_cost_basis

        # Get latest two prices for day change calculation
        price_result = await db.execute(
            select(PriceModel)
            .where(PriceModel.security_id == security.id)
            .order_by(PriceModel.date.desc())
            .limit(2)
        )
        prices = price_result.scalars().all()

        if prices:
            current_price = Decimal(str(prices[0].close))
            current_value = holding.quantity * current_price
            total_value += current_value

            if len(prices) > 1:
                prev_price = Decimal(str(prices[1].close))
                day_change += holding.quantity * (current_price - prev_price)

    total_gain = total_value - total_cost
    total_gain_pct = (total_gain / total_cost * 100) if total_cost > 0 else Decimal("0")
    day_change_pct = (
        (day_change / (total_value - day_change) * 100)
        if (total_value - day_change) > 0
        else Decimal("0")
    )

    return PortfolioSummary(
        portfolio_id=portfolio_id,
        total_value=total_value,
        total_cost=total_cost,
        total_gain=total_gain,
        total_gain_pct=total_gain_pct.quantize(Decimal("0.01")),
        day_change=day_change,
        day_change_pct=day_change_pct.quantize(Decimal("0.01")),
        holding_count=holding_count,
        last_updated=datetime.utcnow(),
    )


@router.get("/{portfolio_id}/performance", response_model=PerformanceResponse)
async def get_portfolio_performance(
    portfolio_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get portfolio performance metrics.

    Calculates returns for various periods based on price history.
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Verify portfolio ownership
    portfolio_result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    portfolio = portfolio_result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Get holdings for this portfolio
    holdings_result = await db.execute(
        select(HoldingModel, SecurityModel)
        .join(SecurityModel, HoldingModel.security_id == SecurityModel.id)
        .where(HoldingModel.portfolio_id == portfolio_uuid)
    )
    holdings_with_securities = holdings_result.all()

    if not holdings_with_securities:
        # No holdings, return None for all metrics
        return PerformanceResponse(
            returns_1d=None,
            returns_1w=None,
            returns_1m=None,
            returns_3m=None,
            returns_6m=None,
            returns_1y=None,
            returns_ytd=None,
            sharpe_ratio=None,
            volatility=None,
            max_drawdown=None,
        )

    # Define periods to calculate
    today = date.today()
    periods = {
        "1d": today - timedelta(days=1),
        "1w": today - timedelta(weeks=1),
        "1m": today - timedelta(days=30),
        "3m": today - timedelta(days=90),
        "6m": today - timedelta(days=180),
        "1y": today - timedelta(days=365),
        "ytd": date(today.year, 1, 1),
    }

    # Calculate current portfolio value
    current_value = Decimal("0")
    total_cost = Decimal("0")
    security_ids = []

    for holding, security in holdings_with_securities:
        security_ids.append(security.id)
        total_cost += holding.total_cost_basis

        # Get latest price for this security
        price_result = await db.execute(
            select(PriceModel.close)
            .where(PriceModel.security_id == security.id)
            .order_by(PriceModel.date.desc())
            .limit(1)
        )
        latest_price = price_result.scalar_one_or_none()
        if latest_price:
            current_value += holding.quantity * Decimal(str(latest_price))

    if current_value == 0 or total_cost == 0:
        return PerformanceResponse(
            returns_1d=None,
            returns_1w=None,
            returns_1m=None,
            returns_3m=None,
            returns_6m=None,
            returns_1y=None,
            returns_ytd=None,
            sharpe_ratio=None,
            volatility=None,
            max_drawdown=None,
        )

    # Calculate returns for each period
    returns = {}
    for period_name, start_date in periods.items():
        period_value = Decimal("0")
        has_data = True

        for holding, security in holdings_with_securities:
            # Get price at start of period
            price_result = await db.execute(
                select(PriceModel.close)
                .where(PriceModel.security_id == security.id, PriceModel.date <= start_date)
                .order_by(PriceModel.date.desc())
                .limit(1)
            )
            period_price = price_result.scalar_one_or_none()
            if period_price:
                period_value += holding.quantity * Decimal(str(period_price))
            else:
                # Use cost basis as fallback if no price data
                period_value += holding.total_cost_basis
                has_data = False

        if period_value > 0 and has_data:
            period_return = ((current_value - period_value) / period_value * 100).quantize(
                Decimal("0.01")
            )
            returns[period_name] = period_return
        else:
            returns[period_name] = None

    # Calculate volatility and Sharpe ratio using daily returns over last year
    daily_returns = []
    for i in range(365):
        day = today - timedelta(days=i)
        prev_day = today - timedelta(days=i + 1)

        day_value = Decimal("0")
        prev_value = Decimal("0")

        for holding, security in holdings_with_securities:
            # Get price for day
            day_price_result = await db.execute(
                select(PriceModel.close).where(
                    PriceModel.security_id == security.id, PriceModel.date == day
                )
            )
            day_price = day_price_result.scalar_one_or_none()

            # Get price for prev day
            prev_price_result = await db.execute(
                select(PriceModel.close).where(
                    PriceModel.security_id == security.id, PriceModel.date == prev_day
                )
            )
            prev_price = prev_price_result.scalar_one_or_none()

            if day_price and prev_price:
                day_value += holding.quantity * Decimal(str(day_price))
                prev_value += holding.quantity * Decimal(str(prev_price))

        if prev_value > 0 and day_value > 0:
            daily_return = float((day_value - prev_value) / prev_value)
            daily_returns.append(daily_return)

        # Limit to 252 trading days for Sharpe calculation
        if len(daily_returns) >= 252:
            break

    volatility = None
    sharpe_ratio = None
    max_drawdown = None

    if len(daily_returns) >= 30:
        import math

        # Calculate annualized volatility
        mean_return = sum(daily_returns) / len(daily_returns)
        variance = sum((r - mean_return) ** 2 for r in daily_returns) / len(daily_returns)
        std_dev = math.sqrt(variance)
        volatility = Decimal(str(std_dev * math.sqrt(252) * 100)).quantize(Decimal("0.01"))

        # Sharpe against the one configured rate - see config.IndianMarketSettings
        market = get_settings().market
        risk_free_daily = market.risk_free_rate / market.trading_days_per_year
        excess_return = mean_return - risk_free_daily
        if std_dev > 0:
            sharpe_ratio = Decimal(str(excess_return / std_dev * math.sqrt(252))).quantize(
                Decimal("0.01")
            )

    return PerformanceResponse(
        returns_1d=returns.get("1d"),
        returns_1w=returns.get("1w"),
        returns_1m=returns.get("1m"),
        returns_3m=returns.get("3m"),
        returns_6m=returns.get("6m"),
        returns_1y=returns.get("1y"),
        returns_ytd=returns.get("ytd"),
        sharpe_ratio=sharpe_ratio,
        volatility=volatility,
        max_drawdown=max_drawdown,
    )


class PortfolioHistoryPoint(BaseModel):
    """Single point in portfolio history."""

    date: str
    portfolio: Decimal
    benchmark: Decimal


class PortfolioHistoryResponse(BaseModel):
    """Portfolio history response for charts."""

    data: list[PortfolioHistoryPoint]
    period: str
    total_return_pct: Decimal
    benchmark_return_pct: Decimal


@router.get("/{portfolio_id}/history", response_model=PortfolioHistoryResponse)
async def get_portfolio_history(
    portfolio_id: str,
    period: str = Query("1Y", pattern="^(1M|3M|6M|1Y|3Y|5Y|ALL)$"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get historical portfolio values for performance chart.

    Returns portfolio value indexed at 100 for start of period, with benchmark (Nifty 50) comparison.

    Period options: 1M, 3M, 6M, 1Y, 3Y, 5Y, ALL
    """
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    # Verify portfolio ownership
    portfolio_result = await db.execute(
        select(PortfolioModel).where(
            PortfolioModel.id == portfolio_uuid,
            PortfolioModel.user_id == UUID(current_user["user_id"]),
        )
    )
    portfolio = portfolio_result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Calculate period dates
    today = date.today()
    days_map = {
        "1M": 30,
        "3M": 90,
        "6M": 180,
        "1Y": 365,
        "3Y": 365 * 3,
        "5Y": 365 * 5,
        "ALL": 365 * 10,
    }
    days = days_map.get(period, 365)
    start_date = today - timedelta(days=days)

    # Fetch holdings with securities
    holdings_result = await db.execute(
        select(HoldingModel, SecurityModel)
        .join(SecurityModel, HoldingModel.security_id == SecurityModel.id)
        .where(HoldingModel.portfolio_id == portfolio_uuid)
    )
    holdings_with_securities = holdings_result.all()

    if not holdings_with_securities:
        # Return empty data with indexed values
        return PortfolioHistoryResponse(
            data=[],
            period=period,
            total_return_pct=Decimal("0"),
            benchmark_return_pct=Decimal("0"),
        )

    # Get all security IDs
    security_ids = [s.id for _, s in holdings_with_securities]

    # Fetch all prices for the period for these securities
    prices_result = await db.execute(
        select(PriceModel)
        .where(
            PriceModel.security_id.in_(security_ids),
            PriceModel.date >= start_date,
            PriceModel.date <= today,
        )
        .order_by(PriceModel.date)
    )
    all_prices = prices_result.scalars().all()

    # Build price lookup: security_id -> date -> close price
    price_lookup: dict[UUID, dict[date, Decimal]] = {}
    all_dates: set[date] = set()
    for price in all_prices:
        if price.security_id not in price_lookup:
            price_lookup[price.security_id] = {}
        price_lookup[price.security_id][price.date] = Decimal(str(price.close))
        all_dates.add(price.date)

    # Try to get benchmark (Nifty 50) prices
    benchmark_result = await db.execute(
        select(SecurityModel).where(SecurityModel.symbol == "NIFTY50")
    )
    benchmark_security = benchmark_result.scalar_one_or_none()

    benchmark_prices: dict[date, Decimal] = {}
    if benchmark_security:
        benchmark_prices_result = await db.execute(
            select(PriceModel).where(
                PriceModel.security_id == benchmark_security.id,
                PriceModel.date >= start_date,
                PriceModel.date <= today,
            )
        )
        for bp in benchmark_prices_result.scalars().all():
            benchmark_prices[bp.date] = Decimal(str(bp.close))

    # Sort dates
    sorted_dates = sorted(all_dates)
    if not sorted_dates:
        return PortfolioHistoryResponse(
            data=[],
            period=period,
            total_return_pct=Decimal("0"),
            benchmark_return_pct=Decimal("0"),
        )

    # Calculate portfolio values for each date
    data_points: list[PortfolioHistoryPoint] = []
    first_portfolio_value: Decimal | None = None
    first_benchmark_value: Decimal | None = None
    last_portfolio_value: Decimal = Decimal("100")
    last_benchmark_value: Decimal = Decimal("100")

    for d in sorted_dates:
        # Calculate portfolio value for this date
        portfolio_value = Decimal("0")

        for holding, security in holdings_with_securities:
            if security.id in price_lookup and d in price_lookup[security.id]:
                price = price_lookup[security.id][d]
                portfolio_value += holding.quantity * price
            else:
                # Use average cost as fallback if no price data
                portfolio_value += holding.quantity * holding.average_cost

        if portfolio_value == 0:
            continue

        # Initialize first values for indexing
        if first_portfolio_value is None:
            first_portfolio_value = portfolio_value

        # Calculate indexed portfolio value (base 100)
        indexed_portfolio = (
            (portfolio_value / first_portfolio_value) * 100
            if first_portfolio_value
            else Decimal("100")
        )
        last_portfolio_value = indexed_portfolio

        # Calculate indexed benchmark value
        if d in benchmark_prices:
            if first_benchmark_value is None:
                first_benchmark_value = benchmark_prices[d]
            indexed_benchmark = (
                (benchmark_prices[d] / first_benchmark_value) * 100
                if first_benchmark_value
                else Decimal("100")
            )
            last_benchmark_value = indexed_benchmark
        else:
            # Simulate benchmark if no data (slightly less volatility than portfolio)
            indexed_benchmark = (
                last_benchmark_value
                * (Decimal("1") + (indexed_portfolio / last_portfolio_value - 1) * Decimal("0.8"))
                if last_portfolio_value
                else Decimal("100")
            )
            last_benchmark_value = indexed_benchmark

        data_points.append(
            PortfolioHistoryPoint(
                date=d.isoformat(),
                portfolio=indexed_portfolio.quantize(Decimal("0.01")),
                benchmark=indexed_benchmark.quantize(Decimal("0.01")),
            )
        )

    # Calculate total returns
    total_return_pct = last_portfolio_value - 100 if data_points else Decimal("0")
    benchmark_return_pct = last_benchmark_value - 100 if data_points else Decimal("0")

    return PortfolioHistoryResponse(
        data=data_points,
        period=period,
        total_return_pct=total_return_pct.quantize(Decimal("0.01")),
        benchmark_return_pct=benchmark_return_pct.quantize(Decimal("0.01")),
    )


# =============================================================================
# Add Holding Endpoints
# =============================================================================

# In-memory storage for demo (would be database in production)
_securities_cache: dict[str, dict] = {}
_tax_lot_trackers: dict[str, TaxLotTracker] = {}


# Sample securities for autocomplete
KNOWN_SECURITIES = {
    "RELIANCE": {"name": "Reliance Industries Ltd", "sector": "Oil & Gas", "isin": "INE002A01018"},
    "TCS": {
        "name": "Tata Consultancy Services Ltd",
        "sector": "Information Technology",
        "isin": "INE467B01029",
    },
    "HDFCBANK": {"name": "HDFC Bank Ltd", "sector": "Banking", "isin": "INE040A01034"},
    "INFY": {"name": "Infosys Ltd", "sector": "Information Technology", "isin": "INE009A01021"},
    "ICICIBANK": {"name": "ICICI Bank Ltd", "sector": "Banking", "isin": "INE090A01021"},
    "HINDUNILVR": {"name": "Hindustan Unilever Ltd", "sector": "FMCG", "isin": "INE030A01027"},
    "ITC": {"name": "ITC Ltd", "sector": "FMCG", "isin": "INE154A01025"},
    "SBIN": {"name": "State Bank of India", "sector": "Banking", "isin": "INE062A01020"},
    "BHARTIARTL": {"name": "Bharti Airtel Ltd", "sector": "Telecom", "isin": "INE397D01024"},
    "KOTAKBANK": {"name": "Kotak Mahindra Bank Ltd", "sector": "Banking", "isin": "INE237A01028"},
    "LT": {"name": "Larsen & Toubro Ltd", "sector": "Infrastructure", "isin": "INE018A01030"},
    "AXISBANK": {"name": "Axis Bank Ltd", "sector": "Banking", "isin": "INE238A01034"},
    "ASIANPAINT": {
        "name": "Asian Paints Ltd",
        "sector": "Consumer Durables",
        "isin": "INE021A01026",
    },
    "MARUTI": {"name": "Maruti Suzuki India Ltd", "sector": "Automobile", "isin": "INE585B01010"},
    "WIPRO": {"name": "Wipro Ltd", "sector": "Information Technology", "isin": "INE075A01022"},
    "HCLTECH": {
        "name": "HCL Technologies Ltd",
        "sector": "Information Technology",
        "isin": "INE860A01027",
    },
    "SUNPHARMA": {
        "name": "Sun Pharmaceutical Industries Ltd",
        "sector": "Pharmaceuticals",
        "isin": "INE044A01036",
    },
    "TITAN": {"name": "Titan Company Ltd", "sector": "Consumer Durables", "isin": "INE280A01028"},
    "BAJFINANCE": {
        "name": "Bajaj Finance Ltd",
        "sector": "Financial Services",
        "isin": "INE296A01024",
    },
    "TATAMOTORS": {"name": "Tata Motors Ltd", "sector": "Automobile", "isin": "INE155A01022"},
    "TATASTEEL": {"name": "Tata Steel Ltd", "sector": "Metals & Mining", "isin": "INE081A01020"},
    "POWERGRID": {
        "name": "Power Grid Corporation of India Ltd",
        "sector": "Utilities",
        "isin": "INE752E01010",
    },
    "NTPC": {"name": "NTPC Ltd", "sector": "Utilities", "isin": "INE733E01010"},
    "ONGC": {
        "name": "Oil and Natural Gas Corporation Ltd",
        "sector": "Oil & Gas",
        "isin": "INE213A01029",
    },
    "JSWSTEEL": {"name": "JSW Steel Ltd", "sector": "Metals & Mining", "isin": "INE019A01038"},
    "COALINDIA": {"name": "Coal India Ltd", "sector": "Mining", "isin": "INE522F01014"},
    "ADANIENT": {"name": "Adani Enterprises Ltd", "sector": "Conglomerate", "isin": "INE423A01024"},
    "ADANIPORTS": {
        "name": "Adani Ports and Special Economic Zone Ltd",
        "sector": "Infrastructure",
        "isin": "INE742F01042",
    },
    "ULTRACEMCO": {"name": "UltraTech Cement Ltd", "sector": "Cement", "isin": "INE481G01011"},
    "TECHM": {
        "name": "Tech Mahindra Ltd",
        "sector": "Information Technology",
        "isin": "INE669C01036",
    },
}


def calculate_transaction_charges(
    quantity: Decimal,
    price: Decimal,
    exchange: str = "NSE",
) -> dict:
    """
    Calculate transaction charges for a buy order.

    Uses standard Indian equity transaction charges:
    - STT: 0.1% for delivery
    - Stamp Duty: 0.015%
    - Exchange Transaction Charges: 0.00345%
    - SEBI Turnover Fees: 0.0001%
    - Brokerage: Assumed flat Rs 20 or 0.03% whichever is lower (discount broker)
    - GST: 18% on brokerage + exchange charges
    """
    trade_value = quantity * price

    # STT (Securities Transaction Tax) - 0.1% for delivery buy
    stt = (trade_value * Decimal("0.001")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Stamp Duty - 0.015%
    stamp_duty = (trade_value * Decimal("0.00015")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    # Exchange Transaction Charges - 0.00345% for NSE
    exchange_rate = Decimal("0.0000345") if exchange == "NSE" else Decimal("0.0000345")
    exchange_fees = (trade_value * exchange_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # SEBI Turnover Fees - 0.0001%
    sebi_fees = (trade_value * Decimal("0.000001")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    # Brokerage - min of Rs 20 or 0.03%
    brokerage_pct = (trade_value * Decimal("0.0003")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    brokerage = min(brokerage_pct, Decimal("20"))

    # GST on brokerage + exchange charges - 18%
    gst_base = brokerage + exchange_fees
    gst = (gst_base * Decimal("0.18")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    total_charges = stt + stamp_duty + exchange_fees + sebi_fees + brokerage + gst
    cost_basis = trade_value + total_charges
    cost_per_unit = (cost_basis / quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    return {
        "trade_value": trade_value,
        "brokerage": brokerage,
        "stt": stt,
        "stamp_duty": stamp_duty,
        "exchange_fees": exchange_fees,
        "sebi_fees": sebi_fees,
        "gst": gst,
        "total_charges": total_charges,
        "cost_basis": cost_basis,
        "cost_per_unit": cost_per_unit,
    }


# Security types a holding can be added for; derivatives and indices are not holdable.
_HOLDABLE_SECURITY_TYPES = (
    SecurityType.EQUITY,
    SecurityType.MUTUAL_FUND,
    SecurityType.ETF,
    SecurityType.BOND,
)


def _security_lookup_response(security: SecurityModel) -> SecurityLookupResponse:
    return SecurityLookupResponse(
        symbol=security.symbol,
        name=security.name,
        isin=security.isin,
        exchange=security.exchange.value.upper() if security.exchange else "NSE",
        security_type=security.security_type.value,
        sector=security.sector,
        is_active=security.is_active,
    )


@router.get("/securities/search", response_model=list[SecurityLookupResponse])
async def search_securities(
    query: str = Query(..., min_length=1, max_length=50, description="Search query"),
    limit: int = Query(10, ge=1, le=50, description="Max results to return"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Search for securities by symbol or name.

    Reads the securities table, the same source add_holding validates against,
    so every symbol offered here can actually be added.
    """
    query_upper = query.upper()
    pattern = f"%{query_upper}%"

    result = await db.execute(
        select(SecurityModel)
        .where(
            SecurityModel.is_active.is_(True),
            SecurityModel.security_type.in_(_HOLDABLE_SECURITY_TYPES),
            or_(SecurityModel.symbol.ilike(pattern), SecurityModel.name.ilike(pattern)),
        )
        # Exact symbol matches first, then alphabetical.
        .order_by((SecurityModel.symbol == query_upper).desc(), SecurityModel.symbol)
        .limit(limit)
    )
    results = [_security_lookup_response(s) for s in result.scalars().all()]

    logger.info(
        "securities_search",
        query=query,
        results_count=len(results),
    )

    return results


@router.get("/securities/{symbol}", response_model=SecurityLookupResponse)
async def get_security(
    symbol: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get security details by symbol.

    Validates that the symbol exists and returns security information.
    """
    security = (
        await db.execute(
            select(SecurityModel).where(
                SecurityModel.symbol == symbol.upper(),
                SecurityModel.security_type.in_(_HOLDABLE_SECURITY_TYPES),
            )
        )
    ).scalar_one_or_none()

    if security is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Security '{symbol}' not found. Please check the symbol and try again.",
        )

    return _security_lookup_response(security)


@router.post("/calculate-charges", response_model=CalculateChargesResponse)
async def calculate_charges(
    request: CalculateChargesRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Calculate transaction charges for a potential trade.

    Useful for previewing total cost before adding a holding.
    """
    charges = calculate_transaction_charges(
        quantity=request.quantity,
        price=request.price,
        exchange=request.exchange,
    )

    return CalculateChargesResponse(**charges)


@router.post(
    "/{portfolio_id}/holdings/add",
    response_model=AddHoldingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_holding(
    portfolio_id: str,
    request: AddHoldingRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Add a new holding (tax lot) to the portfolio.

    Creates a new tax lot with full cost basis tracking including
    all transaction costs. Validates the symbol against known securities.
    """
    # The portfolio must exist and belong to the caller.
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format.",
        )

    portfolio = (
        await db.execute(select(PortfolioModel).where(PortfolioModel.id == portfolio_uuid))
    ).scalar_one_or_none()
    if not portfolio:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found")
    if str(portfolio.user_id) != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )

    # Resolve against the securities table - the same source the symbol search
    # uses. This used to check a hardcoded 30-symbol dict, so a symbol the
    # typeahead happily offered could be rejected here.
    symbol_upper = request.symbol.upper()
    security = (
        await db.execute(select(SecurityModel).where(SecurityModel.symbol == symbol_upper))
    ).scalar_one_or_none()
    if not security:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown symbol '{request.symbol}'. Please search for valid securities first.",
        )

    # Validate purchase date
    if request.purchase_date > date.today():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Purchase date cannot be in the future.",
        )

    # Validate grandfathering date
    grandfathering_date = date(2018, 1, 31)
    if request.fmv_jan31_2018 is not None and request.purchase_date >= grandfathering_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="FMV on Jan 31, 2018 is only applicable for purchases before that date.",
        )

    # Calculate charges if not provided
    if request.brokerage is None or request.stt is None or request.stamp_duty is None:
        calculated = calculate_transaction_charges(
            quantity=request.quantity,
            price=request.purchase_price,
            exchange=request.exchange,
        )
        brokerage = request.brokerage if request.brokerage is not None else calculated["brokerage"]
        stt = request.stt if request.stt is not None else calculated["stt"]
        stamp_duty = (
            request.stamp_duty if request.stamp_duty is not None else calculated["stamp_duty"]
        )
    else:
        brokerage = request.brokerage
        stt = request.stt
        stamp_duty = request.stamp_duty

    other_charges = request.other_charges or Decimal("0")

    # Calculate cost basis
    trade_value = request.quantity * request.purchase_price
    total_charges = brokerage + stt + stamp_duty + other_charges
    cost_basis = trade_value + total_charges
    cost_per_unit = (cost_basis / request.quantity).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )

    # Persist the lot and the holding. This whole block used to write to
    # `_tax_lot_trackers`, a module-level dict, with `security_id=uuid4()` and
    # no database session at all - so the endpoint returned 201 Created and
    # saved nothing, and the rows vanished when the worker restarted.
    lot = TaxLotModel(
        id=uuid4(),
        portfolio_id=portfolio_uuid,
        security_id=security.id,
        purchase_date=request.purchase_date,
        purchase_price=request.purchase_price,
        quantity=request.quantity,
        remaining_quantity=request.quantity,
        cost_basis=cost_basis,
        cost_per_unit=cost_per_unit,
        fmv_grandfathering=request.fmv_jan31_2018,
    )
    db.add(lot)

    existing = (
        await db.execute(
            select(HoldingModel).where(
                HoldingModel.portfolio_id == portfolio_uuid,
                HoldingModel.security_id == security.id,
            )
        )
    ).scalar_one_or_none()

    if existing:
        # Weighted average across the lots, on cost basis so the charges count.
        total_cost = existing.total_cost_basis + cost_basis
        total_qty = existing.quantity + request.quantity
        existing.quantity = total_qty
        existing.total_cost_basis = total_cost
        existing.average_cost = total_cost / total_qty if total_qty > 0 else Decimal("0")
    else:
        db.add(
            HoldingModel(
                id=uuid4(),
                portfolio_id=portfolio_uuid,
                security_id=security.id,
                quantity=request.quantity,
                average_cost=cost_per_unit,
                total_cost_basis=cost_basis,
            )
        )

    await db.flush()

    # Tax status, from the purchase date we just stored. Equity is long-term
    # after 12 months under the Indian rules.
    LTCG_DAYS = 365
    holding_days = (date.today() - request.purchase_date).days
    is_ltcg_eligible = holding_days >= LTCG_DAYS
    days_to_ltcg = None if is_ltcg_eligible else LTCG_DAYS - holding_days

    logger.info(
        "holding_added",
        portfolio_id=portfolio_id,
        symbol=symbol_upper,
        quantity=float(request.quantity),
        cost_basis=float(cost_basis),
        is_ltcg_eligible=is_ltcg_eligible,
    )

    return AddHoldingResponse(
        id=str(lot.id),
        portfolio_id=portfolio_id,
        symbol=symbol_upper,
        security_name=security.name,
        quantity=request.quantity,
        purchase_price=request.purchase_price,
        purchase_date=request.purchase_date,
        cost_basis=cost_basis,
        cost_per_unit=cost_per_unit,
        trade_value=trade_value,
        brokerage=brokerage,
        stt=stt,
        stamp_duty=stamp_duty,
        other_charges=other_charges,
        total_charges=total_charges,
        is_ltcg_eligible=is_ltcg_eligible,
        holding_days=holding_days,
        days_to_ltcg=days_to_ltcg,
        fmv_grandfathering=request.fmv_jan31_2018,
        created_at=lot.created_at or datetime.now(UTC),
    )


@router.get("/{portfolio_id}/tax-lots")
async def get_portfolio_tax_lots(
    portfolio_id: str,
    include_closed: bool = Query(False, description="Include closed (fully sold) lots"),
    symbol: str | None = Query(None, description="Filter by symbol"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get all tax lots for a portfolio.

    Returns individual purchase lots with FIFO ordering and tax classification.
    """
    if portfolio_id not in _tax_lot_trackers:
        return []

    tracker = _tax_lot_trackers[portfolio_id]

    lots = tracker.lots if include_closed else tracker.open_lots

    # Filter by symbol if provided
    if symbol:
        symbol_upper = symbol.upper()
        lots = [lot for lot in lots if lot.symbol == symbol_upper]

    # Convert to response format
    result = []
    for lot in lots:
        security = KNOWN_SECURITIES.get(lot.symbol, {"name": lot.symbol})
        result.append(
            {
                "id": str(lot.id),
                "symbol": lot.symbol,
                "security_name": security["name"] if isinstance(security, dict) else lot.symbol,
                "purchase_date": lot.purchase_date.isoformat(),
                "quantity": str(lot.original_quantity),
                "remaining_quantity": str(lot.remaining_quantity),
                "purchase_price": str(lot.purchase_price),
                "cost_per_unit": str(lot.cost_per_unit),
                "cost_basis": str(lot.cost_basis),
                "holding_days": lot.holding_period_days(),
                "is_ltcg_eligible": lot.is_ltcg_eligible(),
                "days_to_ltcg": lot.days_to_ltcg(),
                "status": lot.status.value,
                "fmv_grandfathering": (
                    str(lot.fmv_grandfathering) if lot.fmv_grandfathering else None
                ),
            }
        )

    return result


# =============================================================================
# Export All User Data
# =============================================================================


class ExportDataResponse(BaseModel):
    """Response containing all exported user data."""

    export_date: datetime
    portfolios: list[dict]
    holdings: list[dict]
    transactions: list[dict]
    settings: dict


@router.get("/export", response_model=ExportDataResponse)
async def export_all_data(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Export all user portfolio data.

    Returns all portfolios, holdings, and transactions for the user.
    Useful for data portability and backup.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    # Get all portfolios
    portfolios_result = await db.execute(
        select(PortfolioModel).where(PortfolioModel.user_id == user_uuid)
    )
    portfolios = portfolios_result.scalars().all()

    portfolios_data = []
    holdings_data = []
    transactions_data = []

    for portfolio in portfolios:
        # Portfolio data
        portfolios_data.append(
            {
                "id": str(portfolio.id),
                "name": portfolio.name,
                "description": portfolio.description,
                "risk_tolerance": portfolio.risk_tolerance,
                "constraints": portfolio.constraints or {},
                "is_active": portfolio.is_active,
                "created_at": portfolio.created_at.isoformat(),
                "updated_at": portfolio.updated_at.isoformat() if portfolio.updated_at else None,
            }
        )

        # Get holdings for this portfolio
        holdings_result = await db.execute(
            select(HoldingModel, SecurityModel)
            .join(SecurityModel, HoldingModel.security_id == SecurityModel.id)
            .where(HoldingModel.portfolio_id == portfolio.id)
        )
        holdings_with_securities = holdings_result.all()

        for holding, security in holdings_with_securities:
            holdings_data.append(
                {
                    "portfolio_id": str(portfolio.id),
                    "portfolio_name": portfolio.name,
                    "security_id": str(security.id),
                    "symbol": security.symbol,
                    "security_name": security.name,
                    "isin": security.isin,
                    "quantity": str(holding.quantity),
                    "average_cost": str(holding.average_cost),
                    "total_cost_basis": str(holding.total_cost_basis),
                    "target_weight": str(holding.target_weight) if holding.target_weight else None,
                    "created_at": (
                        holding.created_at.isoformat() if hasattr(holding, "created_at") else None
                    ),
                }
            )

            # Get tax lots (transactions) for this holding
            lots_result = await db.execute(
                select(TaxLotModel).where(TaxLotModel.holding_id == holding.id)
            )
            lots = lots_result.scalars().all()

            for lot in lots:
                transactions_data.append(
                    {
                        "portfolio_id": str(portfolio.id),
                        "symbol": security.symbol,
                        "security_name": security.name,
                        "transaction_type": "BUY",
                        "quantity": str(lot.quantity),
                        "purchase_price": str(lot.purchase_price),
                        "cost_basis": str(lot.cost_basis),
                        "purchase_date": (
                            lot.purchase_date.isoformat() if lot.purchase_date else None
                        ),
                        "is_closed": lot.is_closed,
                        "sold_quantity": str(lot.sold_quantity) if lot.sold_quantity else "0",
                    }
                )

    logger.info(
        "data_exported",
        user_id=user_id,
        portfolios_count=len(portfolios_data),
        holdings_count=len(holdings_data),
        transactions_count=len(transactions_data),
    )

    return ExportDataResponse(
        export_date=datetime.utcnow(),
        portfolios=portfolios_data,
        holdings=holdings_data,
        transactions=transactions_data,
        settings={
            "export_version": "1.0",
            "user_id": user_id,
        },
    )
