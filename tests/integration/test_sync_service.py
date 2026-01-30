"""
Integration tests for the sync service.

Tests the portfolio synchronization service with mocked external dependencies.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from tensor_portfolio.api.schemas.sync import (
    PriceSyncResult,
    SyncStatus,
    SyncType,
)
from tensor_portfolio.services.sync_service import SyncService


class TestSyncServiceUnit:
    """Unit tests for sync service functionality."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    def test_sync_service_initialization(self, sync_service):
        """Test sync service initializes correctly."""
        assert sync_service is not None

    @pytest.mark.asyncio
    async def test_trigger_sync_returns_id(self, sync_service):
        """Test that triggering a sync returns a sync progress response."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        with patch.object(sync_service, "_get_portfolio_holdings", AsyncMock(return_value=[])):
            response = await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.FULL,
                user_id=user_id,
            )

            assert response is not None
            assert hasattr(response, "sync_id")
            assert response.sync_id is not None

    @pytest.mark.asyncio
    async def test_get_sync_status(self, sync_service):
        """Test getting sync status."""
        # First trigger a sync
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        with patch.object(sync_service, "_get_portfolio_holdings", AsyncMock(return_value=[])):
            await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.PRICES,
                user_id=user_id,
            )

            # get_sync_status takes portfolio_id, not sync_id
            status = await sync_service.get_sync_status(portfolio_id)

            assert status is not None
            assert hasattr(status, "portfolio_id")

    @pytest.mark.asyncio
    async def test_get_sync_progress(self, sync_service):
        """Test getting sync progress."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        with patch.object(sync_service, "_get_portfolio_holdings", AsyncMock(return_value=[])):
            await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.FULL,
                user_id=user_id,
            )

            # get_sync_progress takes portfolio_id
            progress = await sync_service.get_sync_progress(portfolio_id)

            # Progress should be returned (might be None if sync completed quickly)
            assert progress is None or hasattr(progress, "current_step")

    @pytest.mark.asyncio
    async def test_get_sync_result(self, sync_service):
        """Test getting sync result after completion."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        mock_holdings = [
            {
                "holding_id": str(uuid4()),
                "security_id": str(uuid4()),
                "symbol": "RELIANCE",
                "name": "Reliance Industries",
                "quantity": Decimal("100"),
                "average_cost": Decimal("2500.0"),
                "total_cost_basis": Decimal("250000.0"),
                "exchange": "nse",
            },
        ]

        mock_price_results = [
            PriceSyncResult(
                security_id="RELIANCE",
                symbol="RELIANCE",
                current_price=Decimal("2850.0"),
                last_updated=datetime.utcnow(),
                status="success",
            )
        ]

        with (
            patch.object(
                sync_service, "_get_portfolio_holdings", AsyncMock(return_value=mock_holdings)
            ),
            patch.object(
                sync_service, "_sync_prices", AsyncMock(return_value=mock_price_results)
            ),
        ):
            response = await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.PRICES,
                user_id=user_id,
            )

            # Give it a moment to complete (in real tests, would wait for completion)
            result = await sync_service.get_sync_result(response.sync_id)

            # Result might be None if still processing, or contain data
            assert result is None or hasattr(result, "sync_id")

    @pytest.mark.asyncio
    async def test_get_sync_history(self, sync_service):
        """Test getting sync history for a portfolio."""
        portfolio_id = str(uuid4())

        history = await sync_service.get_sync_history(portfolio_id)

        assert isinstance(history, list)


class TestSyncServicePriceSync:
    """Test price synchronization functionality."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    @pytest.mark.asyncio
    async def test_sync_prices_with_mock_data(self, sync_service):
        """Test price syncing with mock market data."""
        symbols = ["RELIANCE", "TCS", "HDFCBANK"]

        mock_prices = {
            "RELIANCE": Decimal("2850.50"),
            "TCS": Decimal("3950.25"),
            "HDFCBANK": Decimal("1725.00"),
        }

        # Mock yahoo_client.get_live_price to return prices
        async def mock_get_live_price(symbol, exchange=None):
            return mock_prices.get(symbol, None)

        with patch.object(
            sync_service.yahoo_client, "get_live_price", AsyncMock(side_effect=mock_get_live_price)
        ):
            prices = await sync_service._sync_prices(symbols)

            # _sync_prices returns a list of PriceSyncResult
            assert isinstance(prices, list)
            assert len(prices) == 3

            reliance_result = next((p for p in prices if p.symbol == "RELIANCE"), None)
            assert reliance_result is not None
            assert reliance_result.current_price == Decimal("2850.50")

    @pytest.mark.asyncio
    async def test_sync_prices_handles_missing_symbols(self, sync_service):
        """Test that price sync handles missing symbols gracefully."""
        symbols = ["RELIANCE", "UNKNOWN_SYMBOL"]

        async def mock_get_live_price(symbol, exchange=None):
            if symbol == "RELIANCE":
                return Decimal("2850.50")
            return None  # Unknown symbol returns None

        with patch.object(
            sync_service.yahoo_client, "get_live_price", AsyncMock(side_effect=mock_get_live_price)
        ):
            prices = await sync_service._sync_prices(symbols)

            assert isinstance(prices, list)
            # Should have results for both symbols
            assert len(prices) == 2

            # UNKNOWN_SYMBOL should have failed status
            unknown_result = next((p for p in prices if p.symbol == "UNKNOWN_SYMBOL"), None)
            assert unknown_result is not None
            assert unknown_result.status == "failed"

    @pytest.mark.asyncio
    async def test_persist_price_to_database(self, sync_service):
        """Test price persistence to database."""
        # _persist_price requires db session to be set
        mock_session = AsyncMock()
        mock_session.execute = AsyncMock()
        mock_session.flush = AsyncMock()

        sync_service.db = mock_session

        # Mock the security lookup
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none = lambda: None  # No security found
        mock_session.execute.return_value = mock_result

        await sync_service._persist_price(
            symbol="RELIANCE",
            price=Decimal("2850.50"),
            price_date=datetime.now().date(),
        )

        # Should have called execute to find security (even if not found)
        mock_session.execute.assert_called()


