"""
Unit tests for Tax Lot Tracker module.

Tests the tax lot tracking, FIFO matching, and capital gains
calculation functionality for Indian equity taxation.
"""

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from tensor_portfolio.tax.fifo import FIFOEngine
from tensor_portfolio.tax.lot_tracker import LotSource, LotStatus, TaxEvent, TaxLot, TaxLotTracker


class TestTaxLot:
    """Test TaxLot dataclass."""

    def test_create_purchase_lot(self):
        """Test creating a purchase tax lot."""
        lot = TaxLot(
            id=uuid4(),
            symbol="RELIANCE",
            original_quantity=Decimal("100"),
            purchase_price=Decimal("2400.00"),
            purchase_date=date(2023, 1, 15),
            cost_basis=Decimal("240000"),
            cost_per_unit=Decimal("2400"),
            source=LotSource.PURCHASE,
        )

        assert lot.symbol == "RELIANCE"
        assert lot.original_quantity == Decimal("100")
        assert lot.purchase_price == Decimal("2400.00")
        assert lot.source == LotSource.PURCHASE
        assert lot.status == LotStatus.OPEN

    def test_lot_cost_basis(self):
        """Test cost basis calculation."""
        # Total cost = quantity * price + all charges
        quantity = Decimal("50")
        price = Decimal("3200.00")
        brokerage = Decimal("80.00")
        stt = Decimal("16.00")
        stamp_duty = Decimal("2.40")
        total_cost = quantity * price + brokerage + stt + stamp_duty
        cost_per_unit = total_cost / quantity

        lot = TaxLot(
            id=uuid4(),
            symbol="TCS",
            original_quantity=quantity,
            purchase_price=price,
            purchase_date=date(2023, 6, 1),
            cost_basis=total_cost,
            cost_per_unit=cost_per_unit,
            brokerage=brokerage,
            stt=stt,
            stamp_duty=stamp_duty,
        )

        assert lot.cost_basis == total_cost
        assert lot.brokerage == Decimal("80.00")
        assert lot.stt == Decimal("16.00")

    def test_lot_holding_days(self):
        """Test holding period calculation."""
        purchase_date = date(2023, 1, 1)
        lot = TaxLot(
            id=uuid4(),
            symbol="INFY",
            original_quantity=Decimal("30"),
            purchase_price=Decimal("1500.00"),
            purchase_date=purchase_date,
            cost_basis=Decimal("45000"),
            cost_per_unit=Decimal("1500"),
        )

        # Calculate expected holding days
        as_of = date(2024, 1, 1)
        expected_days = (as_of - purchase_date).days

        assert lot.holding_period_days(as_of) == expected_days

    def test_lot_is_ltcg_eligible(self):
        """Test LTCG eligibility (12+ months holding)."""
        # LTCG eligible lot (>12 months)
        ltcg_lot = TaxLot(
            id=uuid4(),
            symbol="HDFC",
            original_quantity=Decimal("100"),
            purchase_price=Decimal("1500.00"),
            purchase_date=date(2022, 1, 1),
            cost_basis=Decimal("150000"),
            cost_per_unit=Decimal("1500"),
        )
        assert ltcg_lot.is_ltcg_eligible(as_of=date(2024, 1, 1)) is True

        # STCG lot (<12 months)
        stcg_lot = TaxLot(
            id=uuid4(),
            symbol="HDFC",
            original_quantity=Decimal("100"),
            purchase_price=Decimal("1500.00"),
            purchase_date=date(2023, 8, 1),
            cost_basis=Decimal("150000"),
            cost_per_unit=Decimal("1500"),
        )
        assert stcg_lot.is_ltcg_eligible(as_of=date(2024, 1, 1)) is False

    def test_lot_bonus_share(self):
        """Test bonus share lot creation."""
        lot = TaxLot(
            id=uuid4(),
            symbol="RELIANCE",
            original_quantity=Decimal("50"),
            purchase_price=Decimal("0.00"),  # Bonus shares have zero cost
            purchase_date=date(2023, 9, 15),
            cost_basis=Decimal("0"),
            cost_per_unit=Decimal("0"),
            source=LotSource.BONUS,
        )

        assert lot.source == LotSource.BONUS
        assert lot.purchase_price == Decimal("0.00")
        assert lot.cost_basis == Decimal("0")

    def test_unrealized_gain(self):
        """Test unrealized gain calculation."""
        lot = TaxLot(
            id=uuid4(),
            symbol="RELIANCE",
            original_quantity=Decimal("100"),
            remaining_quantity=Decimal("100"),
            purchase_price=Decimal("2000.00"),
            purchase_date=date(2023, 1, 1),
            cost_basis=Decimal("200000"),
            cost_per_unit=Decimal("2000"),
        )

        current_price = Decimal("2500")
        gain = lot.unrealized_gain(current_price)

        # Expected: 100 * (2500 - 2000) = 50000
        assert gain == Decimal("50000")


