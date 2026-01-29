"""
Markets API routes.

Handles market data, stock/mutual fund browsing, watchlists,
and market overview functionality.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from tensor_portfolio.api.dependencies import get_db
from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.data.models import FIIDIIFlow as FIIDIIFlowModel
from tensor_portfolio.data.models import MutualFundNAV as MutualFundNAVModel
from tensor_portfolio.data.models import Price as PriceModel
from tensor_portfolio.data.models import Security as SecurityModel
from tensor_portfolio.data.models import SecurityType
from tensor_portfolio.data.models import Watchlist as WatchlistModel
from tensor_portfolio.data.models import WatchlistItem as WatchlistItemModel
from tensor_portfolio.data.models import WatchlistItemType

logger = structlog.get_logger(__name__)
router = APIRouter()


# ============================================================================
# Response Schemas
# ============================================================================


class MarketStatusResponse(BaseModel):
    """Market status response."""

    market: str
    status: Literal["open", "closed", "pre_open", "post_close"]
    timestamp: datetime
    message: str | None = None


class IndexQuote(BaseModel):
    """Index quote data."""

    symbol: str
    name: str
    last_price: Decimal
    change: Decimal
    change_percent: Decimal
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    prev_close: Decimal | None = None
    timestamp: datetime | None = None


class StockQuote(BaseModel):
    """Stock quote data."""

    symbol: str
    name: str
    exchange: str | None = None
    last_price: Decimal
    change: Decimal
    change_percent: Decimal
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    prev_close: Decimal | None = None
    volume: int | None = None
    market_cap: Decimal | None = None
    pe_ratio: Decimal | None = None
    sector: str | None = None
    industry: str | None = None
    timestamp: datetime | None = None


class StockSearchResult(BaseModel):
    """Stock search result."""

    symbol: str
    name: str
    exchange: str | None = None
    security_type: str
    sector: str | None = None
    market_cap_category: str | None = None


class StockDetail(BaseModel):
    """Detailed stock information."""

    symbol: str
    name: str
    isin: str | None = None
    exchange: str | None = None
    security_type: str
    sector: str | None = None
    industry: str | None = None
    market_cap_category: str | None = None
    lot_size: int
    is_fo_enabled: bool
    listing_date: date | None = None
    # Quote data
    last_price: Decimal | None = None
    change: Decimal | None = None
    change_percent: Decimal | None = None
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    volume: int | None = None
    week_52_high: Decimal | None = None
    week_52_low: Decimal | None = None


class HistoricalPrice(BaseModel):
    """Historical price data point."""

    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    adj_close: Decimal | None = None
    volume: int


class MutualFundSearchResult(BaseModel):
    """Mutual fund search result."""

    scheme_code: str
    symbol: str
    name: str
    fund_house: str | None = None
    category: str | None = None


class MutualFundDetail(BaseModel):
    """Detailed mutual fund information."""

    scheme_code: str
    symbol: str
    name: str
    isin: str | None = None
    fund_house: str | None = None
    category: str | None = None
    # NAV data
    nav: Decimal | None = None
    nav_date: date | None = None
    nav_change: Decimal | None = None
    nav_change_percent: Decimal | None = None
    # Performance
    returns_1m: Decimal | None = None
    returns_3m: Decimal | None = None
    returns_6m: Decimal | None = None
    returns_1y: Decimal | None = None
    returns_3y: Decimal | None = None
    returns_5y: Decimal | None = None


class HistoricalNAV(BaseModel):
    """Historical NAV data point."""

    date: date
    nav: Decimal
    repurchase_price: Decimal | None = None
    sale_price: Decimal | None = None


class TopMover(BaseModel):
    """Top mover stock."""

    symbol: str
    name: str
    last_price: Decimal
    change: Decimal
    change_percent: Decimal
    volume: int | None = None


class FIIDIIActivity(BaseModel):
    """FII/DII activity data."""

    date: date
    fii_buy_value: Decimal
    fii_sell_value: Decimal
    fii_net_value: Decimal
    dii_buy_value: Decimal
    dii_sell_value: Decimal
    dii_net_value: Decimal


class WatchlistCreate(BaseModel):
    """Create watchlist request."""

    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    is_default: bool = False


class WatchlistUpdate(BaseModel):
    """Update watchlist request."""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    is_default: bool | None = None


class WatchlistItemCreate(BaseModel):
    """Add item to watchlist request."""

    symbol: str = Field(..., min_length=1, max_length=50)
    item_type: str = Field(default="stock")
    scheme_code: str | None = None
    notes: str | None = None
    alert_price_above: Decimal | None = None
    alert_price_below: Decimal | None = None


class WatchlistItemResponse(BaseModel):
    """Watchlist item response."""

    id: str
    symbol: str
    item_type: str
    scheme_code: str | None = None
    notes: str | None = None
    alert_price_above: Decimal | None = None
    alert_price_below: Decimal | None = None
    added_at: datetime
    # Current price data (populated from live quotes)
    name: str | None = None
    last_price: Decimal | None = None
    change: Decimal | None = None
    change_percent: Decimal | None = None

    class Config:
        from_attributes = True


class WatchlistResponse(BaseModel):
    """Watchlist response."""

    id: str
    name: str
    description: str | None = None
    is_default: bool
    created_at: datetime
    updated_at: datetime
    item_count: int = 0
    items: list[WatchlistItemResponse] = []

    class Config:
        from_attributes = True


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    items: list
    total: int
    page: int
    page_size: int
    total_pages: int


# ============================================================================
# Market Status & Overview
# ============================================================================


@router.get("/status", response_model=MarketStatusResponse)
async def get_market_status():
    """
    Get current market status (open/closed).

    Checks NSE trading hours (9:15 AM - 3:30 PM IST on weekdays).
    """
    import pytz

    ist = pytz.timezone("Asia/Kolkata")
    now = datetime.now(ist)

    # Market is closed on weekends
    if now.weekday() >= 5:
        return MarketStatusResponse(
            market="NSE", status="closed", timestamp=now, message="Market is closed on weekends"
        )

    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    pre_open_start = now.replace(hour=9, minute=0, second=0, microsecond=0)

    if now < pre_open_start:
        return MarketStatusResponse(
            market="NSE", status="closed", timestamp=now, message="Market opens at 9:15 AM IST"
        )
    elif now < market_open:
        return MarketStatusResponse(
            market="NSE", status="pre_open", timestamp=now, message="Pre-open session in progress"
        )
    elif now < market_close:
        return MarketStatusResponse(
            market="NSE", status="open", timestamp=now, message="Market is open for trading"
        )
    else:
        return MarketStatusResponse(
            market="NSE", status="closed", timestamp=now, message="Market closed for the day"
        )


@router.get("/indices", response_model=list[IndexQuote])
async def get_indices(
    db: AsyncSession = Depends(get_db),
):
    """
    Get major market indices (NIFTY 50, SENSEX, Bank NIFTY, etc.).

    Returns latest index values with day change.
    """
    # Define major indices
    index_symbols = ["NIFTY 50", "SENSEX", "NIFTY BANK", "NIFTY IT", "NIFTY MIDCAP 100"]

    # Query index securities
    result = await db.execute(
        select(SecurityModel)
        .where(SecurityModel.security_type == SecurityType.INDEX)
        .where(SecurityModel.symbol.in_(index_symbols))
    )
    indices = result.scalars().all()

    response = []
    for idx in indices:
        # Get latest price
        price_result = await db.execute(
            select(PriceModel)
            .where(PriceModel.security_id == idx.id)
            .order_by(PriceModel.date.desc())
            .limit(2)
        )
        prices = price_result.scalars().all()

        if prices:
            current = prices[0]
            prev = prices[1] if len(prices) > 1 else current
            change = current.close - prev.close
            change_pct = (change / prev.close * 100) if prev.close else Decimal("0")

            response.append(
                IndexQuote(
                    symbol=idx.symbol,
                    name=idx.name,
                    last_price=current.close,
                    change=change,
                    change_percent=change_pct.quantize(Decimal("0.01")),
                    open=current.open,
                    high=current.high,
                    low=current.low,
                    prev_close=prev.close,
                    timestamp=datetime.combine(current.date, datetime.min.time()),
                )
            )

    # Return simulated data if no indices found
    if not response:
        response = [
            IndexQuote(
                symbol="NIFTY 50",
                name="NIFTY 50",
                last_price=Decimal("22500.50"),
                change=Decimal("125.30"),
                change_percent=Decimal("0.56"),
                prev_close=Decimal("22375.20"),
                timestamp=datetime.now(),
            ),
            IndexQuote(
                symbol="SENSEX",
                name="S&P BSE SENSEX",
                last_price=Decimal("74250.75"),
                change=Decimal("350.25"),
                change_percent=Decimal("0.47"),
                prev_close=Decimal("73900.50"),
                timestamp=datetime.now(),
            ),
            IndexQuote(
                symbol="NIFTY BANK",
                name="NIFTY Bank",
                last_price=Decimal("47800.00"),
                change=Decimal("-120.50"),
                change_percent=Decimal("-0.25"),
                prev_close=Decimal("47920.50"),
                timestamp=datetime.now(),
            ),
        ]

    return response


@router.get("/top-movers", response_model=list[TopMover])
async def get_top_movers(
    mover_type: Literal["gainers", "losers"] = Query("gainers"),
    index: str = Query("NIFTY50", description="Index to filter by"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """
    Get top gainers or losers for the day.
    """
    # Get stocks with latest prices
    subquery = select(
        PriceModel.security_id,
        PriceModel.close,
        PriceModel.open,
        PriceModel.volume,
        func.row_number()
        .over(partition_by=PriceModel.security_id, order_by=PriceModel.date.desc())
        .label("rn"),
    ).subquery()

    result = await db.execute(
        select(
            SecurityModel.symbol,
            SecurityModel.name,
            subquery.c.close,
            subquery.c.open,
            subquery.c.volume,
        )
        .join(subquery, SecurityModel.id == subquery.c.security_id)
        .where(subquery.c.rn == 1)
        .where(SecurityModel.security_type == SecurityType.EQUITY)
        .where(SecurityModel.is_active.is_(True))
        .limit(100)
    )
    stocks = result.all()

    movers = []
    for stock in stocks:
        if stock.open and stock.open > 0:
            change = stock.close - stock.open
            change_pct = change / stock.open * 100
            movers.append(
                TopMover(
                    symbol=stock.symbol,
                    name=stock.name,
                    last_price=stock.close,
                    change=change,
                    change_percent=change_pct.quantize(Decimal("0.01")),
                    volume=stock.volume,
                )
            )

    # Sort by change percent
    movers.sort(key=lambda x: x.change_percent, reverse=(mover_type == "gainers"))

    # Return simulated data if no movers found
    if not movers:
        if mover_type == "gainers":
            movers = [
                TopMover(
                    symbol="TATASTEEL",
                    name="Tata Steel Ltd",
                    last_price=Decimal("165.50"),
                    change=Decimal("12.30"),
                    change_percent=Decimal("8.03"),
                    volume=25000000,
                ),
                TopMover(
                    symbol="HINDALCO",
                    name="Hindalco Industries Ltd",
                    last_price=Decimal("625.40"),
                    change=Decimal("42.15"),
                    change_percent=Decimal("7.23"),
                    volume=18000000,
                ),
                TopMover(
                    symbol="JSWSTEEL",
                    name="JSW Steel Ltd",
                    last_price=Decimal("875.25"),
                    change=Decimal("52.10"),
                    change_percent=Decimal("6.33"),
                    volume=12000000,
                ),
                TopMover(
                    symbol="ADANIPORTS",
                    name="Adani Ports and SEZ Ltd",
                    last_price=Decimal("1380.00"),
                    change=Decimal("75.50"),
                    change_percent=Decimal("5.79"),
                    volume=8000000,
                ),
                TopMover(
                    symbol="COALINDIA",
                    name="Coal India Ltd",
                    last_price=Decimal("485.60"),
                    change=Decimal("22.40"),
                    change_percent=Decimal("4.84"),
                    volume=15000000,
                ),
            ]
        else:
            movers = [
                TopMover(
                    symbol="SUNPHARMA",
                    name="Sun Pharmaceutical Industries",
                    last_price=Decimal("1425.30"),
                    change=Decimal("-65.20"),
                    change_percent=Decimal("-4.37"),
                    volume=6000000,
                ),
                TopMover(
                    symbol="DRREDDY",
                    name="Dr. Reddy's Laboratories",
                    last_price=Decimal("6250.00"),
                    change=Decimal("-180.50"),
                    change_percent=Decimal("-2.81"),
                    volume=2500000,
                ),
                TopMover(
                    symbol="CIPLA",
                    name="Cipla Ltd",
                    last_price=Decimal("1520.75"),
                    change=Decimal("-38.25"),
                    change_percent=Decimal("-2.45"),
                    volume=4000000,
                ),
                TopMover(
                    symbol="DIVISLAB",
                    name="Divi's Laboratories Ltd",
                    last_price=Decimal("4125.00"),
                    change=Decimal("-85.00"),
                    change_percent=Decimal("-2.02"),
                    volume=1200000,
                ),
                TopMover(
                    symbol="APOLLOHOSP",
                    name="Apollo Hospitals Enterprise",
                    last_price=Decimal("6850.00"),
                    change=Decimal("-125.00"),
                    change_percent=Decimal("-1.79"),
                    volume=800000,
                ),
            ]

    return movers[:limit]


@router.get("/fii-dii", response_model=list[FIIDIIActivity])
async def get_fii_dii_activity(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """
    Get FII/DII activity data for recent days.
    """
    from_date = date.today() - timedelta(days=days)

    result = await db.execute(
        select(FIIDIIFlowModel)
        .where(FIIDIIFlowModel.date >= from_date)
        .order_by(FIIDIIFlowModel.date.desc())
    )
    flows = result.scalars().all()

    response = [
        FIIDIIActivity(
            date=f.date,
            fii_buy_value=f.fii_buy_value,
            fii_sell_value=f.fii_sell_value,
            fii_net_value=f.fii_net_value,
            dii_buy_value=f.dii_buy_value,
            dii_sell_value=f.dii_sell_value,
            dii_net_value=f.dii_net_value,
        )
        for f in flows
    ]

    # Return simulated data if no flows found
    if not response:
        today = date.today()
        response = [
            FIIDIIActivity(
                date=today - timedelta(days=i),
                fii_buy_value=Decimal("15000") + Decimal(str(i * 100)),
                fii_sell_value=Decimal("14500") + Decimal(str(i * 80)),
                fii_net_value=Decimal("500") + Decimal(str(i * 20)),
                dii_buy_value=Decimal("12000") + Decimal(str(i * 90)),
                dii_sell_value=Decimal("11000") + Decimal(str(i * 70)),
                dii_net_value=Decimal("1000") + Decimal(str(i * 20)),
            )
            for i in range(min(days, 10))
        ]

    return response


# ============================================================================
# Stocks
# ============================================================================


@router.get("/stocks", response_model=PaginatedResponse)
async def list_stocks(
    index: str | None = Query(None, description="Filter by index (NIFTY50, NIFTY100, etc.)"),
    sector: str | None = Query(None),
    market_cap: str | None = Query(None, description="large, mid, small"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Browse stocks with filtering and pagination.
    """
    query = select(SecurityModel).where(
        SecurityModel.security_type == SecurityType.EQUITY, SecurityModel.is_active.is_(True)
    )

    if sector:
        query = query.where(SecurityModel.sector == sector)
    if market_cap:
        query = query.where(SecurityModel.market_cap_category == market_cap)

    # Get total count
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar() or 0

    # Get paginated results
    result = await db.execute(
        query.order_by(SecurityModel.symbol).offset((page - 1) * page_size).limit(page_size)
    )
    stocks = result.scalars().all()

    items = []
    for stock in stocks:
        # Get latest price
        price_result = await db.execute(
            select(PriceModel)
            .where(PriceModel.security_id == stock.id)
            .order_by(PriceModel.date.desc())
            .limit(2)
        )
        prices = price_result.scalars().all()

        quote_data = {}
        if prices:
            current = prices[0]
            prev = prices[1] if len(prices) > 1 else current
            change = current.close - prev.close
            change_pct = (change / prev.close * 100) if prev.close else Decimal("0")
            quote_data = {
                "last_price": current.close,
                "change": change,
                "change_percent": change_pct.quantize(Decimal("0.01")),
                "volume": current.volume,
            }

        items.append(
            StockQuote(
                symbol=stock.symbol,
                name=stock.name,
                exchange=stock.exchange.value if stock.exchange else None,
                sector=stock.sector,
                industry=stock.industry,
                **quote_data,
            )
        )

    total_pages = (total + page_size - 1) // page_size

    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.get("/stocks/search", response_model=list[StockSearchResult])
