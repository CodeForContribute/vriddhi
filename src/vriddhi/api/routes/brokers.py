"""
Broker Integration Routes.

Handles broker OAuth connections, holdings sync, and order execution.
"""

from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import structlog
from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import (
    CurrentUser,
    get_broker_adapter,
    get_current_user,
    get_db,
    get_verified_user,
)
from vriddhi.api.schemas.auth import (
    BrokerCallbackRequest,
    BrokerConnectionResponse,
    BrokerConnectRequest,
    BrokerConnectResponse,
)
from vriddhi.config import get_settings
from vriddhi.data.models import BrokerConnection, Holding, Portfolio
from vriddhi.execution.brokers.base import Exchange, Order, OrderSide, OrderType
from vriddhi.execution.brokers.groww import GrowwAdapter

# Upstox is not wired up: its adapter builds instrument keys in a format the
# API rejects, so connecting it would only fail slowly.
from vriddhi.execution.brokers.zerodha import ZerodhaAdapter
from vriddhi.services.broker_sync import sync_broker_portfolio
from vriddhi.utils.encryption import encrypt_value

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/brokers", tags=["brokers"])

# Kite access tokens are valid until 6 AM IST the next morning and cannot be
# refreshed, so every connection needs the user to sign in again each day.
IST = timezone(timedelta(hours=5, minutes=30))

SUPPORTED_BROKERS = ["zerodha", "groww"]


def _kite_token_expiry() -> datetime:
    """The next 6 AM IST, in UTC."""
    now = datetime.now(IST)
    expiry = now.replace(hour=6, minute=0, second=0, microsecond=0)
    if now >= expiry:
        expiry += timedelta(days=1)
    return expiry.astimezone(UTC)


def _zerodha_adapter() -> ZerodhaAdapter:
    """Build a Zerodha adapter from the server's Kite Connect app credentials."""
    settings = get_settings()
    if not settings.brokers.zerodha_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Zerodha is not configured on this server. Set BROKER_ZERODHA_API_KEY "
            "and BROKER_ZERODHA_API_SECRET from your Kite Connect app.",
        )
    return ZerodhaAdapter(
        api_key=settings.brokers.zerodha_api_key,
        api_secret=settings.brokers.zerodha_api_secret.get_secret_value(),
    )


@router.get("/", response_model=list[BrokerConnectionResponse])
async def list_broker_connections(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List all broker connections for current user.

    Returns connection status for each supported broker.
    """
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == current_user.id,
        )
    )
    connections = result.scalars().all()

    connection_map = {c.broker: c for c in connections}

    responses = []
    for broker in SUPPORTED_BROKERS:
        if broker in connection_map:
            conn = connection_map[broker]
            responses.append(
                BrokerConnectionResponse(
                    broker_type=broker,
                    is_connected=conn.is_active,  # Groww doesn't use access_token, just is_active
                    broker_user_id=conn.broker_user_id,
                    broker_user_name=None,  # Groww doesn't store user name
                    connected_at=conn.created_at,
                    expires_at=conn.token_expires_at,
                )
            )
        else:
            responses.append(
                BrokerConnectionResponse(
                    broker_type=broker,
                    is_connected=False,
                )
            )

    return responses


@router.post("/groww/connect", response_model=BrokerConnectionResponse)
async def connect_groww(
    current_user: CurrentUser = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Connect to Groww using API credentials from config.

    Creates a broker connection and tests the API.
    """
    from uuid import UUID as PyUUID

    settings = get_settings()
    user_uuid = PyUUID(current_user.id)

    # Check if Groww credentials are configured
    if not settings.brokers.groww_api_key or not settings.brokers.groww_api_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Groww API credentials not configured. Please set BROKER_GROWW_API_KEY and BROKER_GROWW_API_SECRET in environment.",
        )

    # Test the connection by creating adapter and fetching data
    try:
        adapter = GrowwAdapter(paper_trading=False)
        # Try to get holdings to verify connection works
        holdings = await adapter.get_holdings()
        account_id = settings.brokers.groww_api_key[:8] + "..."  # Masked account ID

        logger.info(
            "groww_connection_test_success",
            user_id=str(current_user.id),
            holdings_count=len(holdings),
        )
    except Exception as e:
        logger.error(
            "groww_connection_test_failed",
            user_id=str(current_user.id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to Groww API: {str(e)}",
        )

    # Create or update broker connection record
    existing = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == user_uuid,
            BrokerConnection.broker == "groww",
        )
    )
    connection = existing.scalar_one_or_none()

    if connection:
        connection.is_active = True
        connection.broker_user_id = account_id
    else:
        connection = BrokerConnection(
            user_id=user_uuid,
            broker="groww",
            broker_user_id=account_id,
            access_token_encrypted="",  # Groww uses API key from config, not OAuth
            is_active=True,
        )
        db.add(connection)

    await db.commit()
    await db.refresh(connection)

    logger.info(
        "groww_connected",
        user_id=str(current_user.id),
        broker_user_id=account_id,
    )

    return BrokerConnectionResponse(
        broker_type="groww",
        is_connected=True,
        broker_user_id=account_id,
        connected_at=connection.created_at,
    )


