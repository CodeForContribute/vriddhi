"""
WebSocket Service for Real-time Updates.

Provides real-time streaming of:
- Market prices
- Portfolio value updates
- Order execution status
- Notifications and alerts

Uses FastAPI WebSocket with connection management.
"""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Optional, Set
from uuid import uuid4

import structlog

logger = structlog.get_logger(__name__)


class MessageType(str, Enum):
    """Types of WebSocket messages."""
    # System messages
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    HEARTBEAT = "heartbeat"
    SUBSCRIBE = "subscribe"
    UNSUBSCRIBE = "unsubscribe"
    SUBSCRIBED = "subscribed"
    UNSUBSCRIBED = "unsubscribed"

    # Market data
    PRICE_UPDATE = "price_update"
    QUOTE = "quote"
    TRADE = "trade"
    MARKET_STATUS = "market_status"

    # Portfolio updates
    PORTFOLIO_VALUE = "portfolio_value"
    HOLDING_UPDATE = "holding_update"
    PNL_UPDATE = "pnl_update"

    # Order updates
    ORDER_PLACED = "order_placed"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_REJECTED = "order_rejected"

    # Notifications
    NOTIFICATION = "notification"
    ALERT = "alert"

    # Optimization
    OPTIMIZATION_PROGRESS = "optimization_progress"
    OPTIMIZATION_COMPLETE = "optimization_complete"


class SubscriptionType(str, Enum):
    """Types of subscriptions available."""
    PRICES = "prices"           # Real-time price updates
    PORTFOLIO = "portfolio"     # Portfolio value updates
    ORDERS = "orders"           # Order status updates
    NOTIFICATIONS = "notifications"  # Alerts and notifications
    OPTIMIZATION = "optimization"    # Optimization job updates


@dataclass
class WebSocketMessage:
    """Standard WebSocket message format."""
    type: MessageType
    data: Any
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    correlation_id: Optional[str] = None

    def to_json(self) -> str:
        """Convert message to JSON string."""
        return json.dumps({
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "correlation_id": self.correlation_id,
        })

    @classmethod
    def from_json(cls, json_str: str) -> "WebSocketMessage":
        """Create message from JSON string."""
        data = json.loads(json_str)
        return cls(
            type=MessageType(data.get("type", "error")),
            data=data.get("data"),
            timestamp=data.get("timestamp", datetime.utcnow().isoformat()),
            correlation_id=data.get("correlation_id"),
        )


@dataclass
class Connection:
    """Represents a WebSocket connection."""
    connection_id: str
    user_id: str
    websocket: Any  # FastAPI WebSocket object
    subscriptions: Set[str] = field(default_factory=set)
    connected_at: datetime = field(default_factory=datetime.utcnow)
    last_heartbeat: datetime = field(default_factory=datetime.utcnow)

    def is_subscribed(self, channel: str) -> bool:
        """Check if connection is subscribed to a channel."""
        return channel in self.subscriptions


