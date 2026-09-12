"""
Abstract Broker Interface for Indian Stock Brokers.

Defines the unified interface that all broker adapters must implement.
Includes data classes for orders, holdings, positions, and quotes.

Supported Operations:
- OAuth authentication
- Holdings and positions retrieval
- Order placement, modification, cancellation
- Real-time quotes
- Order status tracking
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class BrokerType(Enum):
    """Supported broker types."""

    ZERODHA = "zerodha"
    UPSTOX = "upstox"
    GROWW = "groww"
    PAPER = "paper"  # Paper trading mode


class Exchange(Enum):
    """Indian stock exchanges."""

    NSE = "NSE"
    BSE = "BSE"
    NFO = "NFO"  # NSE F&O
    BFO = "BFO"  # BSE F&O
    MCX = "MCX"  # Commodities
    CDS = "CDS"  # Currency derivatives


class OrderType(Enum):
    """Order types."""

    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"  # Stop Loss
    SL_M = "SL-M"  # Stop Loss Market


class OrderSide(Enum):
    """Order side (buy/sell)."""

    BUY = "BUY"
    SELL = "SELL"


class ProductType(Enum):
    """Product/position types."""

    CNC = "CNC"  # Cash and Carry (delivery)
    MIS = "MIS"  # Margin Intraday Square-off
    NRML = "NRML"  # Normal (F&O)


class OrderValidity(Enum):
    """Order validity types."""

    DAY = "DAY"
    IOC = "IOC"  # Immediate or Cancel
    GTC = "GTC"  # Good Till Cancelled (not supported by all)


class OrderStatus(Enum):
    """Order status."""

    PENDING = "PENDING"
    OPEN = "OPEN"
    COMPLETE = "COMPLETE"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    TRIGGER_PENDING = "TRIGGER_PENDING"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    AMO_PENDING = "AMO_PENDING"  # After Market Order


@dataclass
class AuthToken:
    """Authentication token from broker."""

    access_token: str
    refresh_token: str | None
    broker: BrokerType
    user_id: str
    user_name: str | None
    email: str | None
    expires_at: datetime
    scopes: list[str] = field(default_factory=list)

    @property
    def is_expired(self) -> bool:
        """Check if token is expired."""
        return datetime.now() >= self.expires_at

    def to_dict(self) -> dict:
        """Convert to dictionary (excluding sensitive data)."""
        return {
            "broker": self.broker.value,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "expires_at": self.expires_at.isoformat(),
            "is_expired": self.is_expired,
        }


@dataclass
class Holding:
    """A holding in the demat account."""

    symbol: str
    isin: str
    exchange: Exchange
    quantity: int
    average_price: Decimal
    last_price: Decimal
    pnl: Decimal
    pnl_percent: Decimal
    day_change: Decimal
    day_change_percent: Decimal
    invested_value: Decimal
    current_value: Decimal
    collateral_quantity: int = 0  # Pledged for margin
    t1_quantity: int = 0  # T+1 holdings (not yet settled)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "symbol": self.symbol,
            "isin": self.isin,
            "exchange": self.exchange.value,
            "quantity": self.quantity,
            "average_price": str(self.average_price),
            "last_price": str(self.last_price),
            "pnl": str(self.pnl),
            "pnl_percent": str(self.pnl_percent),
            "invested_value": str(self.invested_value),
            "current_value": str(self.current_value),
            "collateral_quantity": self.collateral_quantity,
            "t1_quantity": self.t1_quantity,
        }


@dataclass
class MutualFundHolding:
    """
    Units of a mutual fund scheme held with the broker.

    Kept separate from Holding because mutual funds are held in fractional
    units, identified by ISIN rather than a trading symbol, and priced off NAV
    rather than an exchange quote.
    """

    isin: str
    scheme_name: str
    quantity: Decimal
    average_price: Decimal
    last_price: Decimal  # latest NAV
    pnl: Decimal
    folio: str | None = None
    last_price_date: date | None = None

    @property
    def invested_value(self) -> Decimal:
        return self.quantity * self.average_price

    @property
    def current_value(self) -> Decimal:
        return self.quantity * self.last_price

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "isin": self.isin,
            "scheme_name": self.scheme_name,
            "quantity": str(self.quantity),
            "average_price": str(self.average_price),
            "last_price": str(self.last_price),
            "pnl": str(self.pnl),
            "folio": self.folio,
            "invested_value": str(self.invested_value),
            "current_value": str(self.current_value),
        }


@dataclass
class Position:
    """An open position (intraday or F&O)."""

    symbol: str
    exchange: Exchange
    product: ProductType
    quantity: int
    average_price: Decimal
    last_price: Decimal
    pnl: Decimal
    buy_quantity: int
    sell_quantity: int
    buy_value: Decimal
    sell_value: Decimal
    multiplier: int = 1  # For F&O
    overnight_quantity: int = 0

    @property
    def net_quantity(self) -> int:
        """Net position quantity."""
        return self.buy_quantity - self.sell_quantity

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "product": self.product.value,
            "quantity": self.quantity,
            "average_price": str(self.average_price),
            "last_price": str(self.last_price),
            "pnl": str(self.pnl),
            "net_quantity": self.net_quantity,
        }


@dataclass
class Order:
    """Order to be placed with broker."""

    symbol: str
    exchange: Exchange
    order_type: OrderType
    side: OrderSide
    quantity: int
    product: ProductType = ProductType.CNC
    price: Decimal | None = None  # For LIMIT orders
    trigger_price: Decimal | None = None  # For SL orders
    validity: OrderValidity = OrderValidity.DAY
    disclosed_quantity: int = 0
    tag: str | None = None  # Custom tag for tracking

    def validate(self) -> list[str]:
        """Validate order parameters."""
        errors = []

        if self.quantity <= 0:
            errors.append("Quantity must be positive")

        if self.order_type == OrderType.LIMIT and self.price is None:
            errors.append("LIMIT order requires price")

        if self.order_type in [OrderType.SL, OrderType.SL_M] and self.trigger_price is None:
            errors.append("Stop Loss order requires trigger_price")

        if self.disclosed_quantity > self.quantity:
            errors.append("Disclosed quantity cannot exceed total quantity")

        return errors

    def to_dict(self) -> dict:
        """Convert to dictionary for API calls."""
        return {
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "order_type": self.order_type.value,
            "side": self.side.value,
            "quantity": self.quantity,
            "product": self.product.value,
            "price": str(self.price) if self.price else None,
            "trigger_price": str(self.trigger_price) if self.trigger_price else None,
            "validity": self.validity.value,
            "disclosed_quantity": self.disclosed_quantity,
            "tag": self.tag,
        }


@dataclass
class OrderResponse:
    """Response from order placement."""

    order_id: str
    status: OrderStatus
    symbol: str
    exchange: Exchange
    side: OrderSide
    quantity: int
    filled_quantity: int
    pending_quantity: int
    average_price: Decimal | None
    placed_at: datetime
    updated_at: datetime
    rejection_reason: str | None = None
    tag: str | None = None

    @property
    def is_complete(self) -> bool:
        """Check if order is fully executed."""
        return self.status == OrderStatus.COMPLETE

    @property
    def is_open(self) -> bool:
        """Check if order is still open."""
        return self.status in [OrderStatus.OPEN, OrderStatus.PENDING, OrderStatus.TRIGGER_PENDING]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "order_id": self.order_id,
            "status": self.status.value,
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "side": self.side.value,
            "quantity": self.quantity,
            "filled_quantity": self.filled_quantity,
            "pending_quantity": self.pending_quantity,
            "average_price": str(self.average_price) if self.average_price else None,
            "placed_at": self.placed_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "rejection_reason": self.rejection_reason,
            "tag": self.tag,
        }


@dataclass
class MarketQuote:
    """Real-time market quote."""

    symbol: str
    exchange: Exchange
    last_price: Decimal
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal  # Previous close
    volume: int
    bid_price: Decimal
    bid_quantity: int
    ask_price: Decimal
    ask_quantity: int
    timestamp: datetime
    change: Decimal
    change_percent: Decimal
    upper_circuit: Decimal | None = None
    lower_circuit: Decimal | None = None
    oi: int | None = None  # Open interest for F&O

    @property
    def spread(self) -> Decimal:
        """Bid-ask spread."""
        return self.ask_price - self.bid_price

    @property
    def spread_percent(self) -> Decimal:
        """Spread as percentage of mid price."""
        mid = (self.bid_price + self.ask_price) / 2
        if mid > 0:
            return (self.spread / mid * 100).quantize(Decimal("0.01"))
        return Decimal("0")

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "last_price": str(self.last_price),
            "open": str(self.open_price),
            "high": str(self.high_price),
            "low": str(self.low_price),
            "close": str(self.close_price),
            "volume": self.volume,
            "bid": str(self.bid_price),
            "ask": str(self.ask_price),
            "change": str(self.change),
            "change_percent": str(self.change_percent),
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class TransactionCost:
    """Transaction costs for a trade."""

    brokerage: Decimal
    stt: Decimal  # Securities Transaction Tax
    exchange_charges: Decimal
    gst: Decimal
    sebi_charges: Decimal
    stamp_duty: Decimal
    total: Decimal

    @classmethod
    def calculate(
        cls,
        value: Decimal,
        side: OrderSide,
        product: ProductType,
        is_equity: bool = True,
    ) -> "TransactionCost":
        """
        Calculate transaction costs for a trade.

        Based on typical broker charges and regulatory fees.
        """
        # Brokerage (Zerodha-like: Rs 20 flat or 0.03% whichever is lower)
        brokerage = min(Decimal("20"), value * Decimal("0.0003"))

        if is_equity and product == ProductType.CNC:
            # Delivery trades
            if side == OrderSide.BUY:
                stt = value * Decimal("0.001")  # 0.1% on buy
            else:
                stt = value * Decimal("0.001")  # 0.1% on sell
            exchange_charges = value * Decimal("0.0000345")  # NSE charges
        else:
            # Intraday/F&O
            if side == OrderSide.SELL:
                stt = value * Decimal("0.00025")  # 0.025% on sell
            else:
                stt = Decimal("0")
            exchange_charges = value * Decimal("0.0000345")

        # GST on brokerage and exchange charges
        gst = (brokerage + exchange_charges) * Decimal("0.18")

        # SEBI charges
        sebi_charges = value * Decimal("0.000001")  # Rs 10 per crore

        # Stamp duty (varies by state, using Maharashtra rates)
        if side == OrderSide.BUY:
            stamp_duty = value * Decimal("0.00015")  # 0.015%
        else:
            stamp_duty = Decimal("0")

        total = brokerage + stt + exchange_charges + gst + sebi_charges + stamp_duty

        return cls(
            brokerage=brokerage.quantize(Decimal("0.01"), ROUND_HALF_UP),
            stt=stt.quantize(Decimal("0.01"), ROUND_HALF_UP),
            exchange_charges=exchange_charges.quantize(Decimal("0.01"), ROUND_HALF_UP),
            gst=gst.quantize(Decimal("0.01"), ROUND_HALF_UP),
            sebi_charges=sebi_charges.quantize(Decimal("0.01"), ROUND_HALF_UP),
            stamp_duty=stamp_duty.quantize(Decimal("0.01"), ROUND_HALF_UP),
            total=total.quantize(Decimal("0.01"), ROUND_HALF_UP),
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "brokerage": str(self.brokerage),
            "stt": str(self.stt),
            "exchange_charges": str(self.exchange_charges),
            "gst": str(self.gst),
            "sebi_charges": str(self.sebi_charges),
            "stamp_duty": str(self.stamp_duty),
            "total": str(self.total),
        }


class BrokerAdapter(ABC):
    """
    Abstract base class for broker adapters.

    All broker implementations must inherit from this class
    and implement the abstract methods.
    """

    def __init__(self, broker_type: BrokerType):
        """Initialize adapter."""
        self.broker_type = broker_type
        self.auth_token: AuthToken | None = None
        self.logger = logger.bind(broker=broker_type.value)

    @property
    def is_authenticated(self) -> bool:
        """Check if adapter is authenticated."""
        return self.auth_token is not None and not self.auth_token.is_expired

    @abstractmethod
    async def get_login_url(self, redirect_uri: str) -> str:
        """
        Get OAuth login URL for broker.

        Args:
            redirect_uri: Callback URL after authentication

        Returns:
            Login URL to redirect user to
        """
        pass

    @abstractmethod
    async def authenticate(self, auth_code: str, redirect_uri: str) -> AuthToken:
        """
        Complete OAuth authentication.

        Args:
            auth_code: Authorization code from callback
            redirect_uri: Redirect URI used in login

        Returns:
            AuthToken with access credentials
        """
        pass

    @abstractmethod
    async def refresh_token(self) -> AuthToken:
        """
        Refresh expired access token.

        Returns:
            New AuthToken
        """
        pass

    @abstractmethod
    async def get_holdings(self) -> list[Holding]:
        """
        Get current holdings in demat account.

        Returns:
            List of holdings
        """
        pass

    async def get_mutual_fund_holdings(self) -> list[MutualFundHolding]:
        """
        Get mutual fund units held through the broker.

        Not abstract: brokers without a mutual fund desk simply have none, and
        the default keeps existing adapters working.

        Returns:
            List of mutual fund holdings, empty when unsupported
        """
        return []

    @abstractmethod
    async def get_positions(self) -> list[Position]:
        """
        Get open positions (intraday and F&O).

        Returns:
            List of positions
        """
        pass

    @abstractmethod
    async def get_quote(self, symbol: str, exchange: Exchange) -> MarketQuote:
        """
        Get real-time quote for a symbol.

        Args:
            symbol: Trading symbol
            exchange: Exchange

        Returns:
            MarketQuote with current prices
        """
        pass

    @abstractmethod
    async def get_quotes(self, symbols: list[tuple[str, Exchange]]) -> list[MarketQuote]:
        """
        Get quotes for multiple symbols.

        Args:
            symbols: List of (symbol, exchange) tuples

        Returns:
            List of MarketQuotes
        """
        pass

    @abstractmethod
    async def place_order(self, order: Order) -> OrderResponse:
        """
        Place an order.

        Args:
            order: Order to place

        Returns:
            OrderResponse with order ID and status
        """
        pass

    @abstractmethod
    async def modify_order(
        self,
        order_id: str,
        quantity: int | None = None,
        price: Decimal | None = None,
        trigger_price: Decimal | None = None,
        order_type: OrderType | None = None,
    ) -> OrderResponse:
        """
        Modify an open order.

        Args:
            order_id: Order ID to modify
            quantity: New quantity (optional)
            price: New price (optional)
            trigger_price: New trigger price (optional)
            order_type: New order type (optional)

        Returns:
            Updated OrderResponse
        """
        pass

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        """
        Cancel an open order.

        Args:
            order_id: Order ID to cancel

        Returns:
            True if cancelled successfully
        """
        pass

    @abstractmethod
    async def get_order_status(self, order_id: str) -> OrderResponse:
        """
        Get current status of an order.

        Args:
            order_id: Order ID

        Returns:
            OrderResponse with current status
        """
        pass

    @abstractmethod
    async def get_order_history(self, order_id: str) -> list[dict]:
        """
        Get order modification history.

        Args:
            order_id: Order ID

        Returns:
            List of order events
        """
        pass

    @abstractmethod
    async def get_trades(self, order_id: str | None = None) -> list[dict]:
        """
        Get executed trades.

        Args:
            order_id: Filter by order ID (optional)

        Returns:
            List of trade dictionaries
        """
        pass

    @abstractmethod
    async def get_margins(self) -> dict:
        """
        Get available margins.

        Returns:
            Dictionary with margin details
        """
        pass

    @abstractmethod
    async def get_funds(self) -> dict:
        """
        Get fund details (available cash, used margin, etc.).

        Returns:
            Dictionary with fund details
        """
        pass

    # Utility methods (non-abstract)

    async def place_orders_batch(self, orders: list[Order]) -> list[OrderResponse]:
        """
        Place multiple orders.

        Default implementation places orders sequentially.
        Override for batch API support.

        Args:
            orders: List of orders to place

        Returns:
            List of OrderResponses
        """
        responses = []
        for order in orders:
            try:
                response = await self.place_order(order)
                responses.append(response)
            except Exception as e:
                self.logger.error("order_failed", symbol=order.symbol, error=str(e))
                # Create failed response
                responses.append(
                    OrderResponse(
                        order_id="",
                        status=OrderStatus.REJECTED,
                        symbol=order.symbol,
                        exchange=order.exchange,
                        side=order.side,
                        quantity=order.quantity,
                        filled_quantity=0,
                        pending_quantity=order.quantity,
                        average_price=None,
                        placed_at=datetime.now(),
                        updated_at=datetime.now(),
                        rejection_reason=str(e),
                    )
                )
        return responses

    def calculate_transaction_cost(
        self,
        value: Decimal,
        side: OrderSide,
        product: ProductType = ProductType.CNC,
    ) -> TransactionCost:
        """
        Calculate transaction costs for a trade value.

        Args:
            value: Trade value
            side: Buy or Sell
            product: Product type

        Returns:
            TransactionCost breakdown
        """
        return TransactionCost.calculate(value, side, product)

    def validate_order(self, order: Order) -> list[str]:
        """
        Validate order before placement.

        Args:
            order: Order to validate

        Returns:
            List of validation errors (empty if valid)
        """
        return order.validate()
