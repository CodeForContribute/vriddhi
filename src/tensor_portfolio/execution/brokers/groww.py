"""
Groww Broker Adapter.

Groww does not provide an official trading API for retail users.
This adapter provides:
- CSV import for holdings
- Paper trading mode for testing
- Quote fetching via public endpoints

For actual trading, users should use Groww's mobile app or web interface.
"""

import csv
from datetime import datetime, timedelta
from decimal import Decimal
from io import StringIO
from typing import Optional
from pathlib import Path

import httpx
import structlog

from tensor_portfolio.execution.brokers.base import (
    BrokerAdapter,
    BrokerType,
    AuthToken,
    Holding,
    Position,
    Order,
    OrderType,
    OrderSide,
    OrderStatus,
    OrderResponse,
    MarketQuote,
    Exchange,
    ProductType,
)

logger = structlog.get_logger(__name__)


class GrowwAdapter(BrokerAdapter):
    """
    Groww adapter with limited functionality.

    Supports:
    - Holdings import from CSV export
    - Paper trading mode
    - Basic quote fetching

    Does NOT support:
    - Live order placement (no official API)
    - Real-time streaming
    - OAuth authentication

    For portfolio tracking, users should export their holdings
    from Groww and import via CSV.
    """

    # Groww's public quote endpoint (unofficial)
    QUOTE_URL = "https://groww.in/v1/api/stocks_data/v1/accord_points/exchange/{exchange}/segment/CASH/{symbol}/latest"

    def __init__(self, paper_trading: bool = True):
        """
        Initialize Groww adapter.

        Args:
            paper_trading: Enable paper trading mode (default True)
        """
        super().__init__(BrokerType.GROWW)
        self.paper_trading = paper_trading
        self.client = httpx.AsyncClient(timeout=30.0)

        # Paper trading state
        self._holdings: list[Holding] = []
        self._positions: list[Position] = []
        self._orders: dict[str, OrderResponse] = {}
        self._order_counter = 0
        self._cash_balance = Decimal("1000000")  # 10 lakh paper money

        # Create mock auth token for paper trading
        if paper_trading:
            self.auth_token = AuthToken(
                access_token="paper_trading_token",
                refresh_token=None,
                broker=BrokerType.GROWW,
                user_id="paper_user",
                user_name="Paper Trading User",
                email="paper@example.com",
                expires_at=datetime.now() + timedelta(days=365),
                scopes=["paper_trading"],
            )

    async def get_login_url(self, redirect_uri: str) -> str:
        """
        Groww does not support OAuth login.

        Returns information URL instead.
        """
        return "https://groww.in/stocks"

    async def authenticate(self, auth_code: str, redirect_uri: str) -> AuthToken:
        """
        Groww does not support API authentication.

        For paper trading, returns a mock token.
        For real usage, import holdings from CSV.
        """
        if self.paper_trading:
            self.logger.info("paper_trading_enabled")
            return self.auth_token

        raise NotImplementedError(
            "Groww does not provide an official trading API. "
            "Use import_holdings_from_csv() to import your holdings, "
            "or enable paper_trading mode for testing."
        )

    async def refresh_token(self) -> AuthToken:
        """Token refresh not applicable for Groww."""
        if self.paper_trading:
            return self.auth_token
        raise NotImplementedError("Groww does not support token refresh")

    def import_holdings_from_csv(
        self,
        csv_content: str,
    ) -> list[Holding]:
        """
        Import holdings from Groww CSV export.

        Expected CSV format:
        Symbol, ISIN, Quantity, Avg Cost, LTP, Current Value, P&L, P&L %

        Args:
            csv_content: CSV file content as string

        Returns:
            List of imported holdings
        """
        reader = csv.DictReader(StringIO(csv_content))

        holdings = []
        for row in reader:
            try:
                # Handle different CSV column name variations
                symbol = row.get("Symbol") or row.get("symbol") or row.get("Stock Symbol", "")
                isin = row.get("ISIN") or row.get("isin", "")
                quantity = int(row.get("Quantity") or row.get("quantity") or row.get("Qty", 0))
                avg_price = Decimal(str(row.get("Avg Cost") or row.get("Average Price") or row.get("avg_cost", 0)).replace(",", ""))
                last_price = Decimal(str(row.get("LTP") or row.get("Current Price") or row.get("ltp", 0)).replace(",", ""))

                if not symbol or quantity <= 0:
                    continue

                pnl = (last_price - avg_price) * quantity
                pnl_pct = ((last_price / avg_price - 1) * 100) if avg_price > 0 else Decimal("0")

                holding = Holding(
                    symbol=symbol.upper().replace(" ", ""),
                    isin=isin,
                    exchange=Exchange.NSE,  # Default to NSE
                    quantity=quantity,
                    average_price=avg_price,
                    last_price=last_price,
                    pnl=pnl,
                    pnl_percent=pnl_pct,
                    day_change=Decimal("0"),
                    day_change_percent=Decimal("0"),
                    invested_value=avg_price * quantity,
                    current_value=last_price * quantity,
                )
                holdings.append(holding)

            except (ValueError, KeyError) as e:
                self.logger.warning("csv_row_parse_error", error=str(e), row=row)
                continue

        self._holdings = holdings
        self.logger.info("holdings_imported", count=len(holdings))
        return holdings

    def import_holdings_from_file(self, file_path: str) -> list[Holding]:
        """
        Import holdings from CSV file.

        Args:
            file_path: Path to CSV file

        Returns:
            List of imported holdings
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {file_path}")

        csv_content = path.read_text()
        return self.import_holdings_from_csv(csv_content)

    async def get_holdings(self) -> list[Holding]:
        """Get holdings (from imported CSV or paper trading)."""
        return self._holdings

    async def get_positions(self) -> list[Position]:
        """Get positions (paper trading only)."""
        return self._positions

    async def get_quote(self, symbol: str, exchange: Exchange) -> MarketQuote:
        """
        Get quote from Groww's public endpoint.

        Note: This uses unofficial endpoints and may break.
        """
        exchange_str = "NSE" if exchange == Exchange.NSE else "BSE"

        try:
            url = self.QUOTE_URL.format(exchange=exchange_str, symbol=symbol)
            response = await self.client.get(url)
            response.raise_for_status()
            data = response.json()

            return MarketQuote(
                symbol=symbol,
                exchange=exchange,
                last_price=Decimal(str(data.get("ltp", 0))),
                open_price=Decimal(str(data.get("open", 0))),
                high_price=Decimal(str(data.get("high", 0))),
                low_price=Decimal(str(data.get("low", 0))),
                close_price=Decimal(str(data.get("close", 0))),
                volume=data.get("volume", 0),
                bid_price=Decimal("0"),
                bid_quantity=0,
                ask_price=Decimal("0"),
                ask_quantity=0,
                timestamp=datetime.now(),
                change=Decimal(str(data.get("dayChange", 0))),
                change_percent=Decimal(str(data.get("dayChangePerc", 0))),
            )
        except Exception as e:
            self.logger.warning("quote_fetch_failed", symbol=symbol, error=str(e))
            # Return empty quote
            return MarketQuote(
                symbol=symbol,
                exchange=exchange,
                last_price=Decimal("0"),
                open_price=Decimal("0"),
                high_price=Decimal("0"),
                low_price=Decimal("0"),
                close_price=Decimal("0"),
                volume=0,
                bid_price=Decimal("0"),
                bid_quantity=0,
                ask_price=Decimal("0"),
                ask_quantity=0,
                timestamp=datetime.now(),
                change=Decimal("0"),
                change_percent=Decimal("0"),
            )

    async def get_quotes(self, symbols: list[tuple[str, Exchange]]) -> list[MarketQuote]:
        """Get quotes for multiple symbols."""
        quotes = []
        for symbol, exchange in symbols:
            quote = await self.get_quote(symbol, exchange)
            quotes.append(quote)
        return quotes

    async def place_order(self, order: Order) -> OrderResponse:
        """
        Place order (paper trading only).

        Real orders must be placed through Groww app/web.
        """
        if not self.paper_trading:
            raise NotImplementedError(
                "Groww does not support API order placement. "
                "Please use Groww app or web interface, or enable paper_trading mode."
            )

        # Validate order
        errors = self.validate_order(order)
        if errors:
            raise ValueError(f"Invalid order: {', '.join(errors)}")

        # Get quote for price
        quote = await self.get_quote(order.symbol, order.exchange)
        execution_price = order.price if order.price else quote.last_price

        if execution_price <= 0:
            raise ValueError("Cannot determine execution price")

        # Check funds for buy orders
        order_value = execution_price * order.quantity
        if order.side == OrderSide.BUY:
            if order_value > self._cash_balance:
                raise ValueError(f"Insufficient funds. Need {order_value}, have {self._cash_balance}")

        # Generate order ID
        self._order_counter += 1
        order_id = f"PAPER_{self._order_counter:06d}"

        # Create order response (immediate fill for paper trading)
        response = OrderResponse(
            order_id=order_id,
            status=OrderStatus.COMPLETE,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            quantity=order.quantity,
            filled_quantity=order.quantity,
            pending_quantity=0,
            average_price=execution_price,
            placed_at=datetime.now(),
            updated_at=datetime.now(),
            tag=order.tag,
        )

        self._orders[order_id] = response

        # Update holdings and cash
        if order.side == OrderSide.BUY:
            self._cash_balance -= order_value
            self._update_holding_buy(order.symbol, order.exchange, order.quantity, execution_price)
        else:
            self._cash_balance += order_value
            self._update_holding_sell(order.symbol, order.quantity)

        self.logger.info(
            "paper_order_executed",
            order_id=order_id,
            symbol=order.symbol,
            side=order.side.value,
            quantity=order.quantity,
            price=str(execution_price),
        )

        return response

    def _update_holding_buy(
        self,
        symbol: str,
        exchange: Exchange,
        quantity: int,
        price: Decimal,
    ) -> None:
        """Update holdings after buy."""
        for holding in self._holdings:
            if holding.symbol == symbol:
                # Update existing holding
                total_qty = holding.quantity + quantity
                total_cost = (holding.average_price * holding.quantity) + (price * quantity)
                holding.quantity = total_qty
                holding.average_price = total_cost / total_qty
                holding.invested_value = holding.average_price * holding.quantity
                return

        # New holding
        self._holdings.append(Holding(
            symbol=symbol,
            isin="",
            exchange=exchange,
            quantity=quantity,
            average_price=price,
            last_price=price,
            pnl=Decimal("0"),
            pnl_percent=Decimal("0"),
            day_change=Decimal("0"),
            day_change_percent=Decimal("0"),
            invested_value=price * quantity,
            current_value=price * quantity,
        ))

    def _update_holding_sell(self, symbol: str, quantity: int) -> None:
        """Update holdings after sell."""
        for holding in self._holdings:
            if holding.symbol == symbol:
                holding.quantity -= quantity
                if holding.quantity <= 0:
                    self._holdings.remove(holding)
                else:
                    holding.invested_value = holding.average_price * holding.quantity
                return

    async def modify_order(
        self,
        order_id: str,
        quantity: Optional[int] = None,
        price: Optional[Decimal] = None,
        trigger_price: Optional[Decimal] = None,
        order_type: Optional[OrderType] = None,
    ) -> OrderResponse:
        """Modify order (paper trading - orders are filled immediately)."""
        if not self.paper_trading:
            raise NotImplementedError("Groww does not support API order modification")

        if order_id not in self._orders:
            raise ValueError(f"Order not found: {order_id}")

        # Paper orders are filled immediately, cannot be modified
        return self._orders[order_id]

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel order (paper trading - orders are filled immediately)."""
        if not self.paper_trading:
            raise NotImplementedError("Groww does not support API order cancellation")

        # Paper orders are filled immediately, cannot be cancelled
        return False

    async def get_order_status(self, order_id: str) -> OrderResponse:
        """Get order status."""
        if order_id not in self._orders:
            raise ValueError(f"Order not found: {order_id}")
        return self._orders[order_id]

    async def get_order_history(self, order_id: str) -> list[dict]:
        """Get order history."""
        if order_id not in self._orders:
            return []
        order = self._orders[order_id]
        return [order.to_dict()]

    async def get_trades(self, order_id: Optional[str] = None) -> list[dict]:
        """Get executed trades."""
        trades = []
        for oid, order in self._orders.items():
            if order_id and oid != order_id:
                continue
            if order.status == OrderStatus.COMPLETE:
                trades.append({
                    "order_id": oid,
                    "symbol": order.symbol,
                    "side": order.side.value,
                    "quantity": order.quantity,
                    "price": str(order.average_price),
                    "timestamp": order.placed_at.isoformat(),
                })
        return trades

    async def get_margins(self) -> dict:
        """Get margins (paper trading)."""
        return {
            "available": float(self._cash_balance),
            "used": 0,
            "total": float(self._cash_balance),
        }

    async def get_funds(self) -> dict:
        """Get fund details (paper trading)."""
        return {
            "available_cash": float(self._cash_balance),
            "available_margin": float(self._cash_balance),
            "used_margin": 0,
            "holdings_value": float(sum(h.current_value for h in self._holdings)),
            "total_value": float(self._cash_balance + sum(h.current_value for h in self._holdings)),
        }

    def reset_paper_trading(self, initial_cash: Decimal = Decimal("1000000")) -> None:
        """
        Reset paper trading state.

        Args:
            initial_cash: Initial cash balance (default 10 lakh)
        """
        self._holdings = []
        self._positions = []
        self._orders = {}
        self._order_counter = 0
        self._cash_balance = initial_cash
        self.logger.info("paper_trading_reset", cash=str(initial_cash))

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