class ConnectionManager:
    """
    Manages WebSocket connections and message broadcasting.

    Features:
    - Connection tracking per user
    - Channel-based subscriptions
    - Broadcast to specific channels
    - Heartbeat monitoring
    """

    def __init__(self):
        # Active connections: connection_id -> Connection
        self._connections: dict[str, Connection] = {}
        # User connections: user_id -> set of connection_ids
        self._user_connections: dict[str, Set[str]] = {}
        # Channel subscriptions: channel -> set of connection_ids
        self._channel_subscriptions: dict[str, Set[str]] = {}
        # Heartbeat interval in seconds
        self._heartbeat_interval = 30
        # Background tasks
        self._tasks: list[asyncio.Task] = []

    async def connect(self, websocket, user_id: str) -> Connection:
        """
        Accept a new WebSocket connection.

        Args:
            websocket: FastAPI WebSocket object
            user_id: User ID

        Returns:
            Connection object
        """
        connection_id = str(uuid4())

        connection = Connection(
            connection_id=connection_id,
            user_id=user_id,
            websocket=websocket,
        )

        self._connections[connection_id] = connection

        # Track user connections
        if user_id not in self._user_connections:
            self._user_connections[user_id] = set()
        self._user_connections[user_id].add(connection_id)

        logger.info(
            "websocket_connected",
            connection_id=connection_id,
            user_id=user_id,
            total_connections=len(self._connections),
        )

        # Send connected message
        await self.send_to_connection(
            connection_id,
            WebSocketMessage(
                type=MessageType.CONNECTED,
                data={
                    "connection_id": connection_id,
                    "server_time": datetime.utcnow().isoformat(),
                    "heartbeat_interval": self._heartbeat_interval,
                },
            ),
        )

        return connection

    async def disconnect(self, connection_id: str):
        """
        Handle WebSocket disconnection.

        Args:
            connection_id: Connection ID
        """
        connection = self._connections.get(connection_id)
        if not connection:
            return

        # Remove from user connections
        user_id = connection.user_id
        if user_id in self._user_connections:
            self._user_connections[user_id].discard(connection_id)
            if not self._user_connections[user_id]:
                del self._user_connections[user_id]

        # Remove from channel subscriptions
        for channel in connection.subscriptions:
            if channel in self._channel_subscriptions:
                self._channel_subscriptions[channel].discard(connection_id)

        # Remove connection
        del self._connections[connection_id]

        logger.info(
            "websocket_disconnected",
            connection_id=connection_id,
            user_id=user_id,
            total_connections=len(self._connections),
        )

    async def subscribe(self, connection_id: str, channel: str) -> bool:
        """
        Subscribe a connection to a channel.

        Args:
            connection_id: Connection ID
            channel: Channel name (e.g., "prices:RELIANCE", "portfolio:uuid")

        Returns:
            True if subscription successful
        """
        connection = self._connections.get(connection_id)
        if not connection:
            return False

        connection.subscriptions.add(channel)

        if channel not in self._channel_subscriptions:
            self._channel_subscriptions[channel] = set()
        self._channel_subscriptions[channel].add(connection_id)

        logger.debug(
            "websocket_subscribed",
            connection_id=connection_id,
            channel=channel,
        )

        # Confirm subscription
        await self.send_to_connection(
            connection_id,
            WebSocketMessage(
                type=MessageType.SUBSCRIBED,
                data={"channel": channel},
            ),
        )

        return True

    async def unsubscribe(self, connection_id: str, channel: str) -> bool:
        """
        Unsubscribe a connection from a channel.

        Args:
            connection_id: Connection ID
            channel: Channel name

        Returns:
            True if unsubscription successful
        """
        connection = self._connections.get(connection_id)
        if not connection:
            return False

        connection.subscriptions.discard(channel)

        if channel in self._channel_subscriptions:
            self._channel_subscriptions[channel].discard(connection_id)

        await self.send_to_connection(
            connection_id,
            WebSocketMessage(
                type=MessageType.UNSUBSCRIBED,
                data={"channel": channel},
            ),
        )

        return True

    async def send_to_connection(self, connection_id: str, message: WebSocketMessage):
        """
        Send a message to a specific connection.

        Args:
            connection_id: Connection ID
            message: Message to send
        """
        connection = self._connections.get(connection_id)
        if not connection:
            return

        try:
            await connection.websocket.send_text(message.to_json())
        except Exception as e:
            logger.warning(
                "websocket_send_failed",
                connection_id=connection_id,
                error=str(e),
            )
            await self.disconnect(connection_id)

    async def send_to_user(self, user_id: str, message: WebSocketMessage):
        """
        Send a message to all connections of a user.

        Args:
            user_id: User ID
            message: Message to send
        """
        connection_ids = self._user_connections.get(user_id, set())
        for connection_id in list(connection_ids):
            await self.send_to_connection(connection_id, message)

    async def broadcast_to_channel(self, channel: str, message: WebSocketMessage):
        """
        Broadcast a message to all subscribers of a channel.

        Args:
            channel: Channel name
            message: Message to broadcast
        """
        connection_ids = self._channel_subscriptions.get(channel, set())
        for connection_id in list(connection_ids):
            await self.send_to_connection(connection_id, message)

    async def broadcast_all(self, message: WebSocketMessage):
        """
        Broadcast a message to all connected clients.

        Args:
            message: Message to broadcast
        """
        for connection_id in list(self._connections.keys()):
            await self.send_to_connection(connection_id, message)

    def get_connection(self, connection_id: str) -> Optional[Connection]:
        """Get a connection by ID."""
        return self._connections.get(connection_id)

    def get_user_connections(self, user_id: str) -> list[Connection]:
        """Get all connections for a user."""
        connection_ids = self._user_connections.get(user_id, set())
        return [
            self._connections[cid]
            for cid in connection_ids
            if cid in self._connections
        ]

    def get_channel_subscribers(self, channel: str) -> int:
        """Get number of subscribers for a channel."""
        return len(self._channel_subscriptions.get(channel, set()))

    def get_stats(self) -> dict:
        """Get connection statistics."""
        return {
            "total_connections": len(self._connections),
            "total_users": len(self._user_connections),
            "total_channels": len(self._channel_subscriptions),
            "channels": {
                channel: len(subs)
                for channel, subs in self._channel_subscriptions.items()
            },
        }

    async def handle_heartbeat(self, connection_id: str):
        """Update last heartbeat time for a connection."""
        connection = self._connections.get(connection_id)
        if connection:
            connection.last_heartbeat = datetime.utcnow()
            await self.send_to_connection(
                connection_id,
                WebSocketMessage(
                    type=MessageType.HEARTBEAT,
                    data={"server_time": datetime.utcnow().isoformat()},
                ),
            )

    async def start_heartbeat_monitor(self):
        """Start background task to monitor connection heartbeats."""
        async def monitor():
            while True:
                await asyncio.sleep(self._heartbeat_interval)
                now = datetime.utcnow()
                stale_connections = []

                for conn_id, conn in self._connections.items():
                    age = (now - conn.last_heartbeat).total_seconds()
                    if age > self._heartbeat_interval * 3:
                        stale_connections.append(conn_id)

                for conn_id in stale_connections:
                    logger.info(
                        "websocket_stale_connection",
                        connection_id=conn_id,
                    )
                    await self.disconnect(conn_id)

        task = asyncio.create_task(monitor())
        self._tasks.append(task)

    async def stop(self):
        """Stop all background tasks and close connections."""
        for task in self._tasks:
            task.cancel()

        for connection_id in list(self._connections.keys()):
            await self.disconnect(connection_id)


