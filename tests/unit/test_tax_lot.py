"""
Unit tests for Tax Lot Tracker module.

Tests the tax lot tracking, FIFO matching, and capital gains
calculation functionality for Indian equity taxation.
"""

import pytest
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from tensor_portfolio.tax.lot_tracker import (
    TaxLot,
    TaxEvent,
    TaxLotTracker,
    LotSource,
    LotStatus,
)


class TestTaxLot:
    """Test TaxLot dataclass."""

    def test_create_purchase_lot(self):
        """Test creating a purchase tax lot."""
        lot = TaxLot(
            id="lot_001",
            symbol="RELIANCE",
            quantity=100,
            purchase_price=Decimal("2400.00"),
            purchase_date=date(2023, 1, 15),
            source=LotSource.PURCHASE,
        )

        assert lot.symbol == "RELIANCE"
        assert lot.quantity == 100
        assert lot.purchase_price == Decimal("2400.00")
        assert lot.source == LotSource.PURCHASE
        assert lot.status == LotStatus.OPEN

    def test_lot_cost_basis(self):
        """Test cost basis calculation."""
        lot = TaxLot(
            id="lot_001",
            symbol="TCS",
            quantity=50,
            purchase_price=Decimal("3200.00"),
            purchase_date=date(2023, 6, 1),
            brokerage=Decimal("80.00"),
            stt=Decimal("16.00"),
            stamp_duty=Decimal("2.40"),
        )

        expected_cost_basis = 50 * 3200 + 80 + 16 + 2.40
        assert lot.cost_basis == Decimal(str(expected_cost_basis))

    def test_lot_holding_days(self):
        """Test holding period calculation."""
        purchase_date = date(2023, 1, 1)
        lot = TaxLot(
            id="lot_001",
            symbol="INFY",
            quantity=30,
            purchase_price=Decimal("1500.00"),
            purchase_date=purchase_date,
        )

        # Calculate expected holding days
        as_of = date(2024, 1, 1)
        expected_days = (as_of - purchase_date).days

        assert lot.holding_days(as_of) == expected_days

    def test_lot_is_ltcg_eligible(self):
        """Test LTCG eligibility (12+ months holding)."""
        # LTCG eligible lot (>12 months)
        ltcg_lot = TaxLot(
            id="lot_001",
            symbol="HDFC",
            quantity=100,
            purchase_price=Decimal("1500.00"),
            purchase_date=date(2022, 1, 1),
        )
        assert ltcg_lot.is_ltcg_eligible(as_of=date(2024, 1, 1)) is True

        # STCG lot (<12 months)
        stcg_lot = TaxLot(
            id="lot_002",
            symbol="HDFC",
            quantity=100,
            purchase_price=Decimal("1500.00"),
            purchase_date=date(2023, 8, 1),
        )
        assert stcg_lot.is_ltcg_eligible(as_of=date(2024, 1, 1)) is False

    def test_lot_bonus_share(self):
        """Test bonus share lot creation."""
        lot = TaxLot(
            id="lot_bonus_001",
            symbol="RELIANCE",
            quantity=50,
            purchase_price=Decimal("0.00"),  # Bonus shares have zero cost
            purchase_date=date(2023, 9, 15),
            source=LotSource.BONUS,
            parent_lot_id="lot_001",
        )

        assert lot.source == LotSource.BONUS
        assert lot.purchase_price == Decimal("0.00")
        assert lot.parent_lot_id == "lot_001"


class TestTaxLotTracker:
    """Test TaxLotTracker class."""

    @pytest.fixture
    def tracker(self):
        """Create a fresh tax lot tracker."""
        return TaxLotTracker()

    @pytest.fixture
    def tracker_with_lots(self, tracker):
        """Create tracker with some existing lots."""
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2400.00"),
            date=date(2022, 3, 15),
        )
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=50,
            price=Decimal("2500.00"),
            date=date(2023, 6, 20),
        )
        tracker.add_purchase(
            symbol="TCS",
            quantity=30,
            price=Decimal("3200.00"),
            date=date(2023, 1, 10),
        )
        return tracker

    def test_add_purchase(self, tracker):
        """Test adding a purchase lot."""
        lot_id = tracker.add_purchase(
            symbol="INFY",
            quantity=100,
            price=Decimal("1500.00"),
            date=date(2023, 5, 1),
        )

        assert lot_id is not None
        lot = tracker.get_lot(lot_id)
        assert lot.symbol == "INFY"
        assert lot.quantity == 100

    def test_add_purchase_with_costs(self, tracker):
        """Test adding purchase with transaction costs."""
        lot_id = tracker.add_purchase(
            symbol="HDFC",
            quantity=100,
            price=Decimal("1600.00"),
            date=date(2023, 7, 1),
            brokerage=Decimal("40.00"),
            stt=Decimal("16.00"),
            stamp_duty=Decimal("2.40"),
        )

        lot = tracker.get_lot(lot_id)
        assert lot.brokerage == Decimal("40.00")
        assert lot.stt == Decimal("16.00")

    def test_get_lots_by_symbol(self, tracker_with_lots):
        """Test retrieving lots by symbol."""
        reliance_lots = tracker_with_lots.get_lots_by_symbol("RELIANCE")
        assert len(reliance_lots) == 2

        tcs_lots = tracker_with_lots.get_lots_by_symbol("TCS")
        assert len(tcs_lots) == 1

    def test_get_total_quantity(self, tracker_with_lots):
        """Test total quantity calculation."""
        reliance_qty = tracker_with_lots.get_total_quantity("RELIANCE")
        assert reliance_qty == 150  # 100 + 50

        tcs_qty = tracker_with_lots.get_total_quantity("TCS")
        assert tcs_qty == 30

    def test_get_average_cost(self, tracker_with_lots):
        """Test average cost calculation."""
        # Reliance: (100 * 2400 + 50 * 2500) / 150 = 2433.33
        avg_cost = tracker_with_lots.get_average_cost("RELIANCE")
        expected = (100 * 2400 + 50 * 2500) / 150
        assert float(avg_cost) == pytest.approx(expected, rel=0.01)


