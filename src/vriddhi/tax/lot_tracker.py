"""
Tax Lot Tracking System.

Tracks individual purchase lots for accurate capital gains calculations.
Each purchase is recorded as a separate tax lot with full cost basis tracking.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from uuid import UUID, uuid4

import structlog

logger = structlog.get_logger(__name__)


class LotSource(str, Enum):
    """Source of tax lot creation."""

    PURCHASE = "purchase"
    BONUS = "bonus"
    RIGHTS = "rights"
    SPLIT = "split"
    MERGER = "merger"
    TRANSFER_IN = "transfer_in"
    GIFT = "gift"


class LotStatus(str, Enum):
    """Status of tax lot."""

    OPEN = "open"
    PARTIALLY_SOLD = "partially_sold"
    CLOSED = "closed"


@dataclass
class TaxLot:
    """
    Individual tax lot representing a single purchase.

    Each lot tracks:
    - Original purchase details
    - Remaining quantity after partial sales
    - Full cost basis including transaction costs
    - Grandfathering FMV for pre-2018 purchases
    """

    id: UUID = field(default_factory=uuid4)
    portfolio_id: UUID = field(default_factory=uuid4)
    security_id: UUID = field(default_factory=uuid4)
    symbol: str = ""

    # Purchase details
    purchase_date: date = field(default_factory=date.today)
    purchase_price: Decimal = Decimal("0")
    original_quantity: Decimal = Decimal("0")
    remaining_quantity: Decimal = Decimal("0")

    # Cost basis (includes all transaction costs)
    cost_basis: Decimal = Decimal("0")  # Total cost for original quantity
    cost_per_unit: Decimal = Decimal("0")  # Cost basis / quantity

    # Transaction costs breakdown
    brokerage: Decimal = Decimal("0")
    stt: Decimal = Decimal("0")
    stamp_duty: Decimal = Decimal("0")
    other_charges: Decimal = Decimal("0")

    # For grandfathering (equity purchased before Jan 31, 2018)
    fmv_grandfathering: Decimal | None = None  # FMV on Jan 31, 2018

    # Source tracking
    source: LotSource = LotSource.PURCHASE
    source_trade_id: UUID | None = None
    source_corporate_action_id: UUID | None = None

    # Status
    status: LotStatus = LotStatus.OPEN
    closed_date: date | None = None

    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    notes: str = ""

    def __post_init__(self):
        """Validate and compute derived fields."""
        if self.remaining_quantity == Decimal("0"):
            self.remaining_quantity = self.original_quantity

        if self.cost_per_unit == Decimal("0") and self.original_quantity > 0:
            self.cost_per_unit = self.cost_basis / self.original_quantity

    def holding_period_days(self, as_of: date | None = None) -> int:
        """
        Calculate holding period in days.

        Args:
            as_of: Date to calculate holding period as of (default: today)

        Returns:
            Number of days held
        """
        if as_of is None:
            as_of = date.today()
        return (as_of - self.purchase_date).days

    def holding_period_months(self, as_of: date | None = None) -> int:
        """
        Calculate completed calendar months held.

        Args:
            as_of: Date to calculate as of

        Returns:
            Number of whole months held
        """
        from vriddhi.tax import rules

        return rules.holding_period_months(self.purchase_date, as_of or date.today())

    def is_ltcg_eligible(
        self,
        as_of: date | None = None,
        holding_period_months: int = 12,
    ) -> bool:
        """
        Check if lot qualifies for LTCG treatment.

        Args:
            as_of: Date to check eligibility
            holding_period_months: Required holding period (12 for equity)

        Returns:
            True if LTCG eligible
        """
        if as_of is None:
            as_of = date.today()

        # Use exact month calculation
        from dateutil.relativedelta import relativedelta

        threshold_date = self.purchase_date + relativedelta(months=holding_period_months)
        return as_of >= threshold_date

    def days_to_ltcg(
        self,
        as_of: date | None = None,
        holding_period_months: int = 12,
    ) -> int | None:
        """
        Calculate days until LTCG eligibility.

        Returns:
            Days until LTCG eligible, or None if already eligible
        """
        if self.is_ltcg_eligible(as_of, holding_period_months):
            return None

        if as_of is None:
            as_of = date.today()

        from dateutil.relativedelta import relativedelta

        threshold_date = self.purchase_date + relativedelta(months=holding_period_months)
        return (threshold_date - as_of).days

    def unrealized_gain(self, current_price: Decimal) -> Decimal:
        """
        Calculate unrealized gain/loss.

        Args:
            current_price: Current market price per unit

        Returns:
            Unrealized gain (positive) or loss (negative)
        """
        current_value = self.remaining_quantity * current_price
        cost_of_remaining = self.remaining_quantity * self.cost_per_unit
        return current_value - cost_of_remaining

    def unrealized_gain_pct(self, current_price: Decimal) -> Decimal:
        """
        Calculate unrealized gain/loss as percentage.

        Returns:
            Percentage gain/loss
        """
        cost_of_remaining = self.remaining_quantity * self.cost_per_unit
        if cost_of_remaining == 0:
            return Decimal("0")

        gain = self.unrealized_gain(current_price)
        return (gain / cost_of_remaining * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def effective_cost_per_unit(self, sale_price: Decimal | None = None) -> Decimal:
        """
        Get effective cost per unit considering grandfathering.

        For pre-Jan 31, 2018 purchases, cost is:
        max(actual_cost, FMV_jan31_2018) but capped at sale_price

        Args:
            sale_price: Sale price (needed for capping)

        Returns:
            Effective cost per unit for gain calculation
        """
        if self.fmv_grandfathering is None:
            return self.cost_per_unit

        # Grandfathering: cost = max(actual, FMV)
        grandfathered_cost = max(self.cost_per_unit, self.fmv_grandfathering)

        # But capped at sale price to prevent artificial losses
        if sale_price is not None and grandfathered_cost > sale_price:
            grandfathered_cost = sale_price

        return grandfathered_cost

    def sell(self, quantity: Decimal, sale_date: date) -> Decimal:
        """
        Process a sale from this lot.

        Args:
            quantity: Quantity to sell
            sale_date: Date of sale

        Returns:
            Actual quantity sold (may be less if insufficient)

        Raises:
            ValueError: If quantity exceeds remaining
        """
        if quantity > self.remaining_quantity:
            raise ValueError(
                f"Cannot sell {quantity} from lot with {self.remaining_quantity} remaining"
            )

        self.remaining_quantity -= quantity
        self.updated_at = datetime.utcnow()

        if self.remaining_quantity == Decimal("0"):
            self.status = LotStatus.CLOSED
            self.closed_date = sale_date
        else:
            self.status = LotStatus.PARTIALLY_SOLD

        logger.debug(
            "lot_sold",
            lot_id=str(self.id),
            quantity_sold=float(quantity),
            remaining=float(self.remaining_quantity),
        )

        return quantity

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": str(self.id),
            "portfolio_id": str(self.portfolio_id),
            "security_id": str(self.security_id),
            "symbol": self.symbol,
            "purchase_date": self.purchase_date.isoformat(),
            "purchase_price": str(self.purchase_price),
            "original_quantity": str(self.original_quantity),
            "remaining_quantity": str(self.remaining_quantity),
            "cost_basis": str(self.cost_basis),
            "cost_per_unit": str(self.cost_per_unit),
            "fmv_grandfathering": str(self.fmv_grandfathering) if self.fmv_grandfathering else None,
            "source": self.source.value,
            "status": self.status.value,
            "holding_period_days": self.holding_period_days(),
            "is_ltcg_eligible": self.is_ltcg_eligible(),
        }


@dataclass
class TaxEvent:
    """
    Tax event from a sale.

    Records the gain/loss realized from selling part or all of a lot.
    """

    id: UUID = field(default_factory=uuid4)
    lot_id: UUID = field(default_factory=uuid4)
    trade_id: UUID = field(default_factory=uuid4)

    # Security identity. Required for Schedule CG, which is reported
    # scrip-wise: an event that cannot name its security cannot be filed.
    security_id: UUID | None = None
    symbol: str = ""
    isin: str | None = None
    security_type: str = "equity"

    # Sale details
    sale_date: date = field(default_factory=date.today)
    quantity_sold: Decimal = Decimal("0")
    sale_price: Decimal = Decimal("0")
    sale_proceeds: Decimal = Decimal("0")  # After transaction costs
    expenses: Decimal = Decimal("0")  # Brokerage, STT etc. on the sale

    # Cost basis
    acquisition_date: date | None = None
    cost_basis_used: Decimal = Decimal("0")  # Cost basis for sold quantity
    effective_cost_per_unit: Decimal = Decimal("0")  # After grandfathering
    indexed_cost: Decimal | None = None

    # Gain/Loss
    gain_loss: Decimal = Decimal("0")
    is_gain: bool = True

    # Tax classification
    tax_type: str = "stcg"  # stcg, ltcg, debt_gain
    holding_period_days: int = 0

    # Grandfathering applied
    grandfathering_applied: bool = False
    grandfathering_benefit: Decimal = Decimal("0")  # Tax saved due to grandfathering
    jan_31_2018_fmv: Decimal | None = None

    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def is_ltcg(self) -> bool:
        """Whether this event is a long-term gain."""
        return self.tax_type.startswith("ltcg")

    @property
    def effective_acquisition_date(self) -> date:
        """
        Acquisition date, derived from the holding period when not recorded.

        Older events predate the explicit field; deriving keeps historical
        reports filable rather than failing outright.
        """
        if self.acquisition_date is not None:
            return self.acquisition_date
        return self.sale_date - timedelta(days=self.holding_period_days)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "lot_id": str(self.lot_id),
            "trade_id": str(self.trade_id),
            "sale_date": self.sale_date.isoformat(),
            "quantity_sold": str(self.quantity_sold),
            "sale_price": str(self.sale_price),
            "sale_proceeds": str(self.sale_proceeds),
            "cost_basis_used": str(self.cost_basis_used),
            "gain_loss": str(self.gain_loss),
            "is_gain": self.is_gain,
            "tax_type": self.tax_type,
            "holding_period_days": self.holding_period_days,
            "grandfathering_applied": self.grandfathering_applied,
        }


class TaxLotTracker:
    """
    Manages tax lots for a portfolio.

    Provides methods to:
    - Add new purchase lots
    - Process sales using FIFO
    - Handle corporate actions (splits, bonuses, mergers)
    - Query unrealized gains/losses
    """

    def __init__(self, portfolio_id: UUID):
        """
        Initialize tracker for a portfolio.

        Args:
            portfolio_id: Portfolio UUID
        """
        self.portfolio_id = portfolio_id
        self._lots: dict[UUID, TaxLot] = {}
        self._events: list[TaxEvent] = []

    @property
    def lots(self) -> list[TaxLot]:
        """Get all lots."""
        return list(self._lots.values())

    @property
    def open_lots(self) -> list[TaxLot]:
        """Get only open (not fully sold) lots."""
        return [lot for lot in self._lots.values() if lot.status != LotStatus.CLOSED]

    @property
    def events(self) -> list[TaxEvent]:
        """Get all tax events."""
        return self._events.copy()

    def add_lot(self, lot: TaxLot) -> TaxLot:
        """
        Add a new tax lot.

        Args:
            lot: TaxLot to add

        Returns:
            Added lot with generated ID
        """
        lot.portfolio_id = self.portfolio_id

        if lot.id in self._lots:
            raise ValueError(f"Lot with ID {lot.id} already exists")

        self._lots[lot.id] = lot

        logger.info(
            "lot_added",
            lot_id=str(lot.id),
            symbol=lot.symbol,
            quantity=float(lot.original_quantity),
            cost_per_unit=float(lot.cost_per_unit),
        )

        return lot

    def create_lot_from_purchase(
        self,
        security_id: UUID,
        symbol: str,
        purchase_date: date,
        quantity: Decimal,
        price: Decimal,
        brokerage: Decimal = Decimal("0"),
        stt: Decimal = Decimal("0"),
        stamp_duty: Decimal = Decimal("0"),
        other_charges: Decimal = Decimal("0"),
        trade_id: UUID | None = None,
        fmv_grandfathering: Decimal | None = None,
    ) -> TaxLot:
        """
        Create and add a lot from a purchase.

        Args:
            security_id: Security UUID
            symbol: Stock symbol
            purchase_date: Date of purchase
            quantity: Quantity purchased
            price: Purchase price per unit
            brokerage: Brokerage fees
            stt: Securities Transaction Tax
            stamp_duty: Stamp duty
            other_charges: Other transaction charges
            trade_id: Associated trade ID
            fmv_grandfathering: FMV on Jan 31, 2018 (for pre-2018 purchases)

        Returns:
            Created TaxLot
        """
        # Calculate total cost basis
        trade_value = quantity * price
        total_charges = brokerage + stt + stamp_duty + other_charges
        cost_basis = trade_value + total_charges
        cost_per_unit = cost_basis / quantity if quantity > 0 else Decimal("0")

        lot = TaxLot(
            portfolio_id=self.portfolio_id,
            security_id=security_id,
            symbol=symbol,
            purchase_date=purchase_date,
            purchase_price=price,
            original_quantity=quantity,
            remaining_quantity=quantity,
            cost_basis=cost_basis,
            cost_per_unit=cost_per_unit,
            brokerage=brokerage,
            stt=stt,
            stamp_duty=stamp_duty,
            other_charges=other_charges,
            source=LotSource.PURCHASE,
            source_trade_id=trade_id,
            fmv_grandfathering=fmv_grandfathering,
        )

        return self.add_lot(lot)

    def get_lots_for_security(
        self,
        security_id: UUID,
        only_open: bool = True,
    ) -> list[TaxLot]:
        """
        Get all lots for a security.

        Args:
            security_id: Security UUID
            only_open: Only return open lots

        Returns:
            List of lots sorted by purchase date (FIFO order)
        """
        lots = [lot for lot in self._lots.values() if lot.security_id == security_id]

        if only_open:
            lots = [lot for lot in lots if lot.status != LotStatus.CLOSED]

        # Sort by purchase date for FIFO
        lots.sort(key=lambda x: (x.purchase_date, x.created_at))

        return lots

    def get_total_quantity(self, security_id: UUID) -> Decimal:
        """Get total remaining quantity for a security."""
        lots = self.get_lots_for_security(security_id, only_open=True)
        return sum(lot.remaining_quantity for lot in lots)

    def get_average_cost(self, security_id: UUID) -> Decimal:
        """Get weighted average cost for a security."""
        lots = self.get_lots_for_security(security_id, only_open=True)

        if not lots:
            return Decimal("0")

        total_cost = sum(lot.remaining_quantity * lot.cost_per_unit for lot in lots)
        total_quantity = sum(lot.remaining_quantity for lot in lots)

        if total_quantity == 0:
            return Decimal("0")

        return (total_cost / total_quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    def get_unrealized_gains(
        self,
        security_id: UUID,
        current_price: Decimal,
    ) -> dict[str, Decimal]:
        """
        Get unrealized gains breakdown for a security.

        Returns:
            Dict with stcg_gains, stcg_losses, ltcg_gains, ltcg_losses
        """
        lots = self.get_lots_for_security(security_id, only_open=True)

        result = {
            "stcg_gains": Decimal("0"),
            "stcg_losses": Decimal("0"),
            "ltcg_gains": Decimal("0"),
            "ltcg_losses": Decimal("0"),
            "total_unrealized": Decimal("0"),
        }

        for lot in lots:
            gain = lot.unrealized_gain(current_price)
            is_ltcg = lot.is_ltcg_eligible()

            if gain >= 0:
                if is_ltcg:
                    result["ltcg_gains"] += gain
                else:
                    result["stcg_gains"] += gain
            else:
                if is_ltcg:
                    result["ltcg_losses"] += abs(gain)
                else:
                    result["stcg_losses"] += abs(gain)

            result["total_unrealized"] += gain

        return result

    def process_bonus(
        self,
        security_id: UUID,
        symbol: str,
        ex_date: date,
        bonus_ratio_new: int,
        bonus_ratio_old: int,
        corporate_action_id: UUID | None = None,
    ) -> list[TaxLot]:
        """
        Process a bonus issue.

        Creates new lots for bonus shares with zero cost basis.
        Holding period for bonus starts from ex-date.

        Args:
            security_id: Security UUID
            symbol: Stock symbol
            ex_date: Ex-date of bonus
            bonus_ratio_new: New shares issued (e.g., 1 for 1:2)
            bonus_ratio_old: Per old shares (e.g., 2 for 1:2)
            corporate_action_id: Corporate action UUID

        Returns:
            List of newly created bonus lots
        """
        # Get lots held before ex-date
        lots = self.get_lots_for_security(security_id, only_open=True)
        eligible_lots = [lot for lot in lots if lot.purchase_date < ex_date]

        new_lots = []

        for lot in eligible_lots:
            # Calculate bonus shares
            bonus_quantity = (lot.remaining_quantity * bonus_ratio_new / bonus_ratio_old).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )

            if bonus_quantity > 0:
                bonus_lot = TaxLot(
                    portfolio_id=self.portfolio_id,
                    security_id=security_id,
                    symbol=symbol,
                    purchase_date=ex_date,  # Holding period starts from ex-date
                    purchase_price=Decimal("0"),
                    original_quantity=bonus_quantity,
                    remaining_quantity=bonus_quantity,
                    cost_basis=Decimal("0"),  # Zero cost for bonus
                    cost_per_unit=Decimal("0"),
                    source=LotSource.BONUS,
                    source_corporate_action_id=corporate_action_id,
                    notes=f"Bonus from lot {lot.id}, ratio {bonus_ratio_new}:{bonus_ratio_old}",
                )

                self.add_lot(bonus_lot)
                new_lots.append(bonus_lot)

        logger.info(
            "bonus_processed",
            security_id=str(security_id),
            ratio=f"{bonus_ratio_new}:{bonus_ratio_old}",
            lots_created=len(new_lots),
        )

        return new_lots

    def process_split(
        self,
        security_id: UUID,
        ex_date: date,
        split_ratio_new: int,
        split_ratio_old: int,
        corporate_action_id: UUID | None = None,
    ) -> None:
        """
        Process a stock split.

        Adjusts quantity and cost per unit for existing lots.
        Holding period is preserved.

        Args:
            security_id: Security UUID
            ex_date: Ex-date of split
            split_ratio_new: New shares (e.g., 5 for 5:1)
            split_ratio_old: Old shares (e.g., 1 for 5:1)
            corporate_action_id: Corporate action UUID
        """
        lots = self.get_lots_for_security(security_id, only_open=True)
        eligible_lots = [lot for lot in lots if lot.purchase_date < ex_date]

        split_factor = Decimal(str(split_ratio_new)) / Decimal(str(split_ratio_old))

        for lot in eligible_lots:
            # Adjust quantity (multiply)
            old_quantity = lot.remaining_quantity
            lot.original_quantity = (lot.original_quantity * split_factor).quantize(Decimal("1"))
            lot.remaining_quantity = (lot.remaining_quantity * split_factor).quantize(Decimal("1"))

            # Adjust cost per unit (divide) - total cost basis stays same
            lot.cost_per_unit = lot.cost_basis / lot.original_quantity
            lot.purchase_price = lot.purchase_price / split_factor

            # Adjust FMV grandfathering if applicable
            if lot.fmv_grandfathering is not None:
                lot.fmv_grandfathering = lot.fmv_grandfathering / split_factor

            lot.updated_at = datetime.utcnow()
            lot.notes += f" Split {split_ratio_new}:{split_ratio_old} on {ex_date}."

            logger.debug(
                "lot_split_adjusted",
                lot_id=str(lot.id),
                old_quantity=float(old_quantity),
                new_quantity=float(lot.remaining_quantity),
            )

        logger.info(
            "split_processed",
            security_id=str(security_id),
            ratio=f"{split_ratio_new}:{split_ratio_old}",
            lots_adjusted=len(eligible_lots),
        )

    def record_tax_event(self, event: TaxEvent) -> None:
        """Record a tax event from a sale."""
        self._events.append(event)

    def get_events_for_period(
        self,
        start_date: date,
        end_date: date,
    ) -> list[TaxEvent]:
        """Get tax events within a date range."""
        return [event for event in self._events if start_date <= event.sale_date <= end_date]

    def get_realized_gains_summary(
        self,
        financial_year_start: date,
        financial_year_end: date,
    ) -> dict[str, Decimal]:
        """
        Get realized gains summary for a financial year.

        Returns:
            Dict with stcg_gains, stcg_losses, ltcg_gains, ltcg_losses
        """
        events = self.get_events_for_period(financial_year_start, financial_year_end)

        result = {
            "stcg_gains": Decimal("0"),
            "stcg_losses": Decimal("0"),
            "ltcg_gains": Decimal("0"),
            "ltcg_losses": Decimal("0"),
            "stcg_net": Decimal("0"),
            "ltcg_net": Decimal("0"),
            "total_realized": Decimal("0"),
        }

        for event in events:
            if event.tax_type == "stcg":
                if event.is_gain:
                    result["stcg_gains"] += event.gain_loss
                else:
                    result["stcg_losses"] += abs(event.gain_loss)
            elif event.tax_type == "ltcg":
                if event.is_gain:
                    result["ltcg_gains"] += event.gain_loss
                else:
                    result["ltcg_losses"] += abs(event.gain_loss)

        result["stcg_net"] = result["stcg_gains"] - result["stcg_losses"]
        result["ltcg_net"] = result["ltcg_gains"] - result["ltcg_losses"]
        result["total_realized"] = result["stcg_net"] + result["ltcg_net"]

        return result