# Global connection manager instance
_connection_manager: Optional[ConnectionManager] = None


def get_connection_manager() -> ConnectionManager:
    """Get the global connection manager instance."""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = ConnectionManager()
    return _connection_manager


class PriceStreamService:
    """Service for streaming real-time price updates."""

    def __init__(self, connection_manager: ConnectionManager):
        self.manager = connection_manager
        self._price_cache: dict[str, dict] = {}

    async def publish_price(
        self,
        symbol: str,
        exchange: str,
        price: float,
        change: float,
        change_pct: float,
        volume: int,
    ):
        """
        Publish a price update to all subscribers.

        Args:
            symbol: Stock symbol
            exchange: Exchange (NSE/BSE)
            price: Current price
            change: Price change
            change_pct: Price change percentage
            volume: Trading volume
        """
        channel = f"prices:{symbol}"
        all_prices_channel = "prices:all"

        data = {
            "symbol": symbol,
            "exchange": exchange,
            "price": price,
            "change": change,
            "change_pct": change_pct,
            "volume": volume,
            "timestamp": datetime.utcnow().isoformat(),
        }

        self._price_cache[symbol] = data

        message = WebSocketMessage(
            type=MessageType.PRICE_UPDATE,
            data=data,
        )

        # Broadcast to symbol-specific channel
        await self.manager.broadcast_to_channel(channel, message)
        # Broadcast to all prices channel
        await self.manager.broadcast_to_channel(all_prices_channel, message)

    def get_cached_price(self, symbol: str) -> Optional[dict]:
        """Get cached price for a symbol."""
        return self._price_cache.get(symbol)