@router.post("/connect", response_model=BrokerConnectResponse)
async def initiate_broker_connection(
    request: BrokerConnectRequest,
    current_user: CurrentUser = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Initiate OAuth connection to a broker.

    Returns the authorization URL to redirect the user to.
    For Groww, use POST /brokers/groww/connect instead (API-based).
    """
    if request.broker_type == "groww":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Groww uses API integration. Use POST /brokers/groww/connect instead.",
        )
    if request.broker_type != "zerodha":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{request.broker_type} is not supported yet. Connect Zerodha, or "
            "import your holdings from a CSV file.",
        )

    adapter = _zerodha_adapter()
    # Kite Connect takes no state parameter: the redirect URL is registered in
    # the Kite app itself and the login returns a one-time request_token.
    auth_url = await adapter.get_login_url(request.redirect_uri)

    existing = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == current_user.id,
            BrokerConnection.broker == request.broker_type,
        )
    )
    connection = existing.scalar_one_or_none()

    if connection is None:
        connection = BrokerConnection(
            id=uuid4(),
            user_id=current_user.id,
            broker=request.broker_type,
            access_token_encrypted="",
            is_active=False,
        )
        db.add(connection)
    else:
        # Stays inactive until the callback returns a working token.
        connection.is_active = False

    await db.commit()

    logger.info(
        "broker_connection_initiated",
        user_id=str(current_user.id),
        broker=request.broker_type,
    )

    return BrokerConnectResponse(auth_url=auth_url, state="")


@router.post("/callback", response_model=BrokerConnectionResponse)
async def handle_broker_callback(
    request: BrokerCallbackRequest,
    current_user: CurrentUser = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Handle OAuth callback from broker.

    Exchanges auth code for access token and stores credentials.
    """
    if request.broker_type != "zerodha":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"There is no OAuth callback for {request.broker_type}.",
        )

    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == current_user.id,
            BrokerConnection.broker == request.broker_type,
        )
    )
    connection = result.scalar_one_or_none()

    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Start the connection with POST /brokers/connect first.",
        )

    adapter = _zerodha_adapter()
    try:
        # Kite calls this a request_token; it is single use.
        token = await adapter.authenticate(request.auth_code, request.redirect_uri)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Zerodha rejected the login: {e}",
        )

    encryption_key = get_settings().security.encryption_key.get_secret_value()
    connection.access_token_encrypted = encrypt_value(token.access_token, encryption_key)
    connection.refresh_token_encrypted = None  # Kite issues no refresh token
    connection.broker_user_id = token.user_id
    connection.token_expires_at = _kite_token_expiry()
    connection.is_active = True

    await db.commit()
    await db.refresh(connection)

    logger.info(
        "broker_connected",
        user_id=str(current_user.id),
        broker=request.broker_type,
        broker_user_id=token.user_id,
        expires_at=connection.token_expires_at.isoformat(),
    )

    return BrokerConnectionResponse(
        broker_type=request.broker_type,
        is_connected=True,
        broker_user_id=token.user_id,
        broker_user_name=token.user_name,
        connected_at=connection.updated_at,
        expires_at=connection.token_expires_at,
    )