class TestFIFOMatching:
    """Test FIFO sale matching."""

    @pytest.fixture
    def tracker_for_sale(self):
        """Create tracker with lots ready for sale."""
        tracker = TaxLotTracker()
        # Add lots in chronological order
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2000.00"),  # Oldest, LTCG eligible
            date=date(2022, 1, 15),
        )
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=50,
            price=Decimal("2400.00"),  # Middle
            date=date(2023, 3, 20),
        )
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=75,
            price=Decimal("2800.00"),  # Newest
            date=date(2023, 9, 10),
        )
        return tracker

    def test_fifo_sale_single_lot(self, tracker_for_sale):
        """Test FIFO sale from single lot."""
        result = tracker_for_sale.sell_fifo(
            symbol="RELIANCE",
            quantity=50,
            price=Decimal("2900.00"),
            date=date(2024, 1, 15),
        )

        assert result.quantity_sold == 50
        assert len(result.matched_lots) == 1
        # Should match from oldest lot first
        assert result.matched_lots[0]["lot_purchase_date"] == date(2022, 1, 15)

    def test_fifo_sale_multiple_lots(self, tracker_for_sale):
        """Test FIFO sale spanning multiple lots."""
        result = tracker_for_sale.sell_fifo(
            symbol="RELIANCE",
            quantity=120,  # More than first lot
            price=Decimal("2900.00"),
            date=date(2024, 1, 15),
        )

        assert result.quantity_sold == 120
        assert len(result.matched_lots) == 2
        # First 100 from oldest, 20 from middle lot

    def test_fifo_sale_capital_gains(self, tracker_for_sale):
        """Test capital gains calculation from FIFO sale."""
        result = tracker_for_sale.sell_fifo(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2900.00"),  # Selling at 2900
            date=date(2024, 1, 15),
        )

        # Gain = 100 * (2900 - 2000) = 90000
        expected_gain = 100 * (2900 - 2000)
        assert float(result.total_gain) == expected_gain

    def test_fifo_sale_ltcg_stcg_split(self, tracker_for_sale):
        """Test LTCG/STCG classification in sale."""
        result = tracker_for_sale.sell_fifo(
            symbol="RELIANCE",
            quantity=120,
            price=Decimal("2900.00"),
            date=date(2024, 1, 15),  # First lot is LTCG, second is STCG
        )

        # First 100 should be LTCG (>12 months)
        # Next 20 should be STCG (<12 months)
        assert result.ltcg_amount > 0
        assert result.stcg_amount > 0

    def test_fifo_insufficient_quantity(self, tracker_for_sale):
        """Test selling more than available quantity."""
        with pytest.raises(ValueError, match="Insufficient"):
            tracker_for_sale.sell_fifo(
                symbol="RELIANCE",
                quantity=300,  # More than total 225
                price=Decimal("2900.00"),
                date=date(2024, 1, 15),
            )

    def test_fifo_unknown_symbol(self, tracker_for_sale):
        """Test selling unknown symbol."""
        with pytest.raises(ValueError, match="No lots found"):
            tracker_for_sale.sell_fifo(
                symbol="UNKNOWN",
                quantity=10,
                price=Decimal("100.00"),
                date=date(2024, 1, 15),
            )


