"""
WebSocket routes for real-time updates.

Provides WebSocket endpoints for:
- Market price streaming
- Portfolio value updates
- Order execution status
- Notifications
"""

import json
from typing import Optional

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException, status
from jose import jwt, JWTError

from tensor_portfolio.config import get_settings
from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.services.websocket_service import (
    ConnectionManager,
    WebSocketMessage,
    MessageType,
    SubscriptionType,
    get_connection_manager,
    PriceStreamService,
    PortfolioStreamService,
    OrderStreamService,
    NotificationStreamService,
)

logger = structlog.get_logger(__name__)
router = APIRouter()


async def get_user_from_token(token: str) -> Optional[dict]:
    """
    Validate WebSocket token and extract user info.

    Args:
        token: JWT token

    Returns:
        User info dict or None if invalid
    """
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id = payload.get("sub")
        email = payload.get("email")

        if not user_id:
            return None

        return {
            "user_id": user_id,
            "email": email,
        }
    except JWTError as e:
        logger.warning("websocket_auth_failed", error=str(e))
        return None


@router.websocket("/stream")
async def websocket_stream(
    websocket: WebSocket,
    token: str = Query(..., description="JWT authentication token"),
):
    """
    Main WebSocket endpoint for real-time updates.

    Authentication is required via the token query parameter.

    Message Protocol:
    - Client sends JSON messages with 'action' field
    - Server sends JSON messages with 'type' and 'data' fields

    Actions:
    - subscribe: Subscribe to a channel (data: {channel: string})
    - unsubscribe: Unsubscribe from a channel (data: {channel: string})
    - heartbeat: Keep connection alive

    Channels:
    - prices:SYMBOL (e.g., prices:RELIANCE) - Price updates for a symbol
    - prices:all - All price updates
    - portfolio:UUID - Portfolio value updates
    - orders:USER_ID - Order status updates
    - notifications - User notifications
    """
    # Authenticate
    user = await get_user_from_token(token)
    if not user:
        await websocket.close(code=4001, reason="Authentication failed")
        return

    user_id = user["user_id"]

    # Accept connection
    await websocket.accept()

    # Get connection manager
    manager = get_connection_manager()

    # Register connection
    connection = await manager.connect(websocket, user_id)
    connection_id = connection.connection_id

    logger.info(
        "websocket_stream_connected",
        connection_id=connection_id,
        user_id=user_id,
    )

    try:
        # Auto-subscribe to user notifications
        await manager.subscribe(connection_id, f"notifications:{user_id}")

        while True:
            # Receive message
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
                action = message.get("action")
                payload = message.get("data", {})

                if action == "subscribe":
                    channel = payload.get("channel")
                    if channel:
                        # Validate channel format and permissions
                        if await _validate_channel_subscription(channel, user_id):
                            await manager.subscribe(connection_id, channel)
                        else:
                            await manager.send_to_connection(
                                connection_id,
                                WebSocketMessage(
                                    type=MessageType.ERROR,
                                    data={"message": f"Cannot subscribe to channel: {channel}"},
                                ),
                            )

                elif action == "unsubscribe":
                    channel = payload.get("channel")
                    if channel:
                        await manager.unsubscribe(connection_id, channel)

                elif action == "heartbeat":
                    await manager.handle_heartbeat(connection_id)

                else:
                    await manager.send_to_connection(
                        connection_id,
                        WebSocketMessage(
                            type=MessageType.ERROR,
                            data={"message": f"Unknown action: {action}"},
                        ),
                    )

            except json.JSONDecodeError:
                await manager.send_to_connection(
                    connection_id,
                    WebSocketMessage(
                        type=MessageType.ERROR,
                        data={"message": "Invalid JSON"},
                    ),
                )

    except WebSocketDisconnect:
        logger.info(
            "websocket_stream_disconnected",
            connection_id=connection_id,
            user_id=user_id,
        )
    except Exception as e:
        logger.error(
            "websocket_stream_error",
            connection_id=connection_id,
            user_id=user_id,
            error=str(e),
        )
    finally:
        await manager.disconnect(connection_id)