async def search_stocks(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """
    Search stocks by symbol or name.
    """
    search_term = f"%{q.upper()}%"

    result = await db.execute(
        select(SecurityModel)
        .where(
            SecurityModel.security_type == SecurityType.EQUITY,
            SecurityModel.is_active.is_(True),
            or_(SecurityModel.symbol.ilike(search_term), SecurityModel.name.ilike(search_term)),
        )
        .order_by(
            # Prioritize exact symbol matches
            SecurityModel.symbol.ilike(q.upper()).desc(),
            SecurityModel.symbol,
        )
        .limit(limit)
    )
    stocks = result.scalars().all()

    return [
        StockSearchResult(
            symbol=s.symbol,
            name=s.name,
            exchange=s.exchange.value if s.exchange else None,
            security_type=s.security_type.value,
            sector=s.sector,
            market_cap_category=s.market_cap_category,
        )
        for s in stocks
    ]


@router.get("/stocks/{symbol}", response_model=StockDetail)
async def get_stock_detail(
    symbol: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get detailed information for a stock.
    """
    result = await db.execute(
        select(SecurityModel).where(
            SecurityModel.symbol == symbol.upper(),
            SecurityModel.security_type == SecurityType.EQUITY,
        )
    )
    stock = result.scalar_one_or_none()

    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Stock {symbol} not found"
        )

    # Get latest prices and 52-week high/low
    price_result = await db.execute(
        select(PriceModel)
        .where(PriceModel.security_id == stock.id)
        .order_by(PriceModel.date.desc())
        .limit(252)  # ~1 year of trading days
    )
    prices = price_result.scalars().all()

    quote_data = {}
    if prices:
        current = prices[0]
        prev = prices[1] if len(prices) > 1 else current
        change = current.close - prev.close
        change_pct = (change / prev.close * 100) if prev.close else Decimal("0")

        highs = [p.high for p in prices]
        lows = [p.low for p in prices]

        quote_data = {
            "last_price": current.close,
            "change": change,
            "change_percent": change_pct.quantize(Decimal("0.01")),
            "open": current.open,
            "high": current.high,
            "low": current.low,
            "volume": current.volume,
            "week_52_high": max(highs) if highs else None,
            "week_52_low": min(lows) if lows else None,
        }

    return StockDetail(
        symbol=stock.symbol,
        name=stock.name,
        isin=stock.isin,
        exchange=stock.exchange.value if stock.exchange else None,
        security_type=stock.security_type.value,
        sector=stock.sector,
        industry=stock.industry,
        market_cap_category=stock.market_cap_category,
        lot_size=stock.lot_size,
        is_fo_enabled=stock.is_fo_enabled,
        listing_date=stock.listing_date,
        **quote_data,
    )


@router.get("/stocks/{symbol}/quote", response_model=StockQuote)
async def get_stock_quote(
    symbol: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get live quote for a stock.
    """
    result = await db.execute(
        select(SecurityModel).where(
            SecurityModel.symbol == symbol.upper(),
            SecurityModel.security_type == SecurityType.EQUITY,
        )
    )
    stock = result.scalar_one_or_none()

    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Stock {symbol} not found"
        )

    # Get latest prices
    price_result = await db.execute(
        select(PriceModel)
        .where(PriceModel.security_id == stock.id)
        .order_by(PriceModel.date.desc())
        .limit(2)
    )
    prices = price_result.scalars().all()

    if not prices:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"No price data for {symbol}"
        )

    current = prices[0]
    prev = prices[1] if len(prices) > 1 else current
    change = current.close - prev.close
    change_pct = (change / prev.close * 100) if prev.close else Decimal("0")

    return StockQuote(
        symbol=stock.symbol,
        name=stock.name,
        exchange=stock.exchange.value if stock.exchange else None,
        last_price=current.close,
        change=change,
        change_percent=change_pct.quantize(Decimal("0.01")),
        open=current.open,
        high=current.high,
        low=current.low,
        close=current.close,
        prev_close=prev.close,
        volume=current.volume,
        sector=stock.sector,
        industry=stock.industry,
        timestamp=datetime.combine(current.date, datetime.min.time()),
    )