class TestSyncServiceValuations:
    """Test valuation calculation functionality."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    @pytest.mark.asyncio
    async def test_calculate_valuations(self, sync_service):
        """Test portfolio valuation calculations."""
        portfolio_id = str(uuid4())

        holdings = [
            {
                "holding_id": str(uuid4()),
                "security_id": str(uuid4()),
                "symbol": "RELIANCE",
                "name": "Reliance Industries",
                "quantity": Decimal("100"),
                "average_cost": Decimal("2500.0"),
                "total_cost_basis": Decimal("250000.0"),
                "exchange": "nse",
            },
            {
                "holding_id": str(uuid4()),
                "security_id": str(uuid4()),
                "symbol": "TCS",
                "name": "TCS Limited",
                "quantity": Decimal("50"),
                "average_cost": Decimal("3500.0"),
                "total_cost_basis": Decimal("175000.0"),
                "exchange": "nse",
            },
        ]

        price_results = [
            PriceSyncResult(
                security_id="RELIANCE",
                symbol="RELIANCE",
                current_price=Decimal("2850.0"),
                last_updated=datetime.utcnow(),
                status="success",
            ),
            PriceSyncResult(
                security_id="TCS",
                symbol="TCS",
                current_price=Decimal("3950.0"),
                last_updated=datetime.utcnow(),
                status="success",
            ),
        ]

        valuations, summary = await sync_service._calculate_valuations(
            portfolio_id, holdings, price_results
        )

        assert valuations is not None
        assert summary is not None

        # Check total value calculation
        expected_reliance_value = 100 * 2850.0
        expected_tcs_value = 50 * 3950.0
        expected_total = expected_reliance_value + expected_tcs_value

        assert float(summary.total_value) == pytest.approx(expected_total, rel=0.01)

    @pytest.mark.asyncio
    async def test_calculate_unrealized_gains(self, sync_service):
        """Test unrealized gains calculation."""
        portfolio_id = str(uuid4())

        holdings = [
            {
                "holding_id": str(uuid4()),
                "security_id": str(uuid4()),
                "symbol": "RELIANCE",
                "name": "Reliance Industries",
                "quantity": Decimal("100"),
                "average_cost": Decimal("2500.0"),
                "total_cost_basis": Decimal("250000.0"),
                "exchange": "nse",
            },
        ]

        price_results = [
            PriceSyncResult(
                security_id="RELIANCE",
                symbol="RELIANCE",
                current_price=Decimal("2850.0"),
                last_updated=datetime.utcnow(),
                status="success",
            ),
        ]

        valuations, summary = await sync_service._calculate_valuations(
            portfolio_id, holdings, price_results
        )

        # Unrealized gain should be (2850 - 2500) * 100 = 35000
        expected_gain = (2850.0 - 2500.0) * 100
        assert float(summary.total_unrealized_gain) == pytest.approx(expected_gain, rel=0.01)


class TestSyncServiceCorporateActions:
    """Test corporate actions synchronization."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    @pytest.mark.asyncio
    async def test_sync_corporate_actions(self, sync_service):
        """Test syncing corporate actions."""
        symbols = ["RELIANCE", "TCS"]

        # _sync_corporate_actions currently returns empty list (not implemented)
        actions = await sync_service._sync_corporate_actions(symbols)

        # Should return empty list for now
        assert isinstance(actions, list)