class TestTaxLotTracker:
    """Test TaxLotTracker class."""

    @pytest.fixture
    def portfolio_id(self):
        """Create a portfolio UUID."""
        return uuid4()

    @pytest.fixture
    def security_id(self):
        """Create a security UUID."""
        return uuid4()

    @pytest.fixture
    def tracker(self, portfolio_id):
        """Create a fresh tax lot tracker."""
        return TaxLotTracker(portfolio_id=portfolio_id)

    @pytest.fixture
    def tracker_with_lots(self, tracker, security_id):
        """Create tracker with some existing lots."""
        tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="RELIANCE",
            purchase_date=date(2022, 3, 15),
            quantity=Decimal("100"),
            price=Decimal("2400.00"),
        )
        tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="RELIANCE",
            purchase_date=date(2023, 6, 20),
            quantity=Decimal("50"),
            price=Decimal("2500.00"),
        )
        return tracker, security_id

    def test_create_lot_from_purchase(self, tracker, security_id):
        """Test adding a purchase lot."""
        lot = tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="INFY",
            purchase_date=date(2023, 5, 1),
            quantity=Decimal("100"),
            price=Decimal("1500.00"),
        )

        assert lot is not None
        assert lot.symbol == "INFY"
        assert lot.original_quantity == Decimal("100")

    def test_create_lot_with_costs(self, tracker, security_id):
        """Test adding purchase with transaction costs."""
        lot = tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="HDFC",
            purchase_date=date(2023, 7, 1),
            quantity=Decimal("100"),
            price=Decimal("1600.00"),
            brokerage=Decimal("40.00"),
            stt=Decimal("16.00"),
            stamp_duty=Decimal("2.40"),
        )

        assert lot.brokerage == Decimal("40.00")
        assert lot.stt == Decimal("16.00")
        # Cost basis should include all charges
        expected_cost = (
            Decimal("100") * Decimal("1600") + Decimal("40") + Decimal("16") + Decimal("2.40")
        )
        assert lot.cost_basis == expected_cost

    def test_get_lots_for_security(self, tracker_with_lots):
        """Test retrieving lots by security."""
        tracker, security_id = tracker_with_lots
        reliance_lots = tracker.get_lots_for_security(security_id)
        assert len(reliance_lots) == 2

    def test_get_total_quantity(self, tracker_with_lots):
        """Test total quantity calculation."""
        tracker, security_id = tracker_with_lots
        reliance_qty = tracker.get_total_quantity(security_id)
        assert reliance_qty == Decimal("150")  # 100 + 50

    def test_get_average_cost(self, tracker_with_lots):
        """Test average cost calculation."""
        tracker, security_id = tracker_with_lots
        # Reliance: (100 * 2400 + 50 * 2500) / 150 = 2433.33
        avg_cost = tracker.get_average_cost(security_id)
        expected = (100 * 2400 + 50 * 2500) / 150
        assert float(avg_cost) == pytest.approx(expected, rel=0.01)