async def _validate_channel_subscription(channel: str, user_id: str) -> bool:
    """
    Validate if a user can subscribe to a channel.

    Args:
        channel: Channel name
        user_id: User ID

    Returns:
        True if subscription is allowed
    """
    parts = channel.split(":", 1)
    if len(parts) != 2:
        # Single-part channels like "prices:all" are public
        return channel in ["prices:all"]

    channel_type, channel_id = parts

    # Prices are public
    if channel_type == "prices":
        return True

    # Portfolio channels require ownership (would check DB in production)
    if channel_type == "portfolio":
        # In production, verify user owns the portfolio
        return True

    # Order channels must match user
    if channel_type == "orders":
        return channel_id == user_id

    # Notification channels must match user
    if channel_type == "notifications":
        return channel_id == user_id

    return False


@router.websocket("/prices")
async def websocket_prices(
    websocket: WebSocket,
    symbols: str = Query(default="", description="Comma-separated list of symbols"),
):
    """
    Simplified WebSocket endpoint for price streaming only.

    Does not require authentication for price data.

    Args:
        symbols: Comma-separated list of stock symbols to subscribe to
    """
    await websocket.accept()

    manager = get_connection_manager()
    # Use anonymous user for price-only stream
    connection = await manager.connect(websocket, f"anon_{id(websocket)}")
    connection_id = connection.connection_id

    try:
        # Subscribe to requested symbols
        symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]

        if not symbol_list:
            # Subscribe to all prices if no specific symbols
            await manager.subscribe(connection_id, "prices:all")
        else:
            for symbol in symbol_list:
                await manager.subscribe(connection_id, f"prices:{symbol}")

        # Keep connection alive
        while True:
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
                action = message.get("action")

                if action == "heartbeat":
                    await manager.handle_heartbeat(connection_id)
                elif action == "subscribe":
                    symbol = message.get("data", {}).get("symbol", "").upper()
                    if symbol:
                        await manager.subscribe(connection_id, f"prices:{symbol}")
                elif action == "unsubscribe":
                    symbol = message.get("data", {}).get("symbol", "").upper()
                    if symbol:
                        await manager.unsubscribe(connection_id, f"prices:{symbol}")

            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(connection_id)


@router.get("/status")
async def websocket_status(
    current_user: dict = Depends(get_current_user),
):
    """Get WebSocket server status and statistics."""
    manager = get_connection_manager()
    stats = manager.get_stats()

    return {
        "status": "running",
        "connections": stats,
    }


# Helper functions for publishing updates (used by other services)

async def publish_price_update(
    symbol: str,
    exchange: str,
    price: float,
    change: float,
    change_pct: float,
    volume: int,
):
    """
    Publish a price update to WebSocket clients.

    Can be called by background workers or API routes.
    """
    manager = get_connection_manager()
    price_service = PriceStreamService(manager)

    await price_service.publish_price(
        symbol=symbol,
        exchange=exchange,
        price=price,
        change=change,
        change_pct=change_pct,
        volume=volume,
    )


async def publish_portfolio_update(
    user_id: str,
    portfolio_id: str,
    total_value: float,
    day_change: float,
    day_change_pct: float,
):
    """Publish a portfolio value update to WebSocket clients."""
    manager = get_connection_manager()
    portfolio_service = PortfolioStreamService(manager)

    await portfolio_service.publish_portfolio_update(
        user_id=user_id,
        portfolio_id=portfolio_id,
        total_value=total_value,
        day_change=day_change,
        day_change_pct=day_change_pct,
    )


async def publish_order_update(
    user_id: str,
    order_id: str,
    status: str,
    symbol: str,
    quantity: int,
    price: Optional[float],
    filled_quantity: int,
    message: Optional[str],
):
    """Publish an order status update to WebSocket clients."""
    manager = get_connection_manager()
    order_service = OrderStreamService(manager)

    await order_service.publish_order_update(
        user_id=user_id,
        order_id=order_id,
        status=status,
        symbol=symbol,
        quantity=quantity,
        price=price,
        filled_quantity=filled_quantity,
        message_text=message,
    )


async def publish_notification(
    user_id: str,
    notification_type: str,
    title: str,
    message: str,
    priority: str = "medium",
    action_url: Optional[str] = None,
):
    """Publish a notification to WebSocket clients."""
    manager = get_connection_manager()
    notification_service = NotificationStreamService(manager)

    await notification_service.publish_notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        message=message,
        priority=priority,
        action_url=action_url,
    )