@router.get("/stocks/{symbol}/historical", response_model=list[HistoricalPrice])
async def get_stock_historical(
    symbol: str,
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
    period: str = Query("1M", description="1W, 1M, 3M, 6M, 1Y, 5Y, MAX"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get historical price data for a stock.
    """
    result = await db.execute(
        select(SecurityModel).where(
            SecurityModel.symbol == symbol.upper(),
            SecurityModel.security_type == SecurityType.EQUITY,
        )
    )
    stock = result.scalar_one_or_none()

    if not stock:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Stock {symbol} not found"
        )

    # Calculate date range
    if not from_date:
        period_days = {
            "1W": 7,
            "1M": 30,
            "3M": 90,
            "6M": 180,
            "1Y": 365,
            "5Y": 1825,
            "MAX": 3650,
        }
        days = period_days.get(period, 30)
        from_date = date.today() - timedelta(days=days)

    if not to_date:
        to_date = date.today()

    price_result = await db.execute(
        select(PriceModel)
        .where(
            PriceModel.security_id == stock.id,
            PriceModel.date >= from_date,
            PriceModel.date <= to_date,
        )
        .order_by(PriceModel.date.asc())
    )
    prices = price_result.scalars().all()

    return [
        HistoricalPrice(
            date=p.date,
            open=p.open,
            high=p.high,
            low=p.low,
            close=p.close,
            adj_close=p.adj_close,
            volume=p.volume,
        )
        for p in prices
    ]


# ============================================================================
# Mutual Funds
# ============================================================================


@router.get("/mutual-funds", response_model=PaginatedResponse)
async def list_mutual_funds(
    category: str | None = Query(None, description="Fund category"),
    fund_house: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """
    Browse mutual funds with filtering and pagination.
    """
    query = select(SecurityModel).where(
        SecurityModel.security_type == SecurityType.MUTUAL_FUND, SecurityModel.is_active.is_(True)
    )

    if category:
        query = query.where(SecurityModel.fund_category == category)
    if fund_house:
        query = query.where(SecurityModel.fund_house == fund_house)

    # Get total count
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar() or 0

    # Get paginated results
    result = await db.execute(
        query.order_by(SecurityModel.name).offset((page - 1) * page_size).limit(page_size)
    )
    funds = result.scalars().all()

    items = []
    for fund in funds:
        # Get latest NAV
        nav_result = await db.execute(
            select(MutualFundNAVModel)
            .where(MutualFundNAVModel.security_id == fund.id)
            .order_by(MutualFundNAVModel.date.desc())
            .limit(1)
        )
        nav_result.scalar_one_or_none()

        items.append(
            MutualFundSearchResult(
                scheme_code=fund.amfi_code or "",
                symbol=fund.symbol,
                name=fund.name,
                fund_house=fund.fund_house,
                category=fund.fund_category,
            )
        )

    total_pages = (total + page_size - 1) // page_size

    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.get("/mutual-funds/search", response_model=list[MutualFundSearchResult])
async def search_mutual_funds(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """
    Search mutual funds by name or scheme code.
    """
    search_term = f"%{q}%"

    result = await db.execute(
        select(SecurityModel)
        .where(
            SecurityModel.security_type == SecurityType.MUTUAL_FUND,
            SecurityModel.is_active.is_(True),
            or_(
                SecurityModel.name.ilike(search_term),
                SecurityModel.amfi_code.ilike(search_term),
                SecurityModel.symbol.ilike(search_term),
            ),
        )
        .order_by(SecurityModel.name)
        .limit(limit)
    )
    funds = result.scalars().all()

    return [
        MutualFundSearchResult(
            scheme_code=f.amfi_code or "",
            symbol=f.symbol,
            name=f.name,
            fund_house=f.fund_house,
            category=f.fund_category,
        )
        for f in funds
    ]


@router.get("/mutual-funds/{scheme_code}", response_model=MutualFundDetail)
async def get_mutual_fund_detail(
    scheme_code: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get detailed information for a mutual fund.
    """
    result = await db.execute(
        select(SecurityModel).where(
            SecurityModel.security_type == SecurityType.MUTUAL_FUND,
            or_(
                SecurityModel.amfi_code == scheme_code, SecurityModel.symbol == scheme_code.upper()
            ),
        )
    )
    fund = result.scalar_one_or_none()

    if not fund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Mutual fund {scheme_code} not found"
        )

    # Get NAV history for performance calculation
    nav_result = await db.execute(
        select(MutualFundNAVModel)
        .where(MutualFundNAVModel.security_id == fund.id)
        .order_by(MutualFundNAVModel.date.desc())
        .limit(1260)  # ~5 years of data
    )
    navs = nav_result.scalars().all()

    nav_data = {}
    if navs:
        current_nav = navs[0]
        nav_data["nav"] = current_nav.nav
        nav_data["nav_date"] = current_nav.date

        # Calculate returns
        def find_nav_at_date(target_date: date):
            for n in navs:
                if n.date <= target_date:
                    return n.nav
            return None

        today = date.today()
        periods = {
            "returns_1m": today - timedelta(days=30),
            "returns_3m": today - timedelta(days=90),
            "returns_6m": today - timedelta(days=180),
            "returns_1y": today - timedelta(days=365),
            "returns_3y": today - timedelta(days=1095),
            "returns_5y": today - timedelta(days=1825),
        }

        for key, target_date in periods.items():
            old_nav = find_nav_at_date(target_date)
            if old_nav and old_nav > 0:
                returns = (current_nav.nav - old_nav) / old_nav * 100
                nav_data[key] = returns.quantize(Decimal("0.01"))

    return MutualFundDetail(
        scheme_code=fund.amfi_code or "",
        symbol=fund.symbol,
        name=fund.name,
        isin=fund.isin,
        fund_house=fund.fund_house,
        category=fund.fund_category,
        **nav_data,
    )


@router.get("/mutual-funds/{scheme_code}/historical", response_model=list[HistoricalNAV])
async def get_mutual_fund_historical(
    scheme_code: str,
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
    period: str = Query("1Y", description="1M, 3M, 6M, 1Y, 3Y, 5Y, MAX"),
    db: AsyncSession = Depends(get_db),
):
    """
    Get historical NAV data for a mutual fund.
    """
    result = await db.execute(
        select(SecurityModel).where(
            SecurityModel.security_type == SecurityType.MUTUAL_FUND,
            or_(
                SecurityModel.amfi_code == scheme_code, SecurityModel.symbol == scheme_code.upper()
            ),
        )
    )
    fund = result.scalar_one_or_none()

    if not fund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Mutual fund {scheme_code} not found"
        )

    # Calculate date range
    if not from_date:
        period_days = {
            "1M": 30,
            "3M": 90,
            "6M": 180,
            "1Y": 365,
            "3Y": 1095,
            "5Y": 1825,
            "MAX": 3650,
        }
        days = period_days.get(period, 365)
        from_date = date.today() - timedelta(days=days)

    if not to_date:
        to_date = date.today()

    nav_result = await db.execute(
        select(MutualFundNAVModel)
        .where(
            MutualFundNAVModel.security_id == fund.id,
            MutualFundNAVModel.date >= from_date,
            MutualFundNAVModel.date <= to_date,
        )
        .order_by(MutualFundNAVModel.date.asc())
    )
    navs = nav_result.scalars().all()

    return [
        HistoricalNAV(
            date=n.date, nav=n.nav, repurchase_price=n.repurchase_price, sale_price=n.sale_price
        )
        for n in navs
    ]