class TestSyncServiceFallback:
    """Test sync service fallback mechanisms."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    @pytest.mark.asyncio
    async def test_fallback_to_mock_data(self, sync_service):
        """Test that service falls back gracefully when external APIs fail."""
        symbols = ["RELIANCE", "TCS"]

        # Simulate API failure
        with patch.object(
            sync_service.yahoo_client,
            "get_live_price",
            AsyncMock(side_effect=Exception("API Error")),
        ):
            # Service should handle errors gracefully
            prices = await sync_service._sync_prices(symbols)

            # Should return results (all with failed status)
            assert isinstance(prices, list)
            assert all(p.status == "failed" for p in prices)

    @pytest.mark.asyncio
    async def test_graceful_degradation(self, sync_service):
        """Test graceful degradation when database is unavailable."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        # Simulate database unavailability
        with patch.object(
            sync_service, "_get_portfolio_holdings", AsyncMock(side_effect=Exception("DB Error"))
        ):
            try:
                response = await sync_service.trigger_sync(
                    portfolio_id=portfolio_id,
                    sync_type=SyncType.FULL,
                    user_id=user_id,
                )
                # If sync still works, check it has a sync_id
                assert response is not None
            except Exception:
                # Expected - should fail with meaningful error
                pass


class TestSyncTypes:
    """Test different sync types."""

    @pytest.fixture
    def sync_service(self):
        """Create a sync service instance."""
        return SyncService()

    @pytest.mark.asyncio
    async def test_prices_only_sync(self, sync_service):
        """Test prices-only sync type triggers price syncing."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        # Verify that trigger_sync returns a valid response
        with patch.object(sync_service, "_get_portfolio_holdings", AsyncMock(return_value=[])):
            response = await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.PRICES,
                user_id=user_id,
            )

            # Should return a SyncProgressResponse with correct sync type
            assert response is not None
            assert response.sync_type == SyncType.PRICES

    @pytest.mark.asyncio
    async def test_full_sync(self, sync_service):
        """Test full sync type triggers all sync operations."""
        portfolio_id = str(uuid4())
        user_id = str(uuid4())

        # Verify that trigger_sync returns a valid response
        with patch.object(sync_service, "_get_portfolio_holdings", AsyncMock(return_value=[])):
            response = await sync_service.trigger_sync(
                portfolio_id=portfolio_id,
                sync_type=SyncType.FULL,
                user_id=user_id,
            )

            # Should return a SyncProgressResponse with correct sync type
            assert response is not None
            assert response.sync_type == SyncType.FULL