class PortfolioStreamService:
    """Service for streaming portfolio updates."""

    def __init__(self, connection_manager: ConnectionManager):
        self.manager = connection_manager

    async def publish_portfolio_update(
        self,
        user_id: str,
        portfolio_id: str,
        total_value: float,
        day_change: float,
        day_change_pct: float,
    ):
        """
        Publish a portfolio value update.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID
            total_value: Current portfolio value
            day_change: Day's change in value
            day_change_pct: Day's change percentage
        """
        data = {
            "portfolio_id": portfolio_id,
            "total_value": total_value,
            "day_change": day_change,
            "day_change_pct": day_change_pct,
            "timestamp": datetime.utcnow().isoformat(),
        }

        message = WebSocketMessage(
            type=MessageType.PORTFOLIO_VALUE,
            data=data,
        )

        # Send to all user connections subscribed to this portfolio
        channel = f"portfolio:{portfolio_id}"
        await self.manager.broadcast_to_channel(channel, message)

    async def publish_holding_update(
        self,
        user_id: str,
        portfolio_id: str,
        symbol: str,
        quantity: float,
        value: float,
        pnl: float,
    ):
        """Publish a holding update."""
        data = {
            "portfolio_id": portfolio_id,
            "symbol": symbol,
            "quantity": quantity,
            "value": value,
            "pnl": pnl,
            "timestamp": datetime.utcnow().isoformat(),
        }

        message = WebSocketMessage(
            type=MessageType.HOLDING_UPDATE,
            data=data,
        )

        channel = f"portfolio:{portfolio_id}"
        await self.manager.broadcast_to_channel(channel, message)


class OrderStreamService:
    """Service for streaming order updates."""

    def __init__(self, connection_manager: ConnectionManager):
        self.manager = connection_manager

    async def publish_order_update(
        self,
        user_id: str,
        order_id: str,
        status: str,
        symbol: str,
        quantity: int,
        price: Optional[float],
        filled_quantity: int,
        message_text: Optional[str],
    ):
        """
        Publish an order status update.

        Args:
            user_id: User ID
            order_id: Order ID
            status: Order status (placed, filled, cancelled, rejected)
            symbol: Stock symbol
            quantity: Order quantity
            price: Order price
            filled_quantity: Filled quantity
            message_text: Status message
        """
        message_type = {
            "placed": MessageType.ORDER_PLACED,
            "filled": MessageType.ORDER_FILLED,
            "complete": MessageType.ORDER_FILLED,
            "cancelled": MessageType.ORDER_CANCELLED,
            "rejected": MessageType.ORDER_REJECTED,
        }.get(status.lower(), MessageType.ORDER_PLACED)

        data = {
            "order_id": order_id,
            "status": status,
            "symbol": symbol,
            "quantity": quantity,
            "price": price,
            "filled_quantity": filled_quantity,
            "message": message_text,
            "timestamp": datetime.utcnow().isoformat(),
        }

        message = WebSocketMessage(
            type=message_type,
            data=data,
        )

        # Send to user
        await self.manager.send_to_user(user_id, message)

        # Also broadcast to orders channel for the user
        channel = f"orders:{user_id}"
        await self.manager.broadcast_to_channel(channel, message)


class NotificationStreamService:
    """Service for streaming notifications."""

    def __init__(self, connection_manager: ConnectionManager):
        self.manager = connection_manager

    async def publish_notification(
        self,
        user_id: str,
        notification_type: str,
        title: str,
        message: str,
        priority: str = "medium",
        action_url: Optional[str] = None,
    ):
        """
        Publish a notification to a user.

        Args:
            user_id: User ID
            notification_type: Type of notification
            title: Notification title
            message: Notification message
            priority: Priority level
            action_url: Optional action URL
        """
        data = {
            "notification_type": notification_type,
            "title": title,
            "message": message,
            "priority": priority,
            "action_url": action_url,
            "timestamp": datetime.utcnow().isoformat(),
        }

        ws_message = WebSocketMessage(
            type=MessageType.NOTIFICATION,
            data=data,
        )

        await self.manager.send_to_user(user_id, ws_message)

    async def publish_alert(
        self,
        user_id: str,
        alert_type: str,
        symbol: Optional[str],
        title: str,
        message: str,
        severity: str = "info",
    ):
        """
        Publish an alert to a user.

        Args:
            user_id: User ID
            alert_type: Type of alert (price_alert, risk_alert, etc.)
            symbol: Related symbol (if applicable)
            title: Alert title
            message: Alert message
            severity: Severity level (info, warning, critical)
        """
        data = {
            "alert_type": alert_type,
            "symbol": symbol,
            "title": title,
            "message": message,
            "severity": severity,
            "timestamp": datetime.utcnow().isoformat(),
        }

        ws_message = WebSocketMessage(
            type=MessageType.ALERT,
            data=data,
        )

        await self.manager.send_to_user(user_id, ws_message)
