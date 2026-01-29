"""
Upstox API v2 Adapter.

Implements the BrokerAdapter interface for Upstox using their v2 API.

Requirements:
- Upstox Developer account
- API key and secret from developer console

API Documentation: https://upstox.com/developer/api-documentation/
"""

from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import urlencode

import httpx
import structlog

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


class UpstoxAdapter(BrokerAdapter):
    """
    Upstox API v2 adapter.

    Provides access to:
    - Holdings and positions
    - Order placement and management
    - Real-time quotes
    - Margins and funds
    """

    BASE_URL = "https://api.upstox.com/v2"
    AUTH_URL = "https://api.upstox.com/v2/login/authorization/dialog"
    TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"

    # Exchange mapping
    EXCHANGE_MAP = {
        Exchange.NSE: "NSE_EQ",
        Exchange.BSE: "BSE_EQ",
        Exchange.NFO: "NSE_FO",
        Exchange.BFO: "BSE_FO",
        Exchange.MCX: "MCX_FO",
        Exchange.CDS: "CDS_FO",
    }

    EXCHANGE_REVERSE_MAP = {v: k for k, v in EXCHANGE_MAP.items()}

    # Order type mapping
    ORDER_TYPE_MAP = {
        OrderType.MARKET: "MARKET",
        OrderType.LIMIT: "LIMIT",
        OrderType.SL: "SL",
        OrderType.SL_M: "SL-M",
    }

    # Product mapping
    PRODUCT_MAP = {
        ProductType.CNC: "D",  # Delivery
        ProductType.MIS: "I",  # Intraday
        ProductType.NRML: "M",  # Margin
    }

    def __init__(
        self,
        api_key: str,
        api_secret: str,
    ):
        """
        Initialize Upstox adapter.

        Args:
            api_key: Upstox API key
            api_secret: Upstox API secret
        """
        super().__init__(BrokerType.UPSTOX)
        self.api_key = api_key
        self.api_secret = api_secret
        self.client = httpx.AsyncClient(timeout=30.0)

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        json_data: dict | None = None,
    ) -> dict:
        """Make authenticated API request."""
        if not self.is_authenticated:
            raise ValueError("Not authenticated. Call authenticate() first.")

        url = f"{self.BASE_URL}{endpoint}"
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.auth_token.access_token}",
        }

        try:
            if method == "GET":
                response = await self.client.get(url, headers=headers, params=params)
            elif method == "POST":
                response = await self.client.post(url, headers=headers, json=json_data)
            elif method == "PUT":
                response = await self.client.put(url, headers=headers, json=json_data)
            elif method == "DELETE":
                response = await self.client.delete(url, headers=headers, params=params)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            result = response.json()

            if result.get("status") == "error":
                raise ValueError(
                    result.get("errors", [{"message": "Unknown error"}])[0].get("message")
                )

            return result.get("data", result)

        except httpx.HTTPStatusError as e:
            self.logger.error("api_error", endpoint=endpoint, status=e.response.status_code)
            raise
        except Exception as e:
            self.logger.error("request_failed", endpoint=endpoint, error=str(e))
            raise

    async def get_login_url(self, redirect_uri: str) -> str:
        """Get Upstox OAuth login URL."""
        params = {
            "client_id": self.api_key,
            "redirect_uri": redirect_uri,
            "response_type": "code",
        }
        return f"{self.AUTH_URL}?{urlencode(params)}"

    async def authenticate(self, auth_code: str, redirect_uri: str) -> AuthToken:
        """
        Complete OAuth authentication.

        Args:
            auth_code: Authorization code from callback
            redirect_uri: Redirect URI used in login

        Returns:
            AuthToken with access token
        """
        data = {
            "code": auth_code,
            "client_id": self.api_key,
            "client_secret": self.api_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }

        try:
            response = await self.client.post(
                self.TOKEN_URL,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            result = response.json()

            if "access_token" not in result:
                raise ValueError("Authentication failed: No access token received")

            self.auth_token = AuthToken(
                access_token=result["access_token"],
                refresh_token=result.get("refresh_token"),
                broker=BrokerType.UPSTOX,
                user_id=result.get("user_id", ""),
                user_name=result.get("user_name"),
                email=result.get("email"),
                expires_at=datetime.now() + timedelta(seconds=result.get("expires_in", 86400)),
                scopes=[],
            )

            self.logger.info("authenticated", user_id=self.auth_token.user_id)
            return self.auth_token

        except Exception as e:
            self.logger.error("authentication_failed", error=str(e))
            raise

    async def refresh_token(self) -> AuthToken:
        """Refresh access token."""
        if not self.auth_token or not self.auth_token.refresh_token:
            raise ValueError("No refresh token available")

        data = {
            "refresh_token": self.auth_token.refresh_token,
            "client_id": self.api_key,
            "client_secret": self.api_secret,
            "grant_type": "refresh_token",
        }

        response = await self.client.post(
            self.TOKEN_URL,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response.raise_for_status()
        result = response.json()

        self.auth_token = AuthToken(
            access_token=result["access_token"],
            refresh_token=result.get("refresh_token", self.auth_token.refresh_token),
            broker=BrokerType.UPSTOX,
            user_id=self.auth_token.user_id,
            user_name=self.auth_token.user_name,
            email=self.auth_token.email,
            expires_at=datetime.now() + timedelta(seconds=result.get("expires_in", 86400)),
            scopes=[],
        )

        return self.auth_token

    async def get_holdings(self) -> list[Holding]:
        """Get demat holdings."""
        data = await self._request("GET", "/portfolio/long-term-holdings")

        holdings = []
        for item in data:
            exchange = self.EXCHANGE_REVERSE_MAP.get(item.get("exchange", "NSE_EQ"), Exchange.NSE)
            avg_price = Decimal(str(item.get("average_price", 0)))
            last_price = Decimal(str(item.get("last_price", 0)))
            quantity = item.get("quantity", 0)

            pnl = (last_price - avg_price) * quantity
            pnl_pct = ((last_price / avg_price - 1) * 100) if avg_price > 0 else Decimal("0")

            holdings.append(
                Holding(
                    symbol=item.get("tradingsymbol", ""),
                    isin=item.get("isin", ""),
                    exchange=exchange,
                    quantity=quantity,
                    average_price=avg_price,
                    last_price=last_price,
                    pnl=pnl,
                    pnl_percent=pnl_pct,
                    day_change=Decimal(str(item.get("day_change", 0))),
                    day_change_percent=Decimal(str(item.get("day_change_percentage", 0))),
                    invested_value=avg_price * quantity,
                    current_value=last_price * quantity,
                    collateral_quantity=0,
                    t1_quantity=item.get("t1_quantity", 0),
                )
            )

        return holdings

    async def get_positions(self) -> list[Position]:
        """Get open positions."""
        data = await self._request("GET", "/portfolio/short-term-positions")

        positions = []
        for item in data:
            if item.get("quantity", 0) == 0:
                continue

            exchange = self.EXCHANGE_REVERSE_MAP.get(item.get("exchange", "NSE_EQ"), Exchange.NSE)

            # Map product type
            product_str = item.get("product", "D")
            product = ProductType.CNC
            if product_str == "I":
                product = ProductType.MIS
            elif product_str == "M":
                product = ProductType.NRML

            positions.append(
                Position(
                    symbol=item.get("tradingsymbol", ""),
                    exchange=exchange,
                    product=product,
                    quantity=item.get("quantity", 0),
                    average_price=Decimal(str(item.get("average_price", 0))),
                    last_price=Decimal(str(item.get("last_price", 0))),
                    pnl=Decimal(str(item.get("pnl", 0))),
                    buy_quantity=item.get("day_buy_quantity", 0),
                    sell_quantity=item.get("day_sell_quantity", 0),
                    buy_value=Decimal(str(item.get("day_buy_value", 0))),
                    sell_value=Decimal(str(item.get("day_sell_value", 0))),
                    multiplier=item.get("multiplier", 1),
                    overnight_quantity=item.get("overnight_quantity", 0),
                )
            )

        return positions

    async def get_quote(self, symbol: str, exchange: Exchange) -> MarketQuote:
        """Get real-time quote for a symbol."""
        exchange_str = self.EXCHANGE_MAP[exchange]
        instrument_key = f"{exchange_str}|{symbol}"

        data = await self._request(
            "GET", "/market-quote/quotes", params={"instrument_key": instrument_key}
        )

        quote_data = data.get(instrument_key, {})
        ohlc = quote_data.get("ohlc", {})
        depth = quote_data.get("depth", {})
        buy_depth = depth.get("buy", [{}])[0] if depth.get("buy") else {}
        sell_depth = depth.get("sell", [{}])[0] if depth.get("sell") else {}

        return MarketQuote(
            symbol=symbol,
            exchange=exchange,
            last_price=Decimal(str(quote_data.get("last_price", 0))),
            open_price=Decimal(str(ohlc.get("open", 0))),
            high_price=Decimal(str(ohlc.get("high", 0))),
            low_price=Decimal(str(ohlc.get("low", 0))),
            close_price=Decimal(str(ohlc.get("close", 0))),
            volume=quote_data.get("volume", 0),
            bid_price=Decimal(str(buy_depth.get("price", 0))),
            bid_quantity=buy_depth.get("quantity", 0),
            ask_price=Decimal(str(sell_depth.get("price", 0))),
            ask_quantity=sell_depth.get("quantity", 0),
            timestamp=datetime.now(),
            change=Decimal(str(quote_data.get("net_change", 0))),
            change_percent=Decimal(str(quote_data.get("percentage_change", 0))),
            upper_circuit=Decimal(str(quote_data.get("upper_circuit_limit", 0))) or None,
            lower_circuit=Decimal(str(quote_data.get("lower_circuit_limit", 0))) or None,
            oi=quote_data.get("oi"),
        )

    async def get_quotes(self, symbols: list[tuple[str, Exchange]]) -> list[MarketQuote]:
        """Get quotes for multiple symbols."""
        instrument_keys = [
            f"{self.EXCHANGE_MAP[exchange]}|{symbol}" for symbol, exchange in symbols
        ]

        data = await self._request(
            "GET",
            "/market-quote/quotes",
            params={"instrument_key": ",".join(instrument_keys)},
        )

        quotes = []
        for symbol, exchange in symbols:
            instrument_key = f"{self.EXCHANGE_MAP[exchange]}|{symbol}"
            quote_data = data.get(instrument_key, {})

            if quote_data:
                ohlc = quote_data.get("ohlc", {})
                quotes.append(
                    MarketQuote(
                        symbol=symbol,
                        exchange=exchange,
                        last_price=Decimal(str(quote_data.get("last_price", 0))),
                        open_price=Decimal(str(ohlc.get("open", 0))),
                        high_price=Decimal(str(ohlc.get("high", 0))),
                        low_price=Decimal(str(ohlc.get("low", 0))),
                        close_price=Decimal(str(ohlc.get("close", 0))),
                        volume=quote_data.get("volume", 0),
                        bid_price=Decimal("0"),
                        bid_quantity=0,
                        ask_price=Decimal("0"),
                        ask_quantity=0,
                        timestamp=datetime.now(),
                        change=Decimal(str(quote_data.get("net_change", 0))),
                        change_percent=Decimal(str(quote_data.get("percentage_change", 0))),
                    )
                )

        return quotes

    async def place_order(self, order: Order) -> OrderResponse:
        """Place an order."""
        errors = self.validate_order(order)
        if errors:
            raise ValueError(f"Invalid order: {', '.join(errors)}")

        instrument_key = f"{self.EXCHANGE_MAP[order.exchange]}|{order.symbol}"

        data = {
            "instrument_token": instrument_key,
            "quantity": order.quantity,
            "order_type": self.ORDER_TYPE_MAP[order.order_type],
            "transaction_type": order.side.value,
            "product": self.PRODUCT_MAP[order.product],
            "validity": order.validity.value,
            "is_amo": False,
        }

        if order.price is not None:
            data["price"] = float(order.price)

        if order.trigger_price is not None:
            data["trigger_price"] = float(order.trigger_price)

        if order.disclosed_quantity > 0:
            data["disclosed_quantity"] = order.disclosed_quantity

        if order.tag:
            data["tag"] = order.tag

        result = await self._request("POST", "/order/place", json_data=data)

        return OrderResponse(
            order_id=result.get("order_id", ""),
            status=OrderStatus.PENDING,
            symbol=order.symbol,
            exchange=order.exchange,
            side=order.side,
            quantity=order.quantity,
            filled_quantity=0,
            pending_quantity=order.quantity,
            average_price=None,
            placed_at=datetime.now(),
            updated_at=datetime.now(),
            tag=order.tag,
        )

    async def modify_order(
        self,
        order_id: str,
        quantity: int | None = None,
        price: Decimal | None = None,
        trigger_price: Decimal | None = None,
        order_type: OrderType | None = None,
    ) -> OrderResponse:
        """Modify an open order."""
        data = {"order_id": order_id}

        if quantity is not None:
            data["quantity"] = quantity
        if price is not None:
            data["price"] = float(price)
        if trigger_price is not None:
            data["trigger_price"] = float(trigger_price)
        if order_type is not None:
            data["order_type"] = self.ORDER_TYPE_MAP[order_type]

        await self._request("PUT", "/order/modify", json_data=data)
        return await self.get_order_status(order_id)

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an open order."""
        try:
            await self._request("DELETE", "/order/cancel", params={"order_id": order_id})
            return True
        except Exception as e:
            self.logger.error("cancel_failed", order_id=order_id, error=str(e))
            return False

    async def get_order_status(self, order_id: str) -> OrderResponse:
        """Get order status."""
        data = await self._request("GET", "/order/history", params={"order_id": order_id})

        if not data:
            raise ValueError(f"Order not found: {order_id}")

        # Get latest order state
        order_data = data[-1] if isinstance(data, list) else data
        return self._parse_order(order_data)

    def _parse_order(self, data: dict) -> OrderResponse:
        """Parse order data from API response."""
        status_map = {
            "complete": OrderStatus.COMPLETE,
            "rejected": OrderStatus.REJECTED,
            "cancelled": OrderStatus.CANCELLED,
            "open": OrderStatus.OPEN,
            "pending": OrderStatus.PENDING,
            "trigger pending": OrderStatus.TRIGGER_PENDING,
        }

        exchange = self.EXCHANGE_REVERSE_MAP.get(data.get("exchange", "NSE_EQ"), Exchange.NSE)

        return OrderResponse(
            order_id=data.get("order_id", ""),
            status=status_map.get(data.get("status", "").lower(), OrderStatus.PENDING),
            symbol=data.get("tradingsymbol", ""),
            exchange=exchange,
            side=OrderSide[data.get("transaction_type", "BUY")],
            quantity=data.get("quantity", 0),
            filled_quantity=data.get("filled_quantity", 0),
            pending_quantity=data.get("pending_quantity", 0),
            average_price=(
                Decimal(str(data.get("average_price", 0))) if data.get("average_price") else None
            ),
            placed_at=(
                datetime.fromisoformat(data["order_timestamp"])
                if data.get("order_timestamp")
                else datetime.now()
            ),
            updated_at=datetime.now(),
            rejection_reason=data.get("status_message"),
            tag=data.get("tag"),
        )

    async def get_order_history(self, order_id: str) -> list[dict]:
        """Get order modification history."""
        data = await self._request("GET", "/order/history", params={"order_id": order_id})
        return data if isinstance(data, list) else [data]

    async def get_trades(self, order_id: str | None = None) -> list[dict]:
        """Get executed trades."""
        if order_id:
            data = await self._request("GET", "/order/trades", params={"order_id": order_id})
        else:
            data = await self._request("GET", "/order/trades")
        return data if isinstance(data, list) else [data]

    async def get_margins(self) -> dict:
        """Get available margins."""
        data = await self._request("GET", "/user/get-funds-and-margin")
        return data

    async def get_funds(self) -> dict:
        """Get fund details."""
        data = await self._request("GET", "/user/get-funds-and-margin")

        equity = data.get("equity", {})
        return {
            "available_cash": equity.get("available_margin", 0),
            "available_margin": equity.get("available_margin", 0),
            "used_margin": equity.get("used_margin", 0),
            "payin": equity.get("payin_amount", 0),
            "collateral": equity.get("collateral", 0),
        }

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