class TestFIFOEngine:
    """Test FIFO sale matching."""

    @pytest.fixture
    def portfolio_id(self):
        return uuid4()

    @pytest.fixture
    def security_id(self):
        return uuid4()

    @pytest.fixture
    def lots_for_sale(self, portfolio_id, security_id):
        """Create lots ready for sale."""
        lots = []

        # Oldest lot - LTCG eligible
        lots.append(
            TaxLot(
                id=uuid4(),
                portfolio_id=portfolio_id,
                security_id=security_id,
                symbol="RELIANCE",
                original_quantity=Decimal("100"),
                remaining_quantity=Decimal("100"),
                purchase_price=Decimal("2000.00"),
                purchase_date=date(2022, 1, 15),
                cost_basis=Decimal("200000"),
                cost_per_unit=Decimal("2000"),
            )
        )

        # Middle lot
        lots.append(
            TaxLot(
                id=uuid4(),
                portfolio_id=portfolio_id,
                security_id=security_id,
                symbol="RELIANCE",
                original_quantity=Decimal("50"),
                remaining_quantity=Decimal("50"),
                purchase_price=Decimal("2400.00"),
                purchase_date=date(2023, 3, 20),
                cost_basis=Decimal("120000"),
                cost_per_unit=Decimal("2400"),
            )
        )

        # Newest lot
        lots.append(
            TaxLot(
                id=uuid4(),
                portfolio_id=portfolio_id,
                security_id=security_id,
                symbol="RELIANCE",
                original_quantity=Decimal("75"),
                remaining_quantity=Decimal("75"),
                purchase_price=Decimal("2800.00"),
                purchase_date=date(2023, 9, 10),
                cost_basis=Decimal("210000"),
                cost_per_unit=Decimal("2800"),
            )
        )

        return lots

    @pytest.fixture
    def engine(self):
        """Create FIFO engine."""
        return FIFOEngine(holding_period_months=12)

    def test_fifo_sale_single_lot(self, engine, lots_for_sale, security_id):
        """Test FIFO sale from single lot."""
        result = engine.process_sale(
            lots=lots_for_sale,
            quantity_to_sell=Decimal("50"),
            sale_date=date(2024, 1, 15),
            sale_price=Decimal("2900.00"),
            security_id=str(security_id),
            symbol="RELIANCE",
        )

        assert result.total_quantity_sold == Decimal("50")
        assert len(result.matches) == 1
        # Should match from oldest lot first
        assert result.matches[0].lot_purchase_date == date(2022, 1, 15)

    def test_fifo_sale_multiple_lots(self, engine, lots_for_sale, security_id):
        """Test FIFO sale spanning multiple lots."""
        result = engine.process_sale(
            lots=lots_for_sale,
            quantity_to_sell=Decimal("120"),  # More than first lot
            sale_date=date(2024, 1, 15),
            sale_price=Decimal("2900.00"),
            security_id=str(security_id),
            symbol="RELIANCE",
        )

        assert result.total_quantity_sold == Decimal("120")
        assert len(result.matches) == 2
        # First 100 from oldest, 20 from middle lot

    def test_fifo_sale_capital_gains(self, engine, lots_for_sale, security_id):
        """Test capital gains calculation from FIFO sale."""
        result = engine.process_sale(
            lots=lots_for_sale,
            quantity_to_sell=Decimal("100"),
            sale_date=date(2024, 1, 15),
            sale_price=Decimal("2900.00"),
            security_id=str(security_id),
            symbol="RELIANCE",
        )

        # Gain = 100 * (2900 - 2000) = 90000
        expected_gain = Decimal("100") * (Decimal("2900") - Decimal("2000"))
        assert result.total_gain_loss == expected_gain

    def test_fifo_sale_ltcg_stcg_split(self, engine, lots_for_sale, security_id):
        """Test LTCG/STCG classification in sale."""
        result = engine.process_sale(
            lots=lots_for_sale,
            quantity_to_sell=Decimal("120"),
            sale_date=date(2024, 1, 15),
            sale_price=Decimal("2900.00"),
            security_id=str(security_id),
            symbol="RELIANCE",
        )

        # First 100 should be LTCG (>12 months)
        # Next 20 should be STCG (<12 months)
        assert result.ltcg_amount > 0
        assert result.stcg_amount > 0

    def test_fifo_insufficient_quantity(self, engine, lots_for_sale, security_id):
        """Test selling more than available quantity."""
        with pytest.raises(ValueError, match="Insufficient"):
            engine.process_sale(
                lots=lots_for_sale,
                quantity_to_sell=Decimal("300"),  # More than total 225
                sale_date=date(2024, 1, 15),
                sale_price=Decimal("2900.00"),
                security_id=str(security_id),
                symbol="RELIANCE",
            )


class TestGrandfathering:
    """Test grandfathering rules for pre-2018 purchases."""

    @pytest.fixture
    def portfolio_id(self):
        return uuid4()

    @pytest.fixture
    def security_id(self):
        return uuid4()

    def test_grandfathering_cost_basis(self, portfolio_id, security_id):
        """Test grandfathered cost basis calculation."""
        lot = TaxLot(
            id=uuid4(),
            portfolio_id=portfolio_id,
            security_id=security_id,
            symbol="RELIANCE",
            original_quantity=Decimal("100"),
            remaining_quantity=Decimal("100"),
            purchase_price=Decimal("500.00"),  # Purchased at Rs 500
            purchase_date=date(2015, 6, 15),
            cost_basis=Decimal("50000"),
            cost_per_unit=Decimal("500"),
            fmv_grandfathering=Decimal("900.00"),  # FMV on Jan 31, 2018
        )

        # Effective cost should be max(purchase, FMV) = max(500, 900) = 900
        # But capped at sale price if lower
        effective_cost = lot.effective_cost_per_unit(Decimal("2500"))
        assert effective_cost == Decimal("900")

    def test_grandfathering_capped_at_sale_price(self, portfolio_id, security_id):
        """Test grandfathering when sale price < FMV."""
        lot = TaxLot(
            id=uuid4(),
            portfolio_id=portfolio_id,
            security_id=security_id,
            symbol="TCS",
            original_quantity=Decimal("50"),
            remaining_quantity=Decimal("50"),
            purchase_price=Decimal("400.00"),
            purchase_date=date(2016, 3, 10),
            cost_basis=Decimal("20000"),
            cost_per_unit=Decimal("400"),
            fmv_grandfathering=Decimal("3000.00"),  # FMV higher than sale price
        )

        # Sale price is lower than FMV, so cost is capped at sale price
        sale_price = Decimal("2800")
        effective_cost = lot.effective_cost_per_unit(sale_price)

        # Grandfathered cost = max(400, 3000) = 3000, but capped at 2800
        assert effective_cost == sale_price


