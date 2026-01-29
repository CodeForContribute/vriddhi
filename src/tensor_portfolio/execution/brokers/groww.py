"""
Groww Broker Adapter.

Groww API integration for fetching portfolio/holdings data.
This adapter provides:
- API-based authentication using API key and JWT token
- Holdings retrieval from Groww API
- Paper trading mode for testing
- Quote fetching via public endpoints

For actual trading, users should use Groww's mobile app or web interface
as live trading API is not publicly available.
"""

import csv
from datetime import datetime, timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path

import httpx
import structlog

from tensor_portfolio.config import settings
from tensor_portfolio.execution.brokers.base import (
    AuthToken,
    BrokerAdapter,
    BrokerType,
    Exchange,
    Holding,
    MarketQuote,
    Order,
    OrderResponse,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    ProductType,
)

logger = structlog.get_logger(__name__)


class GrowwAPIError(Exception):
    """Custom exception for Groww API errors."""

    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(self.message)


class GrowwAdapter(BrokerAdapter):
    """
    Groww adapter with API integration for portfolio data.

    Supports:
    - API-based holdings retrieval using JWT token
    - Holdings import from CSV export (fallback)
    - Paper trading mode
    - Basic quote fetching

    Does NOT support:
    - Live order placement (no official trading API)
    - Real-time streaming
    - OAuth authentication (uses direct API key/token)

    Authentication:
    - Uses API Key in X-Api-Key header
    - Uses JWT Token in Authorization header (Bearer token)
    """

    # Groww API endpoints
    BASE_URL = "https://api.groww.in"

    # Alternative base URLs to try if primary fails
    ALTERNATE_BASE_URLS = [
        "https://groww.in/v1/api",
        "https://api.groww.in/v1",
    ]

    # API endpoints
    HOLDINGS_ENDPOINT = "/v1/user/holdings/stocks"
    POSITIONS_ENDPOINT = "/v1/user/positions"
    PROFILE_ENDPOINT = "/v1/user/profile"
    FUNDS_ENDPOINT = "/v1/user/funds"

    # Groww's public quote endpoint (unofficial)
    QUOTE_URL = "https://groww.in/v1/api/stocks_data/v1/accord_points/exchange/{exchange}/segment/CASH/{symbol}/latest"

    def __init__(
        self,
        api_key: str = None,
        api_secret: str = None,
        paper_trading: bool = False,
    ):
        """
        Initialize Groww adapter.

        Args:
            api_key: Groww API key (optional, uses config if not provided)
            api_secret: Groww API secret/JWT token (optional, uses config if not provided)
            paper_trading: Enable paper trading mode (default False)
        """
        super().__init__(BrokerType.GROWW)

        # Load credentials from config if not provided
        self.api_key = api_key or settings.brokers.groww_api_key
        self.api_secret = api_secret or settings.brokers.groww_api_secret

        self.paper_trading = paper_trading
        self.base_url = self.BASE_URL

        # HTTP client with appropriate headers
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers=self._get_default_headers(),
        )

        # Paper trading state
        self._holdings: list[Holding] = []
        self._positions: list[Position] = []
        self._orders: dict[str, OrderResponse] = {}
        self._order_counter = 0
        self._cash_balance = Decimal("1000000")  # 10 lakh paper money

        # Create auth token if credentials are available
        if self.api_key and self.api_secret:
            self.auth_token = AuthToken(
                access_token=self.api_secret,
                refresh_token=None,
                broker=BrokerType.GROWW,
                user_id="groww_user",
                user_name="Groww User",
                email=None,
                expires_at=datetime.now() + timedelta(days=365),  # Token expiry from JWT
                scopes=["holdings", "positions", "funds"],
            )
            self.logger.info("groww_api_configured", has_api_key=bool(self.api_key))
        elif paper_trading:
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
            self.logger.info("paper_trading_enabled")
        else:
            self.auth_token = None
            self.logger.warning("groww_no_credentials", message="No API credentials configured")

    def _get_default_headers(self) -> dict:
        """Get default headers for API requests."""
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "TensorPortfolio/1.0",
        }

        if self.api_key:
            headers["X-Api-Key"] = self.api_key

        if self.api_secret:
            headers["Authorization"] = f"Bearer {self.api_secret}"

        return headers

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        data: dict | None = None,
        use_alternate_urls: bool = True,
    ) -> dict:
        """
        Make authenticated API request to Groww.

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            params: Query parameters
            data: Request body data
            use_alternate_urls: Try alternate base URLs if primary fails

        Returns:
            Parsed JSON response

        Raises:
            GrowwAPIError: If API request fails
        """
        urls_to_try = [self.base_url]
        if use_alternate_urls:
            urls_to_try.extend(self.ALTERNATE_BASE_URLS)

        last_error = None

        for base_url in urls_to_try:
            url = f"{base_url}{endpoint}"

            try:
                self.logger.debug("api_request", method=method, url=url)

                if method.upper() == "GET":
                    response = await self.client.get(url, params=params)
                elif method.upper() == "POST":
                    response = await self.client.post(url, json=data)
                elif method.upper() == "PUT":
                    response = await self.client.put(url, json=data)
                elif method.upper() == "DELETE":
                    response = await self.client.delete(url, params=params)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")

                # Log response status
                self.logger.debug(
                    "api_response",
                    status_code=response.status_code,
                    url=url,
                )

                # Handle various response codes
                if response.status_code == 200:
                    result = response.json()
                    return result
                elif response.status_code == 401:
                    raise GrowwAPIError(
                        "Authentication failed. Check API key and token.",
                        status_code=401,
                        response_data=response.json() if response.content else None,
                    )
                elif response.status_code == 403:
                    raise GrowwAPIError(
                        "Access forbidden. Token may have insufficient permissions.",
                        status_code=403,
                        response_data=response.json() if response.content else None,
                    )
                elif response.status_code == 404:
                    # Try next URL
                    last_error = GrowwAPIError(
                        f"Endpoint not found: {endpoint}",
                        status_code=404,
                    )
                    continue
                else:
                    response.raise_for_status()

            except httpx.HTTPStatusError as e:
                last_error = GrowwAPIError(
                    f"HTTP error: {e.response.status_code}",
                    status_code=e.response.status_code,
                )
                self.logger.warning(
                    "api_http_error",
                    url=url,
                    status_code=e.response.status_code,
                )
                continue

            except httpx.RequestError as e:
                last_error = GrowwAPIError(f"Request failed: {str(e)}")
                self.logger.warning("api_request_error", url=url, error=str(e))
                continue

            except Exception as e:
                last_error = GrowwAPIError(f"Unexpected error: {str(e)}")
                self.logger.error("api_unexpected_error", url=url, error=str(e))
                continue

        # All URLs failed
        if last_error:
            raise last_error
        raise GrowwAPIError("All API endpoints failed")

    async def get_login_url(self, redirect_uri: str) -> str:
        """
        Groww uses API key/token authentication, not OAuth.

        Returns information URL instead.
        """
        return "https://groww.in/stocks"

    async def authenticate(self, auth_code: str, redirect_uri: str) -> AuthToken:
        """
        Authenticate with Groww API.

        Groww uses direct API key/token authentication rather than OAuth.
        The auth_code parameter is not used; credentials should be set via
        environment variables or constructor.

        For paper trading, returns a mock token.
        """
        if self.api_key and self.api_secret:
            # Validate credentials by making a test API call
            try:
                await self._request("GET", self.PROFILE_ENDPOINT)
                self.logger.info("groww_authenticated")
                return self.auth_token
            except GrowwAPIError as e:
                self.logger.error("groww_auth_failed", error=str(e))
                # Fall back to paper trading if auth fails
                if self.paper_trading:
                    return self.auth_token
                raise

        if self.paper_trading:
            self.logger.info("paper_trading_enabled")
            return self.auth_token

        raise NotImplementedError(
            "Groww requires API key and secret for authentication. "
            "Set BROKER_GROWW_API_KEY and BROKER_GROWW_API_SECRET environment variables, "
            "or enable paper_trading mode for testing."
        )

    async def refresh_token(self) -> AuthToken:
        """Token refresh not applicable for Groww API tokens."""
        if self.auth_token:
            return self.auth_token
        raise NotImplementedError("Groww does not support token refresh")

    async def get_holdings(self) -> list[Holding]:
        """
        Get holdings from Groww API.

        Attempts to fetch real holdings from API if credentials are configured.
        Falls back to cached holdings (from CSV import) if API fails.

        Returns:
            List of holdings
        """
        # If using paper trading or no credentials, return cached holdings
        if self.paper_trading or not (self.api_key and self.api_secret):
            self.logger.info("using_cached_holdings", count=len(self._holdings))
            return self._holdings

        try:
            # Fetch holdings from API
            data = await self._request("GET", self.HOLDINGS_ENDPOINT)

            holdings = []
            holdings_data = data.get("holdings", data.get("data", data))

            if isinstance(holdings_data, list):
                for item in holdings_data:
                    try:
                        holding = self._parse_holding(item)
                        if holding:
                            holdings.append(holding)
                    except Exception as e:
                        self.logger.warning(
                            "holding_parse_error",
                            error=str(e),
                            item=item,
                        )
                        continue

            self._holdings = holdings
            self.logger.info("holdings_fetched", count=len(holdings))
            return holdings

        except GrowwAPIError as e:
            self.logger.warning(
                "api_holdings_failed",
                error=str(e),
                fallback="cached_holdings",
            )
            return self._holdings

        except Exception as e:
            self.logger.error("holdings_error", error=str(e))
            return self._holdings

    def _parse_holding(self, data: dict) -> Holding | None:
        """
        Parse holding data from API response.

        Args:
            data: Raw holding data from API

        Returns:
            Parsed Holding object or None
        """
        # Try different field names that Groww API might use
        symbol = (
            data.get("symbol")
            or data.get("tradingsymbol")
            or data.get("stockSymbol")
            or data.get("nseSymbol")
            or data.get("bseSymbol")
            or ""
        )

        if not symbol:
            return None

        isin = data.get("isin", "")

        quantity = int(data.get("quantity") or data.get("qty") or data.get("holdingQuantity") or 0)

        if quantity <= 0:
            return None

        avg_price = Decimal(
            str(
                data.get("averagePrice")
                or data.get("avgPrice")
                or data.get("buyAvgPrice")
                or data.get("average_price")
                or 0
            )
        )

        last_price = Decimal(
            str(
                data.get("lastPrice")
                or data.get("ltp")
                or data.get("currentPrice")
                or data.get("last_price")
                or 0
            )
        )

        # Calculate P&L
        invested_value = avg_price * quantity
        current_value = last_price * quantity
        pnl = current_value - invested_value
        pnl_pct = ((last_price / avg_price - 1) * 100) if avg_price > 0 else Decimal("0")

        # Day change
        day_change = Decimal(str(data.get("dayChange", 0)))
        day_change_pct = Decimal(
            str(data.get("dayChangePercentage", data.get("dayChangePercent", 0)))
        )

        # Determine exchange
        exchange_str = data.get("exchange", "NSE").upper()
        exchange = Exchange.NSE if exchange_str == "NSE" else Exchange.BSE

        return Holding(
            symbol=symbol.upper().replace(" ", ""),
            isin=isin,
            exchange=exchange,
            quantity=quantity,
            average_price=avg_price,
            last_price=last_price,
            pnl=pnl,
            pnl_percent=pnl_pct,
            day_change=day_change,
            day_change_percent=day_change_pct,
            invested_value=invested_value,
            current_value=current_value,
            collateral_quantity=int(data.get("collateralQuantity", 0)),
            t1_quantity=int(data.get("t1Quantity", data.get("t1_quantity", 0))),
        )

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
                avg_price = Decimal(
                    str(
                        row.get("Avg Cost") or row.get("Average Price") or row.get("avg_cost", 0)
                    ).replace(",", "")
                )
                last_price = Decimal(
                    str(row.get("LTP") or row.get("Current Price") or row.get("ltp", 0)).replace(
                        ",", ""
                    )
                )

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

    async def get_positions(self) -> list[Position]:
        """Get positions from Groww API."""
        # If using paper trading or no credentials, return cached positions
        if self.paper_trading or not (self.api_key and self.api_secret):
            return self._positions

        try:
            data = await self._request("GET", self.POSITIONS_ENDPOINT)
            positions = []

            positions_data = data.get("positions", data.get("data", data))
            if isinstance(positions_data, list):
                for item in positions_data:
                    try:
                        position = self._parse_position(item)
                        if position:
                            positions.append(position)
                    except Exception as e:
                        self.logger.warning("position_parse_error", error=str(e))
                        continue

            self._positions = positions
            return positions

        except GrowwAPIError as e:
            self.logger.warning("api_positions_failed", error=str(e))
            return self._positions

    def _parse_position(self, data: dict) -> Position | None:
        """Parse position data from API response."""
        symbol = data.get("symbol") or data.get("tradingsymbol", "")
        if not symbol:
            return None

        quantity = int(data.get("quantity", 0))
        if quantity == 0:
            return None

        return Position(
            symbol=symbol,
            exchange=Exchange[data.get("exchange", "NSE")],
            product=ProductType[data.get("product", "CNC")],
            quantity=quantity,
            average_price=Decimal(str(data.get("averagePrice", 0))),
            last_price=Decimal(str(data.get("lastPrice", 0))),
            pnl=Decimal(str(data.get("pnl", 0))),
            buy_quantity=int(data.get("buyQuantity", 0)),
            sell_quantity=int(data.get("sellQuantity", 0)),
            buy_value=Decimal(str(data.get("buyValue", 0))),
            sell_value=Decimal(str(data.get("sellValue", 0))),
        )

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

    async def get_funds(self) -> dict:
        """Get fund details from Groww API."""
        if self.paper_trading or not (self.api_key and self.api_secret):
            return {
                "available_cash": float(self._cash_balance),
                "available_margin": float(self._cash_balance),
                "used_margin": 0,
                "holdings_value": float(sum(h.current_value for h in self._holdings)),
                "total_value": float(
                    self._cash_balance + sum(h.current_value for h in self._holdings)
                ),
            }

        try:
            data = await self._request("GET", self.FUNDS_ENDPOINT)
            return {
                "available_cash": float(data.get("availableCash", data.get("available_cash", 0))),
                "available_margin": float(
                    data.get("availableMargin", data.get("available_margin", 0))
                ),
                "used_margin": float(data.get("usedMargin", data.get("used_margin", 0))),
                "holdings_value": float(data.get("holdingsValue", 0)),
                "total_value": float(data.get("totalValue", 0)),
            }
        except GrowwAPIError as e:
            self.logger.warning("api_funds_failed", error=str(e))
            return {
                "available_cash": float(self._cash_balance),
                "available_margin": float(self._cash_balance),
                "used_margin": 0,
                "holdings_value": float(sum(h.current_value for h in self._holdings)),
                "total_value": float(
                    self._cash_balance + sum(h.current_value for h in self._holdings)
                ),
            }

    async def get_margins(self) -> dict:
        """Get margins (delegates to get_funds)."""
        funds = await self.get_funds()
        return {
            "available": funds.get("available_margin", 0),
            "used": funds.get("used_margin", 0),
            "total": funds.get("total_value", 0),
        }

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
        if order.side == OrderSide.BUY and order_value > self._cash_balance:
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
        self._holdings.append(
            Holding(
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
            )
        )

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
        quantity: int | None = None,
        price: Decimal | None = None,
        trigger_price: Decimal | None = None,
        order_type: OrderType | None = None,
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

    async def get_trades(self, order_id: str | None = None) -> list[dict]:
        """Get executed trades."""
        trades = []
        for oid, order in self._orders.items():
            if order_id and oid != order_id:
                continue
            if order.status == OrderStatus.COMPLETE:
                trades.append(
                    {
                        "order_id": oid,
                        "symbol": order.symbol,
                        "side": order.side.value,
                        "quantity": order.quantity,
                        "price": str(order.average_price),
                        "timestamp": order.placed_at.isoformat(),
                    }
                )
        return trades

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


# Convenience function to create configured adapter
def create_groww_adapter(paper_trading: bool = False) -> GrowwAdapter:
    """
    Create a Groww adapter with configuration from environment.

    Args:
        paper_trading: Enable paper trading mode

    Returns:
        Configured GrowwAdapter instance
    """
    return GrowwAdapter(
        api_key=settings.brokers.groww_api_key,
        api_secret=settings.brokers.groww_api_secret,
        paper_trading=paper_trading,
    )