class TestGrandfathering:
    """Test grandfathering rules for pre-2018 purchases."""

    @pytest.fixture
    def pre_2018_tracker(self):
        """Create tracker with pre-2018 lots."""
        tracker = TaxLotTracker()
        # Pre-grandfathering purchase
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("500.00"),  # Purchased at Rs 500
            date=date(2015, 6, 15),
            fmv_jan_2018=Decimal("900.00"),  # FMV on Jan 31, 2018
        )
        return tracker

    def test_grandfathering_cost_basis(self, pre_2018_tracker):
        """Test grandfathered cost basis calculation."""
        result = pre_2018_tracker.sell_fifo(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2500.00"),  # Current price
            date=date(2024, 1, 15),
        )

        # Grandfathered cost = max(purchase_price, min(FMV, sale_price))
        # = max(500, min(900, 2500)) = max(500, 900) = 900
        # Gain = 100 * (2500 - 900) = 160000
        expected_gain = 100 * (2500 - 900)
        assert float(result.total_gain) == expected_gain

    def test_grandfathering_loss_scenario(self):
        """Test grandfathering when sale price < FMV."""
        tracker = TaxLotTracker()
        tracker.add_purchase(
            symbol="TCS",
            quantity=50,
            price=Decimal("400.00"),
            date=date(2016, 3, 10),
            fmv_jan_2018=Decimal("3000.00"),  # FMV higher than purchase
        )

        result = tracker.sell_fifo(
            symbol="TCS",
            quantity=50,
            price=Decimal("2800.00"),  # Sale price < FMV
            date=date(2024, 1, 15),
        )

        # Grandfathered cost = max(400, min(3000, 2800)) = max(400, 2800) = 2800
        # Gain = 50 * (2800 - 2800) = 0 (no gain, no loss)
        # This is correct per grandfathering rules
        assert float(result.total_gain) == 0


class TestCorporateActions:
    """Test corporate action handling (bonus, split, etc.)."""

    @pytest.fixture
    def tracker(self):
        """Create tracker for corporate action tests."""
        tracker = TaxLotTracker()
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2000.00"),
            date=date(2023, 1, 15),
        )
        return tracker

    def test_add_bonus_shares(self, tracker):
        """Test adding bonus shares."""
        parent_lots = tracker.get_lots_by_symbol("RELIANCE")
        parent_lot_id = parent_lots[0].id

        bonus_lot_id = tracker.add_bonus_shares(
            symbol="RELIANCE",
            quantity=20,  # 1:5 bonus
            date=date(2023, 9, 1),
            parent_lot_id=parent_lot_id,
        )

        bonus_lot = tracker.get_lot(bonus_lot_id)
        assert bonus_lot.source == LotSource.BONUS
        assert bonus_lot.purchase_price == Decimal("0.00")
        assert bonus_lot.quantity == 20

    def test_stock_split(self, tracker):
        """Test stock split adjustment."""
        tracker.apply_stock_split(
            symbol="RELIANCE",
            split_ratio=2,  # 2:1 split
            date=date(2023, 8, 1),
        )

        total_qty = tracker.get_total_quantity("RELIANCE")
        assert total_qty == 200  # 100 * 2

        # Price should be halved
        avg_cost = tracker.get_average_cost("RELIANCE")
        assert float(avg_cost) == pytest.approx(1000.00, rel=0.01)


class TestTaxReporting:
    """Test tax reporting functionality."""

    @pytest.fixture
    def tracker_with_sales(self):
        """Create tracker with completed sales."""
        tracker = TaxLotTracker()

        # Add and sell some lots
        tracker.add_purchase(
            symbol="RELIANCE",
            quantity=100,
            price=Decimal("2000.00"),
            date=date(2022, 1, 15),
        )
        tracker.sell_fifo(
            symbol="RELIANCE",
            quantity=50,
            price=Decimal("2500.00"),
            date=date(2024, 1, 20),
        )

        tracker.add_purchase(
            symbol="TCS",
            quantity=30,
            price=Decimal("3500.00"),
            date=date(2023, 6, 1),
        )
        tracker.sell_fifo(
            symbol="TCS",
            quantity=30,
            price=Decimal("3200.00"),  # Loss
            date=date(2024, 2, 15),
        )

        return tracker

    def test_get_realized_gains(self, tracker_with_sales):
        """Test realized gains summary."""
        summary = tracker_with_sales.get_realized_gains(
            start_date=date(2024, 1, 1),
            end_date=date(2024, 3, 31),
        )

        assert "ltcg" in summary
        assert "stcg" in summary
        assert summary["ltcg"] > 0  # RELIANCE gain
        assert summary["stcg"] < 0  # TCS loss

    def test_get_unrealized_gains(self, tracker_with_sales):
        """Test unrealized gains calculation."""
        current_prices = {
            "RELIANCE": Decimal("2800.00"),
        }

        unrealized = tracker_with_sales.get_unrealized_gains(
            current_prices=current_prices,
            as_of=date(2024, 3, 15),
        )

        # 50 remaining RELIANCE shares
        # Unrealized = 50 * (2800 - 2000) = 40000
        assert unrealized["RELIANCE"]["gain"] == 40000
