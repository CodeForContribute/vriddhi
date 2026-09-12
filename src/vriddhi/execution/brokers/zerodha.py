"""
Zerodha Kite Connect API Adapter.

Implements the BrokerAdapter interface for Zerodha using Kite Connect API.

Requirements:
- Kite Connect API subscription (paid)
- API key and secret from developer console

API Documentation: https://kite.trade/docs/connect/v3/
"""

import hashlib
from datetime import datetime, timedelta
from decimal import Decimal

import httpx
import structlog

from vriddhi.execution.brokers.base import (
    AuthToken,
    BrokerAdapter,
    BrokerType,
    Exchange,
    Holding,
    MarketQuote,
    MutualFundHolding,
    Order,
    OrderResponse,
    OrderSide,
    OrderStatus,
    OrderType,
    OrderValidity,
    Position,
    ProductType,
)

logger = structlog.get_logger(__name__)


class ZerodhaAdapter(BrokerAdapter):
    """
    Zerodha Kite Connect API adapter.

    Provides access to:
    - Holdings and positions
    - Order placement and management
    - Real-time quotes
    - Margins and funds
    """

    BASE_URL = "https://api.kite.trade"
    LOGIN_URL = "https://kite.zerodha.com/connect/login"

    # Exchange mapping
    EXCHANGE_MAP = {
        Exchange.NSE: "NSE",
        Exchange.BSE: "BSE",
        Exchange.NFO: "NFO",
        Exchange.BFO: "BFO",
        Exchange.MCX: "MCX",
        Exchange.CDS: "CDS",
    }

    # Order type mapping
    ORDER_TYPE_MAP = {
        OrderType.MARKET: "MARKET",
        OrderType.LIMIT: "LIMIT",
        OrderType.SL: "SL",
        OrderType.SL_M: "SL-M",
    }

    # Product mapping
    PRODUCT_MAP = {
        ProductType.CNC: "CNC",
        ProductType.MIS: "MIS",
        ProductType.NRML: "NRML",
    }

    # Validity mapping
    VALIDITY_MAP = {
        OrderValidity.DAY: "DAY",
        OrderValidity.IOC: "IOC",
    }

    def __init__(
        self,
        api_key: str,
        api_secret: str,
    ):
        """
        Initialize Zerodha adapter.

        Args:
            api_key: Kite Connect API key
            api_secret: Kite Connect API secret
        """
        super().__init__(BrokerType.ZERODHA)
        self.api_key = api_key
        self.api_secret = api_secret
        self.client = httpx.AsyncClient(timeout=30.0)

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        data: dict | None = None,
    ) -> dict:
        """Make authenticated API request."""
        if not self.is_authenticated:
            raise ValueError("Not authenticated. Call authenticate() first.")

        url = f"{self.BASE_URL}{endpoint}"
        headers = {
            "X-Kite-Version": "3",
            "Authorization": f"token {self.api_key}:{self.auth_token.access_token}",
        }

        try:
            if method == "GET":
                response = await self.client.get(url, headers=headers, params=params)
            elif method == "POST":
                response = await self.client.post(url, headers=headers, data=data)
            elif method == "PUT":
                response = await self.client.put(url, headers=headers, data=data)
            elif method == "DELETE":
                response = await self.client.delete(url, headers=headers, params=params)
            else:
                raise ValueError(f"Unsupported method: {method}")

            response.raise_for_status()
            result = response.json()

            if result.get("status") == "error":
                raise ValueError(result.get("message", "Unknown error"))

            return result.get("data", result)

        except httpx.HTTPStatusError as e:
            self.logger.error("api_error", endpoint=endpoint, status=e.response.status_code)
            raise
        except Exception as e:
            self.logger.error("request_failed", endpoint=endpoint, error=str(e))
            raise

    async def get_login_url(self, redirect_uri: str) -> str:
        """Get Kite Connect login URL."""
        return f"{self.LOGIN_URL}?v=3&api_key={self.api_key}"

    async def authenticate(self, auth_code: str, redirect_uri: str) -> AuthToken:
        """
        Complete authentication with request token.

        Args:
            auth_code: Request token from callback
            redirect_uri: Not used for Zerodha

        Returns:
            AuthToken with access token
        """
        # Generate checksum
        checksum = hashlib.sha256(
            f"{self.api_key}{auth_code}{self.api_secret}".encode()
        ).hexdigest()

        url = f"{self.BASE_URL}/session/token"
        data = {
            "api_key": self.api_key,
            "request_token": auth_code,
            "checksum": checksum,
        }

        try:
            response = await self.client.post(url, data=data)
            response.raise_for_status()
            result = response.json()

            if result.get("status") == "error":
                raise ValueError(result.get("message", "Authentication failed"))

            data = result.get("data", {})

            self.auth_token = AuthToken(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token"),
                broker=BrokerType.ZERODHA,
                user_id=data["user_id"],
                user_name=data.get("user_name"),
                email=data.get("email"),
                expires_at=datetime.now() + timedelta(hours=8),  # Kite tokens valid for trading day
                scopes=data.get("scopes", []),
            )

            self.logger.info("authenticated", user_id=self.auth_token.user_id)
            return self.auth_token

        except Exception as e:
            self.logger.error("authentication_failed", error=str(e))
            raise

    async def refresh_token(self) -> AuthToken:
        """
        Refresh access token.

        Note: Kite Connect doesn't support token refresh.
        User must re-authenticate daily.
        """
        raise NotImplementedError(
            "Zerodha Kite Connect does not support token refresh. "
            "User must re-authenticate each trading day."
        )

    async def get_holdings(self) -> list[Holding]:
        """Get demat holdings."""
        data = await self._request("GET", "/portfolio/holdings")

        holdings = []
        for item in data:
            holdings.append(
                Holding(
                    symbol=item["tradingsymbol"],
                    isin=item["isin"],
                    exchange=Exchange[item["exchange"]],
                    quantity=item["quantity"],
                    average_price=Decimal(str(item["average_price"])),
                    last_price=Decimal(str(item["last_price"])),
                    pnl=Decimal(str(item["pnl"])),
                    pnl_percent=Decimal(
                        str(
                            item["pnl"] / (item["average_price"] * item["quantity"]) * 100
                            if item["average_price"] * item["quantity"] > 0
                            else 0
                        )
                    ),
                    day_change=Decimal(str(item.get("day_change", 0))),
                    day_change_percent=Decimal(str(item.get("day_change_percentage", 0))),
                    invested_value=Decimal(str(item["average_price"] * item["quantity"])),
                    current_value=Decimal(str(item["last_price"] * item["quantity"])),
                    collateral_quantity=item.get("collateral_quantity", 0),
                    t1_quantity=item.get("t1_quantity", 0),
                )
            )

        return holdings

    async def get_mutual_fund_holdings(self) -> list[MutualFundHolding]:
        """
        Get mutual fund units held through Coin.

        Kite returns the scheme ISIN in `tradingsymbol` for mutual funds, and
        quantities are fractional.
        """
        data = await self._request("GET", "/mf/holdings")

        holdings = []
        for item in data:
            quantity = Decimal(str(item.get("quantity", 0)))
            if quantity <= 0:
                continue  # fully redeemed folios stay in the response

            last_price_date = None
            if item.get("last_price_date"):
                try:
                    last_price_date = datetime.strptime(
                        item["last_price_date"], "%Y-%m-%d"
                    ).date()
                except ValueError:
                    last_price_date = None

            holdings.append(
                MutualFundHolding(
                    isin=item.get("tradingsymbol", ""),
                    scheme_name=item.get("fund", ""),
                    quantity=quantity,
                    average_price=Decimal(str(item.get("average_price", 0))),
                    last_price=Decimal(str(item.get("last_price", 0))),
                    pnl=Decimal(str(item.get("pnl", 0))),
                    folio=item.get("folio"),
                    last_price_date=last_price_date,
                )
            )

        return holdings

    async def get_positions(self) -> list[Position]:
        """Get open positions."""
        data = await self._request("GET", "/portfolio/positions")

        positions = []
        for item in data.get("net", []):
            if item["quantity"] == 0:
                continue

            positions.append(
                Position(
                    symbol=item["tradingsymbol"],
                    exchange=Exchange[item["exchange"]],
                    product=ProductType[item["product"]],
                    quantity=item["quantity"],
                    average_price=Decimal(str(item["average_price"])),
                    last_price=Decimal(str(item["last_price"])),
                    pnl=Decimal(str(item["pnl"])),
                    buy_quantity=item["buy_quantity"],
                    sell_quantity=item["sell_quantity"],
                    buy_value=Decimal(str(item["buy_value"])),
                    sell_value=Decimal(str(item["sell_value"])),
                    multiplier=item.get("multiplier", 1),
                    overnight_quantity=item.get("overnight_quantity", 0),
                )
            )

        return positions

    async def get_quote(self, symbol: str, exchange: Exchange) -> MarketQuote:
        """Get real-time quote for a symbol."""
        exchange_str = self.EXCHANGE_MAP[exchange]
        instrument = f"{exchange_str}:{symbol}"

        data = await self._request("GET", "/quote", params={"i": instrument})
        quote_data = data.get(instrument, {})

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
            timestamp=datetime.fromisoformat(
                quote_data.get("timestamp", datetime.now().isoformat())
            ),
            change=Decimal(str(quote_data.get("net_change", 0))),
            change_percent=Decimal(
                str(
                    (quote_data.get("net_change", 0) / ohlc.get("close", 1)) * 100
                    if ohlc.get("close", 0) > 0
                    else 0
                )
            ),
            upper_circuit=Decimal(str(quote_data.get("upper_circuit_limit", 0))) or None,
            lower_circuit=Decimal(str(quote_data.get("lower_circuit_limit", 0))) or None,
            oi=quote_data.get("oi"),
        )

    async def get_quotes(self, symbols: list[tuple[str, Exchange]]) -> list[MarketQuote]:
        """Get quotes for multiple symbols."""
        instruments = [f"{self.EXCHANGE_MAP[exchange]}:{symbol}" for symbol, exchange in symbols]

        data = await self._request("GET", "/quote", params={"i": instruments})

        quotes = []
        for symbol, exchange in symbols:
            instrument = f"{self.EXCHANGE_MAP[exchange]}:{symbol}"
            quote_data = data.get(instrument, {})

            if quote_data:
                ohlc = quote_data.get("ohlc", {})
                depth = quote_data.get("depth", {})
                buy_depth = depth.get("buy", [{}])[0] if depth.get("buy") else {}
                sell_depth = depth.get("sell", [{}])[0] if depth.get("sell") else {}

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
                        bid_price=Decimal(str(buy_depth.get("price", 0))),
                        bid_quantity=buy_depth.get("quantity", 0),
                        ask_price=Decimal(str(sell_depth.get("price", 0))),
                        ask_quantity=sell_depth.get("quantity", 0),
                        timestamp=datetime.now(),
                        change=Decimal(str(quote_data.get("net_change", 0))),
                        change_percent=Decimal("0"),
                    )
                )

        return quotes

    async def place_order(self, order: Order) -> OrderResponse:
        """Place an order."""
        # Validate order
        errors = self.validate_order(order)
        if errors:
            raise ValueError(f"Invalid order: {', '.join(errors)}")

        data = {
            "tradingsymbol": order.symbol,
            "exchange": self.EXCHANGE_MAP[order.exchange],
            "transaction_type": order.side.value,
            "order_type": self.ORDER_TYPE_MAP[order.order_type],
            "quantity": order.quantity,
            "product": self.PRODUCT_MAP[order.product],
            "validity": self.VALIDITY_MAP.get(order.validity, "DAY"),
        }

        if order.price is not None:
            data["price"] = float(order.price)

        if order.trigger_price is not None:
            data["trigger_price"] = float(order.trigger_price)

        if order.disclosed_quantity > 0:
            data["disclosed_quantity"] = order.disclosed_quantity

        if order.tag:
            data["tag"] = order.tag

        result = await self._request("POST", "/orders/regular", data=data)

        return OrderResponse(
            order_id=result["order_id"],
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
        data = {}

        if quantity is not None:
            data["quantity"] = quantity
        if price is not None:
            data["price"] = float(price)
        if trigger_price is not None:
            data["trigger_price"] = float(trigger_price)
        if order_type is not None:
            data["order_type"] = self.ORDER_TYPE_MAP[order_type]

        await self._request("PUT", f"/orders/regular/{order_id}", data=data)

        return await self.get_order_status(order_id)

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an open order."""
        try:
            await self._request("DELETE", f"/orders/regular/{order_id}")
            return True
        except Exception as e:
            self.logger.error("cancel_failed", order_id=order_id, error=str(e))
            return False

    async def get_order_status(self, order_id: str) -> OrderResponse:
        """Get order status."""
        orders = await self._request("GET", "/orders")

        for order in orders:
            if order["order_id"] == order_id:
                return self._parse_order(order)

        raise ValueError(f"Order not found: {order_id}")

    def _parse_order(self, data: dict) -> OrderResponse:
        """Parse order data from API response."""
        status_map = {
            "COMPLETE": OrderStatus.COMPLETE,
            "REJECTED": OrderStatus.REJECTED,
            "CANCELLED": OrderStatus.CANCELLED,
            "OPEN": OrderStatus.OPEN,
            "PENDING": OrderStatus.PENDING,
            "TRIGGER PENDING": OrderStatus.TRIGGER_PENDING,
        }

        return OrderResponse(
            order_id=data["order_id"],
            status=status_map.get(data["status"], OrderStatus.PENDING),
            symbol=data["tradingsymbol"],
            exchange=Exchange[data["exchange"]],
            side=OrderSide[data["transaction_type"]],
            quantity=data["quantity"],
            filled_quantity=data.get("filled_quantity", 0),
            pending_quantity=data.get("pending_quantity", data["quantity"]),
            average_price=(
                Decimal(str(data["average_price"])) if data.get("average_price") else None
            ),
            placed_at=(
                datetime.fromisoformat(data["order_timestamp"])
                if data.get("order_timestamp")
                else datetime.now()
            ),
            updated_at=(
                datetime.fromisoformat(data["exchange_timestamp"])
                if data.get("exchange_timestamp")
                else datetime.now()
            ),
            rejection_reason=data.get("status_message"),
            tag=data.get("tag"),
        )

    async def get_order_history(self, order_id: str) -> list[dict]:
        """Get order modification history."""
        data = await self._request("GET", f"/orders/{order_id}")
        return data

    async def get_trades(self, order_id: str | None = None) -> list[dict]:
        """Get executed trades."""
        if order_id:
            data = await self._request("GET", f"/orders/{order_id}/trades")
        else:
            data = await self._request("GET", "/trades")
        return data

    async def get_margins(self) -> dict:
        """Get available margins."""
        data = await self._request("GET", "/user/margins")
        return data

    async def get_funds(self) -> dict:
        """Get fund details."""
        data = await self._request("GET", "/user/margins")

        equity = data.get("equity", {})
        return {
            "available_cash": equity.get("available", {}).get("cash", 0),
            "available_margin": equity.get("available", {}).get("live_balance", 0),
            "used_margin": equity.get("utilised", {}).get("debits", 0),
            "opening_balance": equity.get("available", {}).get("opening_balance", 0),
            "payin": equity.get("available", {}).get("intraday_payin", 0),
            "collateral": equity.get("available", {}).get("collateral", 0),
        }

    async def get_market_hours(self, exchange: Exchange = Exchange.NSE) -> dict:
        """
        Get market trading hours for an exchange.

        Args:
            exchange: The exchange to get hours for

        Returns:
            Dictionary with market hours information:
            - is_open: Whether market is currently open
            - pre_open_start: Pre-open session start time
            - pre_open_end: Pre-open session end time
            - market_open: Regular trading start time
            - market_close: Regular trading end time
            - next_open: Next market open time (if currently closed)
        """
        from datetime import time as dt_time
        from zoneinfo import ZoneInfo

        ist = ZoneInfo("Asia/Kolkata")
        now = datetime.now(ist)
        current_time = now.time()
        weekday = now.weekday()  # 0 = Monday, 6 = Sunday

        # NSE/BSE market hours (IST)
        market_hours = {
            Exchange.NSE: {
                "pre_open_start": dt_time(9, 0),
                "pre_open_end": dt_time(9, 8),
                "market_open": dt_time(9, 15),
                "market_close": dt_time(15, 30),
                "post_close_end": dt_time(16, 0),
            },
            Exchange.BSE: {
                "pre_open_start": dt_time(9, 0),
                "pre_open_end": dt_time(9, 8),
                "market_open": dt_time(9, 15),
                "market_close": dt_time(15, 30),
                "post_close_end": dt_time(16, 0),
            },
            Exchange.NFO: {
                "pre_open_start": None,
                "pre_open_end": None,
                "market_open": dt_time(9, 15),
                "market_close": dt_time(15, 30),
                "post_close_end": dt_time(16, 0),
            },
            Exchange.MCX: {
                "pre_open_start": None,
                "pre_open_end": None,
                "market_open": dt_time(9, 0),
                "market_close": dt_time(23, 30),
                "post_close_end": dt_time(23, 55),
            },
            Exchange.CDS: {
                "pre_open_start": None,
                "pre_open_end": None,
                "market_open": dt_time(9, 0),
                "market_close": dt_time(17, 0),
                "post_close_end": dt_time(17, 30),
            },
        }

        hours = market_hours.get(exchange, market_hours[Exchange.NSE])

        # Check if weekend
        is_weekend = weekday >= 5

        # Check if market is open
        is_pre_open = False
        is_regular_session = False
        is_post_close = False

        if not is_weekend:
            if hours["pre_open_start"] and hours["pre_open_end"]:
                is_pre_open = hours["pre_open_start"] <= current_time < hours["pre_open_end"]

            is_regular_session = hours["market_open"] <= current_time < hours["market_close"]
            is_post_close = hours["market_close"] <= current_time < hours["post_close_end"]

        is_open = is_regular_session

        # Calculate next open time
        next_open = None
        if not is_open:
            if is_weekend:
                # Next Monday
                days_until_monday = (7 - weekday) % 7
                if days_until_monday == 0:
                    days_until_monday = 7
                next_open_date = now.date() + timedelta(days=days_until_monday)
            elif current_time >= hours["market_close"]:
                # Next trading day
                next_open_date = now.date() + timedelta(days=1)
                # Skip weekends
                while next_open_date.weekday() >= 5:
                    next_open_date += timedelta(days=1)
            else:
                # Today
                next_open_date = now.date()

            next_open = datetime.combine(next_open_date, hours["market_open"]).replace(tzinfo=ist)

        return {
            "exchange": exchange.value,
            "is_open": is_open,
            "is_pre_open": is_pre_open,
            "is_post_close": is_post_close,
            "is_weekend": is_weekend,
            "pre_open_start": (
                hours["pre_open_start"].isoformat() if hours["pre_open_start"] else None
            ),
            "pre_open_end": hours["pre_open_end"].isoformat() if hours["pre_open_end"] else None,
            "market_open": hours["market_open"].isoformat(),
            "market_close": hours["market_close"].isoformat(),
            "current_time": current_time.isoformat(),
            "next_open": next_open.isoformat() if next_open else None,
            "timezone": "Asia/Kolkata",
        }

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