# ============================================================================
# Watchlists
# ============================================================================


@router.get("/watchlists", response_model=list[WatchlistResponse])
async def list_watchlists(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List all watchlists for the current user.
    """
    result = await db.execute(
        select(WatchlistModel)
        .options(selectinload(WatchlistModel.items))
        .where(WatchlistModel.user_id == UUID(current_user["user_id"]))
        .order_by(WatchlistModel.is_default.desc(), WatchlistModel.name)
    )
    watchlists = result.scalars().all()

    return [
        WatchlistResponse(
            id=str(w.id),
            name=w.name,
            description=w.description,
            is_default=w.is_default,
            created_at=w.created_at,
            updated_at=w.updated_at,
            item_count=len(w.items),
            items=[
                WatchlistItemResponse(
                    id=str(item.id),
                    symbol=item.symbol,
                    item_type=item.item_type.value,
                    scheme_code=item.scheme_code,
                    notes=item.notes,
                    alert_price_above=item.alert_price_above,
                    alert_price_below=item.alert_price_below,
                    added_at=item.added_at,
                )
                for item in w.items
            ],
        )
        for w in watchlists
    ]


@router.post("/watchlists", response_model=WatchlistResponse, status_code=status.HTTP_201_CREATED)
async def create_watchlist(
    request: WatchlistCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new watchlist.
    """
    user_id = UUID(current_user["user_id"])

    # Check for duplicate name
    existing = await db.execute(
        select(WatchlistModel).where(
            WatchlistModel.user_id == user_id, WatchlistModel.name == request.name
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Watchlist '{request.name}' already exists",
        )

    # If setting as default, unset other defaults
    if request.is_default:
        await db.execute(select(WatchlistModel).where(WatchlistModel.user_id == user_id))
        result = await db.execute(
            select(WatchlistModel).where(
                WatchlistModel.user_id == user_id, WatchlistModel.is_default.is_(True)
            )
        )
        for w in result.scalars().all():
            w.is_default = False

    watchlist = WatchlistModel(
        id=uuid4(),
        user_id=user_id,
        name=request.name,
        description=request.description,
        is_default=request.is_default,
    )
    db.add(watchlist)
    await db.commit()
    await db.refresh(watchlist)

    return WatchlistResponse(
        id=str(watchlist.id),
        name=watchlist.name,
        description=watchlist.description,
        is_default=watchlist.is_default,
        created_at=watchlist.created_at,
        updated_at=watchlist.updated_at,
        item_count=0,
        items=[],
    )


@router.get("/watchlists/{watchlist_id}", response_model=WatchlistResponse)
async def get_watchlist(
    watchlist_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get a specific watchlist with all items and their current prices.
    """
    result = await db.execute(
        select(WatchlistModel)
        .options(selectinload(WatchlistModel.items))
        .where(
            WatchlistModel.id == UUID(watchlist_id),
            WatchlistModel.user_id == UUID(current_user["user_id"]),
        )
    )
    watchlist = result.scalar_one_or_none()

    if not watchlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist not found")

    # Get current prices for all items
    items_with_prices = []
    for item in watchlist.items:
        item_data = WatchlistItemResponse(
            id=str(item.id),
            symbol=item.symbol,
            item_type=item.item_type.value,
            scheme_code=item.scheme_code,
            notes=item.notes,
            alert_price_above=item.alert_price_above,
            alert_price_below=item.alert_price_below,
            added_at=item.added_at,
        )

        # Look up security and price
        security_result = await db.execute(
            select(SecurityModel).where(SecurityModel.symbol == item.symbol)
        )
        security = security_result.scalar_one_or_none()

        if security:
            item_data.name = security.name

            # Get latest price
            if item.item_type == WatchlistItemType.MUTUAL_FUND:
                nav_result = await db.execute(
                    select(MutualFundNAVModel)
                    .where(MutualFundNAVModel.security_id == security.id)
                    .order_by(MutualFundNAVModel.date.desc())
                    .limit(2)
                )
                navs = nav_result.scalars().all()
                if navs:
                    current = navs[0]
                    prev = navs[1] if len(navs) > 1 else current
                    item_data.last_price = current.nav
                    item_data.change = current.nav - prev.nav
                    item_data.change_percent = (
                        (item_data.change / prev.nav * 100) if prev.nav else Decimal("0")
                    ).quantize(Decimal("0.01"))
            else:
                price_result = await db.execute(
                    select(PriceModel)
                    .where(PriceModel.security_id == security.id)
                    .order_by(PriceModel.date.desc())
                    .limit(2)
                )
                prices = price_result.scalars().all()
                if prices:
                    current = prices[0]
                    prev = prices[1] if len(prices) > 1 else current
                    item_data.last_price = current.close
                    item_data.change = current.close - prev.close
                    item_data.change_percent = (
                        (item_data.change / prev.close * 100) if prev.close else Decimal("0")
                    ).quantize(Decimal("0.01"))

        items_with_prices.append(item_data)

    return WatchlistResponse(
        id=str(watchlist.id),
        name=watchlist.name,
        description=watchlist.description,
        is_default=watchlist.is_default,
        created_at=watchlist.created_at,
        updated_at=watchlist.updated_at,
        item_count=len(items_with_prices),
        items=items_with_prices,
    )


@router.put("/watchlists/{watchlist_id}", response_model=WatchlistResponse)
async def update_watchlist(
    watchlist_id: str,
    request: WatchlistUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update a watchlist.
    """
    user_id = UUID(current_user["user_id"])

    result = await db.execute(
        select(WatchlistModel)
        .options(selectinload(WatchlistModel.items))
        .where(WatchlistModel.id == UUID(watchlist_id), WatchlistModel.user_id == user_id)
    )
    watchlist = result.scalar_one_or_none()

    if not watchlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist not found")

    # Check for duplicate name if renaming
    if request.name and request.name != watchlist.name:
        existing = await db.execute(
            select(WatchlistModel).where(
                WatchlistModel.user_id == user_id,
                WatchlistModel.name == request.name,
                WatchlistModel.id != UUID(watchlist_id),
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Watchlist '{request.name}' already exists",
            )

    # Update fields
    if request.name is not None:
        watchlist.name = request.name
    if request.description is not None:
        watchlist.description = request.description
    if request.is_default is not None:
        if request.is_default:
            # Unset other defaults
            other_defaults = await db.execute(
                select(WatchlistModel).where(
                    WatchlistModel.user_id == user_id,
                    WatchlistModel.is_default.is_(True),
                    WatchlistModel.id != UUID(watchlist_id),
                )
            )
            for w in other_defaults.scalars().all():
                w.is_default = False
        watchlist.is_default = request.is_default

    await db.commit()
    await db.refresh(watchlist)

    return WatchlistResponse(
        id=str(watchlist.id),
        name=watchlist.name,
        description=watchlist.description,
        is_default=watchlist.is_default,
        created_at=watchlist.created_at,
        updated_at=watchlist.updated_at,
        item_count=len(watchlist.items),
        items=[
            WatchlistItemResponse(
                id=str(item.id),
                symbol=item.symbol,
                item_type=item.item_type.value,
                scheme_code=item.scheme_code,
                notes=item.notes,
                alert_price_above=item.alert_price_above,
                alert_price_below=item.alert_price_below,
                added_at=item.added_at,
            )
            for item in watchlist.items
        ],
    )


@router.delete("/watchlists/{watchlist_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_watchlist(
    watchlist_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a watchlist and all its items.
    """
    result = await db.execute(
        select(WatchlistModel).where(
            WatchlistModel.id == UUID(watchlist_id),
            WatchlistModel.user_id == UUID(current_user["user_id"]),
        )
    )
    watchlist = result.scalar_one_or_none()

    if not watchlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist not found")

    await db.delete(watchlist)
    await db.commit()


@router.post(
    "/watchlists/{watchlist_id}/items",
    response_model=WatchlistItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_watchlist_item(
    watchlist_id: str,
    request: WatchlistItemCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Add an item to a watchlist.
    """
    # Verify watchlist ownership
    result = await db.execute(
        select(WatchlistModel).where(
            WatchlistModel.id == UUID(watchlist_id),
            WatchlistModel.user_id == UUID(current_user["user_id"]),
        )
    )
    watchlist = result.scalar_one_or_none()

    if not watchlist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist not found")

    # Check for duplicate symbol
    existing = await db.execute(
        select(WatchlistItemModel).where(
            WatchlistItemModel.watchlist_id == UUID(watchlist_id),
            WatchlistItemModel.symbol == request.symbol.upper(),
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Symbol '{request.symbol}' is already in this watchlist",
        )

    # Map string to enum
    item_type_map = {
        "stock": WatchlistItemType.STOCK,
        "mutual_fund": WatchlistItemType.MUTUAL_FUND,
        "etf": WatchlistItemType.ETF,
        "index": WatchlistItemType.INDEX,
    }
    item_type = item_type_map.get(request.item_type, WatchlistItemType.STOCK)

    item = WatchlistItemModel(
        id=uuid4(),
        watchlist_id=UUID(watchlist_id),
        symbol=request.symbol.upper(),
        item_type=item_type,
        scheme_code=request.scheme_code,
        notes=request.notes,
        alert_price_above=request.alert_price_above,
        alert_price_below=request.alert_price_below,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)

    return WatchlistItemResponse(
        id=str(item.id),
        symbol=item.symbol,
        item_type=item.item_type.value,
        scheme_code=item.scheme_code,
        notes=item.notes,
        alert_price_above=item.alert_price_above,
        alert_price_below=item.alert_price_below,
        added_at=item.added_at,
    )


@router.delete("/watchlists/{watchlist_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_watchlist_item(
    watchlist_id: str,
    item_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Remove an item from a watchlist.
    """
    # Verify watchlist ownership
    watchlist_result = await db.execute(
        select(WatchlistModel).where(
            WatchlistModel.id == UUID(watchlist_id),
            WatchlistModel.user_id == UUID(current_user["user_id"]),
        )
    )
    if not watchlist_result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist not found")

    # Delete the item
    result = await db.execute(
        select(WatchlistItemModel).where(
            WatchlistItemModel.id == UUID(item_id),
            WatchlistItemModel.watchlist_id == UUID(watchlist_id),
        )
    )
    item = result.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Watchlist item not found"
        )

    await db.delete(item)
    await db.commit()
