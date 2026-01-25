"""
Integration tests for broker adapters.

Tests broker adapter interfaces with mock HTTP responses.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import aiohttp


class TestZerodhaAdapter:
    """Test Zerodha broker adapter."""

    @pytest.fixture
    def zerodha_adapter(self):
        """Create a Zerodha adapter instance."""
        from tensor_portfolio.execution.brokers.zerodha import ZerodhaAdapter
        return ZerodhaAdapter(api_key="test_api_key", api_secret="test_api_secret")

    @pytest.fixture
    def mock_auth_token(self):
        """Create a mock auth token."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType
        return AuthToken(
            access_token="test_access_token",
            refresh_token="test_refresh_token",
            broker=BrokerType.ZERODHA,
            user_id="test_user",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=["orders", "holdings"],
        )

    def test_adapter_initialization(self, zerodha_adapter):
        """Test adapter initializes correctly."""
        assert zerodha_adapter.api_key == "test_api_key"
        assert zerodha_adapter.api_secret == "test_api_secret"
        assert zerodha_adapter.auth_token is None

    def test_get_market_hours(self, zerodha_adapter):
        """Test getting market hours for exchanges."""
        market_hours = zerodha_adapter.get_market_hours()

        assert market_hours is not None
        assert "NSE" in market_hours or "nse" in str(market_hours).lower()

    @pytest.mark.asyncio
    async def test_get_holdings_requires_auth(self, zerodha_adapter):
        """Test that getting holdings requires authentication."""
        # Without auth token, should raise or return empty
        with pytest.raises(Exception):
            await zerodha_adapter.get_holdings()

    @pytest.mark.asyncio
    async def test_get_holdings_with_mock_response(self, zerodha_adapter, mock_auth_token):
        """Test getting holdings with mocked API response."""
        zerodha_adapter.auth_token = mock_auth_token

        mock_response = {
            "status": "success",
            "data": [
                {
                    "tradingsymbol": "RELIANCE",
                    "exchange": "NSE",
                    "isin": "INE002A01018",
                    "quantity": 100,
                    "average_price": 2500.0,
                    "last_price": 2850.0,
                    "pnl": 35000.0,
                    "product": "CNC",
                },
                {
                    "tradingsymbol": "TCS",
                    "exchange": "NSE",
                    "isin": "INE467B01029",
                    "quantity": 50,
                    "average_price": 3500.0,
                    "last_price": 3950.0,
                    "pnl": 22500.0,
                    "product": "CNC",
                },
            ],
        }

        with patch.object(zerodha_adapter, '_make_request', AsyncMock(return_value=mock_response)):
            holdings = await zerodha_adapter.get_holdings()

            assert len(holdings) == 2
            assert holdings[0].symbol == "RELIANCE"
            assert holdings[0].quantity == 100
            assert holdings[1].symbol == "TCS"

    @pytest.mark.asyncio
    async def test_get_quote_with_mock(self, zerodha_adapter, mock_auth_token):
        """Test getting market quote with mocked response."""
        zerodha_adapter.auth_token = mock_auth_token

        mock_response = {
            "status": "success",
            "data": {
                "NSE:RELIANCE": {
                    "last_price": 2850.0,
                    "ohlc": {
                        "open": 2800.0,
                        "high": 2860.0,
                        "low": 2790.0,
                        "close": 2830.0,
                    },
                    "volume": 1000000,
                    "depth": {
                        "buy": [{"price": 2849.0, "quantity": 100}],
                        "sell": [{"price": 2851.0, "quantity": 150}],
                    },
                }
            },
        }

        with patch.object(zerodha_adapter, '_make_request', AsyncMock(return_value=mock_response)):
            quote = await zerodha_adapter.get_quote("RELIANCE", "NSE")

            assert quote is not None
            assert quote.symbol == "RELIANCE"
            assert quote.last_price == 2850.0

    @pytest.mark.asyncio
    async def test_place_order_validation(self, zerodha_adapter, mock_auth_token):
        """Test order placement validation."""
        from tensor_portfolio.execution.brokers.base import Order, OrderType, OrderSide, ProductType

        zerodha_adapter.auth_token = mock_auth_token

        order = Order(
            symbol="RELIANCE",
            exchange="NSE",
            quantity=10,
            order_type=OrderType.MARKET,
            side=OrderSide.BUY,
            product=ProductType.CNC,
        )

        mock_response = {
            "status": "success",
            "data": {
                "order_id": "220101000000001",
            },
        }

        with patch.object(zerodha_adapter, '_make_request', AsyncMock(return_value=mock_response)):
            response = await zerodha_adapter.place_order(order)

            assert response is not None
            assert response.order_id == "220101000000001"