@router.post("/{broker_type}/connect", response_model=BrokerConnectResponse)
async def connect_broker_by_type(
    broker_type: str,
    current_user: CurrentUser = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Initiate OAuth connection to a specific broker (path-based).

    Alternative endpoint that takes broker type from path instead of body.
    """
    # Kite ignores redirect_uri (it is registered in the Kite app), but the
    # schema requires the field.
    request = BrokerConnectRequest(broker_type=broker_type, redirect_uri="")
    return await initiate_broker_connection(request, current_user, db)


@router.delete("/{broker_type}")
async def disconnect_broker(
    broker_type: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Disconnect a broker connection.

    Revokes tokens and removes connection.
    """
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == current_user.id,
            BrokerConnection.broker_type == broker_type,
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No connection found for broker: {broker_type}",
        )

    # Clear credentials
    connection.access_token = None
    connection.refresh_token = None
    connection.is_active = False
    connection.updated_at = datetime.now()

    await db.commit()

    logger.info(
        "broker_disconnected",
        user_id=current_user.id,
        broker=broker_type,
    )

    return {"message": f"Disconnected from {broker_type}"}


@router.get("/{broker_type}/holdings")
async def get_broker_holdings(
    broker_type: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch current holdings from broker.

    Returns live holdings data from the broker account.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    try:
        holdings = await adapter.get_holdings()
    except Exception as e:
        logger.error(
            "holdings_fetch_failed",
            user_id=current_user.id,
            broker=broker_type,
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch holdings: {str(e)}",
        )

    return [
        {
            "symbol": h.symbol,
            "isin": h.isin,
            "exchange": h.exchange.value,
            "quantity": h.quantity,
            "average_price": str(h.average_price),
            "last_price": str(h.last_price),
            "pnl": str(h.pnl),
            "pnl_percent": str(h.pnl_percent),
            "invested_value": str(h.invested_value),
            "current_value": str(h.current_value),
        }
        for h in holdings
    ]


@router.post("/{broker_type}/sync/{portfolio_id}")
async def sync_broker_holdings(
    broker_type: str,
    portfolio_id: str,
    remove_missing: bool = Query(
        False,
        description="Remove portfolio holdings the broker no longer reports. "
        "Off by default so manually imported holdings are not deleted.",
    ),
    current_user: CurrentUser = Depends(get_verified_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Sync equity and mutual fund holdings from a broker into a portfolio.

    Safe to re-run: holdings are matched on ISIN first, then symbol, and
    updated in place.
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id,
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    adapter = await get_broker_adapter(broker_type, current_user, db)

    try:
        result = await sync_broker_portfolio(
            db, portfolio, adapter, remove_missing=remove_missing
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to sync holdings from {broker_type}: {str(e)}",
        )

    await db.commit()

    logger.info(
        "holdings_synced",
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        broker=broker_type,
        count=result.total_synced,
    )

    message = f"Synced {result.total_synced} holdings from {broker_type}"
    if result.holdings_without_cost_basis:
        message += (
            f". {result.holdings_without_cost_basis} have no purchase history yet - "
            "import your tradebook to get accurate capital gains."
        )

    return {"message": message, "count": result.total_synced, **result.to_dict()}


@router.post("/{broker_type}/import-csv/{portfolio_id}")
async def import_holdings_csv(
    broker_type: str,
    portfolio_id: str,
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Import holdings from broker CSV export.

    Supports Groww and other brokers that provide CSV exports.
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id,
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Read CSV content
    content = await file.read()
    csv_content = content.decode("utf-8")

    # Use Groww adapter for CSV import (works for generic CSVs too)
    adapter = GrowwAdapter(paper_trading=True)

    try:
        imported_holdings = adapter.import_holdings_from_csv(csv_content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse CSV: {str(e)}",
        )

    # Update portfolio holdings
    imported_count = 0
    for ih in imported_holdings:
        existing = await db.execute(
            select(Holding).where(
                Holding.portfolio_id == portfolio_id,
                Holding.symbol == ih.symbol,
            )
        )
        holding = existing.scalar_one_or_none()

        if holding:
            holding.quantity = ih.quantity
            holding.average_price = ih.average_price
            holding.current_price = ih.last_price
            holding.updated_at = datetime.now()
        else:
            holding = Holding(
                portfolio_id=portfolio_id,
                symbol=ih.symbol,
                isin=ih.isin,
                exchange=ih.exchange.value,
                quantity=ih.quantity,
                average_price=ih.average_price,
                current_price=ih.last_price,
            )
            db.add(holding)

        imported_count += 1

    await db.commit()

    logger.info(
        "holdings_imported_csv",
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        count=imported_count,
    )

    return {
        "message": f"Imported {imported_count} holdings from CSV",
        "count": imported_count,
    }


@router.post("/groww/import/{portfolio_id}")
async def import_groww_csv_mobile(
    portfolio_id: str,
    csv_content: str = Body(..., media_type="text/plain"),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Import holdings from Groww CSV (mobile-compatible format).

    This endpoint accepts raw CSV content as a string body,
    which is how the Android app sends the data.

    Android calls: POST brokers/groww/import/{portfolioId} with raw String body
    """
    # Verify portfolio ownership
    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == current_user.id,
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Use Groww adapter for CSV import
    adapter = GrowwAdapter(paper_trading=True)

    try:
        imported_holdings = adapter.import_holdings_from_csv(csv_content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse CSV: {str(e)}",
        )

    # Update portfolio holdings
    imported_count = 0
    for ih in imported_holdings:
        existing = await db.execute(
            select(Holding).where(
                Holding.portfolio_id == portfolio_id,
                Holding.symbol == ih.symbol,
            )
        )
        holding = existing.scalar_one_or_none()

        if holding:
            holding.quantity = ih.quantity
            holding.average_price = ih.average_price
            holding.current_price = ih.last_price
            holding.updated_at = datetime.now()
        else:
            holding = Holding(
                portfolio_id=portfolio_id,
                symbol=ih.symbol,
                isin=ih.isin,
                exchange=ih.exchange.value,
                quantity=ih.quantity,
                average_price=ih.average_price,
                current_price=ih.last_price,
            )
            db.add(holding)

        imported_count += 1

    await db.commit()

    logger.info(
        "holdings_imported_csv_mobile",
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        count=imported_count,
    )

    return {
        "message": f"Imported {imported_count} holdings from Groww CSV",
        "count": imported_count,
    }


@router.get("/{broker_type}/quotes")
async def get_quotes(
    broker_type: str,
    symbols: str,  # Comma-separated symbols
    exchange: str = "NSE",
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get market quotes for symbols.

    Returns current prices and other market data.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    symbol_list = [s.strip().upper() for s in symbols.split(",")]
    exchange_enum = Exchange.NSE if exchange.upper() == "NSE" else Exchange.BSE

    try:
        quotes = await adapter.get_quotes([(s, exchange_enum) for s in symbol_list])
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch quotes: {str(e)}",
        )

    return [
        {
            "symbol": q.symbol,
            "exchange": q.exchange.value,
            "last_price": str(q.last_price),
            "open": str(q.open_price),
            "high": str(q.high_price),
            "low": str(q.low_price),
            "close": str(q.close_price),
            "volume": q.volume,
            "change": str(q.change),
            "change_percent": str(q.change_percent),
            "bid": str(q.bid_price),
            "ask": str(q.ask_price),
            "timestamp": q.timestamp.isoformat(),
        }
        for q in quotes
    ]


@router.get("/{broker_type}/margins")
async def get_margins(
    broker_type: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get account margins/funds.

    Returns available cash, used margin, and total balance.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    try:
        margins = await adapter.get_margins()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch margins: {str(e)}",
        )

    return margins


@router.post("/{broker_type}/orders")
async def place_order(
    broker_type: str,
    symbol: str,
    side: str,  # buy or sell
    quantity: int,
    order_type: str = "market",  # market, limit, sl, sl-m
    price: Decimal | None = None,
    trigger_price: Decimal | None = None,
    exchange: str = "NSE",
    product: str = "CNC",  # CNC, MIS, NRML
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Place an order with the broker.

    Supports market, limit, and stop-loss orders.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    # Map string values to enums
    side_enum = OrderSide.BUY if side.lower() == "buy" else OrderSide.SELL
    order_type_map = {
        "market": OrderType.MARKET,
        "limit": OrderType.LIMIT,
        "sl": OrderType.SL,
        "sl-m": OrderType.SLM,
    }
    order_type_enum = order_type_map.get(order_type.lower(), OrderType.MARKET)
    exchange_enum = Exchange.NSE if exchange.upper() == "NSE" else Exchange.BSE

    order = Order(
        symbol=symbol.upper(),
        exchange=exchange_enum,
        side=side_enum,
        quantity=quantity,
        order_type=order_type_enum,
        price=price,
        trigger_price=trigger_price,
        product=product.upper(),
    )

    try:
        response = await adapter.place_order(order)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(
            "order_placement_failed",
            user_id=current_user.id,
            broker=broker_type,
            symbol=symbol,
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Order placement failed: {str(e)}",
        )

    logger.info(
        "order_placed",
        user_id=current_user.id,
        broker=broker_type,
        order_id=response.order_id,
        symbol=symbol,
        side=side,
        quantity=quantity,
    )

    return {
        "order_id": response.order_id,
        "status": response.status.value,
        "symbol": response.symbol,
        "side": response.side.value,
        "quantity": response.quantity,
        "filled_quantity": response.filled_quantity,
        "average_price": str(response.average_price) if response.average_price else None,
        "placed_at": response.placed_at.isoformat(),
    }


@router.get("/{broker_type}/orders/{order_id}")
async def get_order_status(
    broker_type: str,
    order_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get status of an order.

    Returns current order status and execution details.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    try:
        response = await adapter.get_order_status(order_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to get order status: {str(e)}",
        )

    return {
        "order_id": response.order_id,
        "status": response.status.value,
        "symbol": response.symbol,
        "side": response.side.value,
        "quantity": response.quantity,
        "filled_quantity": response.filled_quantity,
        "pending_quantity": response.pending_quantity,
        "average_price": str(response.average_price) if response.average_price else None,
        "placed_at": response.placed_at.isoformat(),
        "updated_at": response.updated_at.isoformat() if response.updated_at else None,
        "rejection_reason": response.rejection_reason,
    }


@router.delete("/{broker_type}/orders/{order_id}")
async def cancel_order(
    broker_type: str,
    order_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Cancel a pending order.

    Only works for orders that haven't been executed yet.
    """
    adapter = await get_broker_adapter(broker_type, current_user, db)

    try:
        success = await adapter.cancel_order(order_id)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to cancel order: {str(e)}",
        )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order could not be cancelled (may be already executed)",
        )

    logger.info(
        "order_cancelled",
        user_id=current_user.id,
        broker=broker_type,
        order_id=order_id,
    )

    return {"message": f"Order {order_id} cancelled successfully"}


# =============================================================================
# Smallcase Gateway Integration (OAuth-like flow for multiple brokers)
# =============================================================================


@router.get("/smallcase/config")
async def get_smallcase_config(
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Get Smallcase Gateway SDK configuration.

    Returns config needed to initialize the frontend SDK.
    """
    from vriddhi.services.smallcase_gateway import get_smallcase_gateway

    settings = get_settings()

    if not settings.smallcase.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Smallcase Gateway is not configured. Contact support.",
        )

    gateway = get_smallcase_gateway()
    config = gateway.get_sdk_config()

    return {
        "gateway": config["gateway"],
        "sdk_url": config["sdk_url"],
        "supported_brokers": config["supported_brokers"],
        "callback_url": settings.smallcase.callback_url,
    }


@router.post("/smallcase/connect")
async def create_smallcase_connect_transaction(
    broker: str | None = None,
    current_user: CurrentUser = Depends(get_current_user),
):
    """
    Create a transaction for broker connection via Smallcase Gateway.

    Args:
        broker: Optional specific broker (e.g., 'groww', 'kite', 'upstox')

    Returns:
        transactionId for frontend SDK triggerTransaction()
    """
    from vriddhi.services.smallcase_gateway import (
        SmallcaseGatewayError,
        get_smallcase_gateway,
    )

    settings = get_settings()

    if not settings.smallcase.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Smallcase Gateway is not configured.",
        )

    gateway = get_smallcase_gateway()

    try:
        result = await gateway.create_connect_transaction(
            user_id=str(current_user.id),
            broker=broker,
        )

        return {
            "transaction_id": result["transaction_id"],
            "expires_at": result["expires_at"].isoformat(),
        }

    except SmallcaseGatewayError as e:
        logger.error(
            "smallcase_connect_failed",
            user_id=str(current_user.id),
            error=str(e),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to create connection: {e.message}",
        )


@router.post("/smallcase/callback")
async def handle_smallcase_callback(
    smallcase_auth_token: str = Body(..., embed=True),
    smallcase_auth_id: str = Body(..., embed=True),
    broker: str = Body(..., embed=True),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Handle callback from Smallcase Gateway after user connects broker.

    This is called by frontend after triggerTransaction() completes.
    Stores the auth token for future API calls.
    """
    from uuid import UUID as PyUUID

    from vriddhi.utils.encryption import encrypt_value

    user_uuid = PyUUID(current_user.id)

    # Check for existing connection
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == user_uuid,
            BrokerConnection.broker == broker,
        )
    )
    connection = result.scalar_one_or_none()

    # Encrypt the auth token before storing
    encrypted_token = encrypt_value(smallcase_auth_token)

    if connection:
        connection.access_token_encrypted = encrypted_token
        connection.broker_user_id = smallcase_auth_id
        connection.is_active = True
        connection.updated_at = datetime.now()
    else:
        connection = BrokerConnection(
            user_id=user_uuid,
            broker=broker,
            broker_user_id=smallcase_auth_id,
            access_token_encrypted=encrypted_token,
            is_active=True,
        )
        db.add(connection)

    await db.commit()
    await db.refresh(connection)

    logger.info(
        "smallcase_broker_connected",
        user_id=str(current_user.id),
        broker=broker,
    )

    return BrokerConnectionResponse(
        broker_type=broker,
        is_connected=True,
        broker_user_id=smallcase_auth_id,
        connected_at=connection.created_at,
    )


@router.post("/smallcase/holdings-import")
async def create_holdings_import_transaction(
    broker: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create a transaction for importing holdings via Smallcase Gateway.

    Requires user to have already connected the broker.
    """
    from uuid import UUID as PyUUID

    from vriddhi.services.smallcase_gateway import (
        SmallcaseGatewayError,
        get_smallcase_gateway,
    )
    from vriddhi.utils.encryption import decrypt_value

    user_uuid = PyUUID(current_user.id)

    # Get user's connection
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == user_uuid,
            BrokerConnection.broker == broker,
            BrokerConnection.is_active == True,
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No active connection for broker: {broker}. Connect first.",
        )

    # Decrypt auth token
    auth_token = decrypt_value(connection.access_token_encrypted)

    gateway = get_smallcase_gateway()

    try:
        result = await gateway.create_holdings_import_transaction(auth_token)

        return {
            "transaction_id": result["transaction_id"],
            "expires_at": result["expires_at"].isoformat(),
        }

    except SmallcaseGatewayError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to create import transaction: {e.message}",
        )


@router.get("/smallcase/{broker}/holdings")
async def fetch_smallcase_holdings(
    broker: str,
    include_mf: bool = False,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetch holdings from broker via Smallcase Gateway.

    Args:
        broker: Broker key (e.g., 'groww', 'kite')
        include_mf: Include mutual fund holdings
    """
    from uuid import UUID as PyUUID

    from vriddhi.services.smallcase_gateway import (
        SmallcaseGatewayError,
        get_smallcase_gateway,
    )
    from vriddhi.utils.encryption import decrypt_value

    user_uuid = PyUUID(current_user.id)

    # Get user's connection
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == user_uuid,
            BrokerConnection.broker == broker,
            BrokerConnection.is_active == True,
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No active connection for broker: {broker}",
        )

    # Decrypt auth token
    auth_token = decrypt_value(connection.access_token_encrypted)

    gateway = get_smallcase_gateway()

    try:
        holdings = await gateway.fetch_holdings(auth_token, include_mf=include_mf)

        return {
            "broker": broker,
            "securities": holdings.get("securities", []),
            "all_securities": holdings.get("allSecurities", []),
            "total_investment": holdings.get("totalInvestment", 0),
            "current_value": holdings.get("currentValue", 0),
            "pnl": holdings.get("pnl", 0),
            "fetched_at": datetime.now().isoformat(),
        }

    except SmallcaseGatewayError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch holdings: {e.message}",
        )


@router.get("/smallcase/supported-brokers")
async def list_supported_brokers():
    """
    List all brokers supported by Smallcase Gateway.

    No authentication required.
    """
    from vriddhi.services.smallcase_gateway import SmallcaseGateway

    return {
        "brokers": [
            {"key": key, "name": name}
            for key, name in SmallcaseGateway.SUPPORTED_BROKERS.items()
        ]
    }