class TestCorporateActions:
    """Test corporate action handling (bonus, split, etc.)."""

    @pytest.fixture
    def portfolio_id(self):
        return uuid4()

    @pytest.fixture
    def security_id(self):
        return uuid4()

    @pytest.fixture
    def tracker_with_holding(self, portfolio_id, security_id):
        """Create tracker with existing holding for corporate action tests."""
        tracker = TaxLotTracker(portfolio_id=portfolio_id)
        tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="RELIANCE",
            purchase_date=date(2023, 1, 15),
            quantity=Decimal("100"),
            price=Decimal("2000.00"),
        )
        return tracker, security_id

    def test_add_bonus_shares(self, tracker_with_holding):
        """Test adding bonus shares."""
        tracker, security_id = tracker_with_holding

        new_lots = tracker.process_bonus(
            security_id=security_id,
            symbol="RELIANCE",
            ex_date=date(2023, 9, 1),
            bonus_ratio_new=1,  # 1:5 bonus
            bonus_ratio_old=5,
        )

        assert len(new_lots) == 1
        bonus_lot = new_lots[0]
        assert bonus_lot.source == LotSource.BONUS
        assert bonus_lot.purchase_price == Decimal("0")
        assert bonus_lot.original_quantity == Decimal("20")  # 100 * 1/5

    def test_stock_split(self, tracker_with_holding):
        """Test stock split adjustment."""
        tracker, security_id = tracker_with_holding

        tracker.process_split(
            security_id=security_id,
            ex_date=date(2023, 8, 1),
            split_ratio_new=2,  # 2:1 split
            split_ratio_old=1,
        )

        total_qty = tracker.get_total_quantity(security_id)
        assert total_qty == Decimal("200")  # 100 * 2

        # Price should be halved
        avg_cost = tracker.get_average_cost(security_id)
        assert float(avg_cost) == pytest.approx(1000.00, rel=0.01)


class TestTaxReporting:
    """Test tax reporting functionality."""

    @pytest.fixture
    def portfolio_id(self):
        return uuid4()

    @pytest.fixture
    def security_id(self):
        return uuid4()

    def test_get_unrealized_gains(self, portfolio_id, security_id):
        """Test unrealized gains calculation."""
        tracker = TaxLotTracker(portfolio_id=portfolio_id)

        # Add a lot
        tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="RELIANCE",
            purchase_date=date(2023, 1, 15),
            quantity=Decimal("100"),
            price=Decimal("2000.00"),
        )

        unrealized = tracker.get_unrealized_gains(
            security_id=security_id,
            current_price=Decimal("2500"),
        )

        # Gain = 100 * (2500 - 2000) = 50000
        assert unrealized["total_unrealized"] == Decimal("50000")

    def test_realized_gains_summary(self, portfolio_id, security_id):
        """Test realized gains summary."""
        tracker = TaxLotTracker(portfolio_id=portfolio_id)

        # Add some tax events
        event1 = TaxEvent(
            sale_date=date(2024, 2, 15),
            quantity_sold=Decimal("50"),
            sale_price=Decimal("2500"),
            sale_proceeds=Decimal("125000"),
            cost_basis_used=Decimal("100000"),
            gain_loss=Decimal("25000"),
            is_gain=True,
            tax_type="ltcg",
            holding_period_days=400,
        )
        tracker.record_tax_event(event1)

        event2 = TaxEvent(
            sale_date=date(2024, 3, 10),
            quantity_sold=Decimal("30"),
            sale_price=Decimal("3200"),
            sale_proceeds=Decimal("96000"),
            cost_basis_used=Decimal("105000"),
            gain_loss=Decimal("-9000"),
            is_gain=False,
            tax_type="stcg",
            holding_period_days=180,
        )
        tracker.record_tax_event(event2)

        summary = tracker.get_realized_gains_summary(
            financial_year_start=date(2024, 4, 1),
            financial_year_end=date(2025, 3, 31),
        )

        # Events are outside the financial year (April 2024 - March 2025)
        # so they shouldn't be included
        assert summary["ltcg_gains"] == Decimal("0")
        assert summary["stcg_losses"] == Decimal("0")