class TestUpstoxAdapter:
    """Test Upstox broker adapter."""

    @pytest.fixture
    def upstox_adapter(self):
        """Create an Upstox adapter instance."""
        from tensor_portfolio.execution.brokers.upstox import UpstoxAdapter
        return UpstoxAdapter(client_id="test_client_id", client_secret="test_client_secret")

    @pytest.fixture
    def mock_auth_token(self):
        """Create a mock auth token."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType
        return AuthToken(
            access_token="test_access_token",
            refresh_token="test_refresh_token",
            broker=BrokerType.UPSTOX,
            user_id="test_user",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=["orders", "holdings"],
        )

    def test_adapter_initialization(self, upstox_adapter):
        """Test adapter initializes correctly."""
        assert upstox_adapter.client_id == "test_client_id"
        assert upstox_adapter.client_secret == "test_client_secret"

    @pytest.mark.asyncio
    async def test_get_holdings_requires_auth(self, upstox_adapter):
        """Test that getting holdings requires authentication."""
        with pytest.raises(Exception):
            await upstox_adapter.get_holdings()

    @pytest.mark.asyncio
    async def test_get_holdings_with_mock(self, upstox_adapter, mock_auth_token):
        """Test getting holdings with mocked response."""
        upstox_adapter.auth_token = mock_auth_token

        mock_response = {
            "status": "success",
            "data": [
                {
                    "trading_symbol": "RELIANCE",
                    "exchange": "NSE",
                    "isin": "INE002A01018",
                    "quantity": 100,
                    "average_price": 2500.0,
                    "last_price": 2850.0,
                    "pnl": 35000.0,
                    "product": "D",  # Delivery
                },
            ],
        }

        with patch.object(upstox_adapter, '_make_request', AsyncMock(return_value=mock_response)):
            holdings = await upstox_adapter.get_holdings()

            assert len(holdings) >= 1
            assert holdings[0].symbol == "RELIANCE"


class TestGrowwAdapter:
    """Test Groww broker adapter."""

    @pytest.fixture
    def groww_adapter(self):
        """Create a Groww adapter instance (paper trading mode)."""
        from tensor_portfolio.execution.brokers.groww import GrowwAdapter
        return GrowwAdapter(paper_trading=True)

    def test_adapter_initialization(self, groww_adapter):
        """Test adapter initializes in paper trading mode."""
        assert groww_adapter.paper_trading is True

    @pytest.mark.asyncio
    async def test_paper_trading_get_holdings(self, groww_adapter):
        """Test paper trading returns mock holdings."""
        holdings = await groww_adapter.get_holdings()

        # Paper trading should return some mock data or empty list
        assert isinstance(holdings, list)

    @pytest.mark.asyncio
    async def test_paper_trading_place_order(self, groww_adapter):
        """Test paper trading accepts orders."""
        from tensor_portfolio.execution.brokers.base import Order, OrderType, OrderSide, ProductType

        order = Order(
            symbol="RELIANCE",
            exchange="NSE",
            quantity=10,
            order_type=OrderType.MARKET,
            side=OrderSide.BUY,
            product=ProductType.CNC,
        )

        response = await groww_adapter.place_order(order)

        # Paper trading should accept and return a mock response
        assert response is not None
        assert response.order_id is not None


class TestBrokerAdapterBase:
    """Test base broker adapter functionality."""

    def test_broker_type_enum(self):
        """Test BrokerType enum values."""
        from tensor_portfolio.execution.brokers.base import BrokerType

        assert BrokerType.ZERODHA.value == "ZERODHA"
        assert BrokerType.UPSTOX.value == "UPSTOX"
        assert BrokerType.GROWW.value == "GROWW"

    def test_order_type_enum(self):
        """Test OrderType enum values."""
        from tensor_portfolio.execution.brokers.base import OrderType

        assert OrderType.MARKET.value in ["MARKET", "market"]
        assert OrderType.LIMIT.value in ["LIMIT", "limit"]

    def test_order_side_enum(self):
        """Test OrderSide enum values."""
        from tensor_portfolio.execution.brokers.base import OrderSide

        assert OrderSide.BUY.value in ["BUY", "buy"]
        assert OrderSide.SELL.value in ["SELL", "sell"]

    def test_exchange_enum(self):
        """Test Exchange enum values."""
        from tensor_portfolio.execution.brokers.base import Exchange

        assert Exchange.NSE.value in ["NSE", "nse"]
        assert Exchange.BSE.value in ["BSE", "bse"]

    def test_holding_dataclass(self):
        """Test Holding dataclass creation."""
        from tensor_portfolio.execution.brokers.base import Holding

        holding = Holding(
            symbol="RELIANCE",
            exchange="NSE",
            isin="INE002A01018",
            quantity=100,
            average_price=2500.0,
            last_price=2850.0,
            pnl=35000.0,
            pnl_percentage=14.0,
            product="CNC",
        )

        assert holding.symbol == "RELIANCE"
        assert holding.quantity == 100
        assert holding.pnl == 35000.0

    def test_order_dataclass(self):
        """Test Order dataclass creation."""
        from tensor_portfolio.execution.brokers.base import Order, OrderType, OrderSide, ProductType

        order = Order(
            symbol="RELIANCE",
            exchange="NSE",
            quantity=10,
            order_type=OrderType.LIMIT,
            side=OrderSide.BUY,
            product=ProductType.CNC,
            price=2800.0,
        )

        assert order.symbol == "RELIANCE"
        assert order.quantity == 10
        assert order.price == 2800.0

    def test_market_quote_dataclass(self):
        """Test MarketQuote dataclass creation."""
        from tensor_portfolio.execution.brokers.base import MarketQuote

        quote = MarketQuote(
            symbol="RELIANCE",
            exchange="NSE",
            last_price=2850.0,
            bid_price=2849.0,
            ask_price=2851.0,
            open=2800.0,
            high=2860.0,
            low=2790.0,
            close=2830.0,
            volume=1000000,
            timestamp=datetime.now(),
        )

        assert quote.symbol == "RELIANCE"
        assert quote.last_price == 2850.0
        assert quote.bid_price == 2849.0


class TestAuthToken:
    """Test AuthToken functionality."""

    def test_auth_token_creation(self):
        """Test AuthToken dataclass creation."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType

        token = AuthToken(
            access_token="test_access",
            refresh_token="test_refresh",
            broker=BrokerType.ZERODHA,
            user_id="user123",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=["orders", "holdings"],
        )

        assert token.access_token == "test_access"
        assert token.broker == BrokerType.ZERODHA
        assert "orders" in token.scopes

    def test_auth_token_expiry(self):
        """Test AuthToken expiry checking."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType

        # Expired token
        expired_token = AuthToken(
            access_token="test_access",
            refresh_token="test_refresh",
            broker=BrokerType.ZERODHA,
            user_id="user123",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() - timedelta(hours=1),
            scopes=[],
        )

        # Valid token
        valid_token = AuthToken(
            access_token="test_access",
            refresh_token="test_refresh",
            broker=BrokerType.ZERODHA,
            user_id="user123",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=[],
        )

        assert expired_token.expires_at < datetime.now()
        assert valid_token.expires_at > datetime.now()


class TestBrokerErrorHandling:
    """Test broker adapter error handling."""

    @pytest.fixture
    def zerodha_adapter(self):
        """Create a Zerodha adapter instance."""
        from tensor_portfolio.execution.brokers.zerodha import ZerodhaAdapter
        return ZerodhaAdapter(api_key="test_api_key", api_secret="test_api_secret")

    @pytest.mark.asyncio
    async def test_api_error_handling(self, zerodha_adapter):
        """Test handling of API errors."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType

        zerodha_adapter.auth_token = AuthToken(
            access_token="invalid_token",
            refresh_token="test_refresh",
            broker=BrokerType.ZERODHA,
            user_id="user123",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=[],
        )

        # Mock an API error response
        mock_error_response = {
            "status": "error",
            "message": "Invalid token",
            "error_type": "TokenException",
        }

        with patch.object(zerodha_adapter, '_make_request', AsyncMock(side_effect=Exception("Invalid token"))):
            with pytest.raises(Exception) as exc_info:
                await zerodha_adapter.get_holdings()

            assert "token" in str(exc_info.value).lower() or "Invalid" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_network_error_handling(self, zerodha_adapter):
        """Test handling of network errors."""
        from tensor_portfolio.execution.brokers.base import AuthToken, BrokerType

        zerodha_adapter.auth_token = AuthToken(
            access_token="test_token",
            refresh_token="test_refresh",
            broker=BrokerType.ZERODHA,
            user_id="user123",
            user_name="Test User",
            email="test@example.com",
            expires_at=datetime.now() + timedelta(hours=8),
            scopes=[],
        )

        with patch.object(zerodha_adapter, '_make_request', AsyncMock(side_effect=aiohttp.ClientError("Network error"))):
            with pytest.raises(Exception):
                await zerodha_adapter.get_holdings()
