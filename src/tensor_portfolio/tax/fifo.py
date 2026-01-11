"""
FIFO (First-In-First-Out) Matching Engine for Tax Lot Sales.

Implements strict FIFO matching as required by Indian tax law for
computing capital gains on security sales.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from uuid import uuid4

import structlog

from tensor_portfolio.tax.lot_tracker import TaxLot, TaxEvent

logger = structlog.get_logger(__name__)


@dataclass
class FIFOMatch:
    """Result of matching a sale against a specific tax lot."""

    lot_id: str
    lot_purchase_date: date
    quantity_matched: Decimal
    cost_basis: Decimal
    cost_per_unit: Decimal
    sale_proceeds: Decimal
    sale_price_per_unit: Decimal
    gain_loss: Decimal
    holding_period_days: int
    is_ltcg: bool
    grandfathered_cost: Optional[Decimal] = None
    jan_31_2018_fmv: Optional[Decimal] = None

    @property
    def gain_loss_per_unit(self) -> Decimal:
        """Gain/loss per unit sold."""
        if self.quantity_matched == 0:
            return Decimal("0")
        return (self.gain_loss / self.quantity_matched).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "lot_id": self.lot_id,
            "lot_purchase_date": self.lot_purchase_date.isoformat(),
            "quantity_matched": str(self.quantity_matched),
            "cost_basis": str(self.cost_basis),
            "cost_per_unit": str(self.cost_per_unit),
            "sale_proceeds": str(self.sale_proceeds),
            "sale_price_per_unit": str(self.sale_price_per_unit),
            "gain_loss": str(self.gain_loss),
            "gain_loss_per_unit": str(self.gain_loss_per_unit),
            "holding_period_days": self.holding_period_days,
            "is_ltcg": self.is_ltcg,
            "grandfathered_cost": str(self.grandfathered_cost) if self.grandfathered_cost else None,
            "jan_31_2018_fmv": str(self.jan_31_2018_fmv) if self.jan_31_2018_fmv else None,
        }


@dataclass
class FIFOSaleResult:
    """Complete result of processing a sale through FIFO matching."""

    sale_id: str
    security_id: str
    symbol: str
    sale_date: date
    total_quantity_sold: Decimal
    total_sale_proceeds: Decimal
    sale_price_per_unit: Decimal
    matches: list[FIFOMatch] = field(default_factory=list)
    total_cost_basis: Decimal = Decimal("0")
    total_gain_loss: Decimal = Decimal("0")
    stcg_amount: Decimal = Decimal("0")
    ltcg_amount: Decimal = Decimal("0")
    stcg_quantity: Decimal = Decimal("0")
    ltcg_quantity: Decimal = Decimal("0")
    transaction_costs: Decimal = Decimal("0")
    tax_events: list[TaxEvent] = field(default_factory=list)

    def add_match(self, match: FIFOMatch) -> None:
        """Add a FIFO match and update totals."""
        self.matches.append(match)
        self.total_cost_basis += match.cost_basis
        self.total_gain_loss += match.gain_loss

        if match.is_ltcg:
            self.ltcg_amount += match.gain_loss
            self.ltcg_quantity += match.quantity_matched
        else:
            self.stcg_amount += match.gain_loss
            self.stcg_quantity += match.quantity_matched

    @property
    def average_cost_per_unit(self) -> Decimal:
        """Average cost basis per unit sold."""
        if self.total_quantity_sold == 0:
            return Decimal("0")
        return (self.total_cost_basis / self.total_quantity_sold).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @property
    def effective_gain_loss(self) -> Decimal:
        """Gain/loss after transaction costs."""
        return self.total_gain_loss - self.transaction_costs

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "sale_id": self.sale_id,
            "security_id": self.security_id,
            "symbol": self.symbol,
            "sale_date": self.sale_date.isoformat(),
            "total_quantity_sold": str(self.total_quantity_sold),
            "total_sale_proceeds": str(self.total_sale_proceeds),
            "sale_price_per_unit": str(self.sale_price_per_unit),
            "total_cost_basis": str(self.total_cost_basis),
            "total_gain_loss": str(self.total_gain_loss),
            "effective_gain_loss": str(self.effective_gain_loss),
            "stcg_amount": str(self.stcg_amount),
            "ltcg_amount": str(self.ltcg_amount),
            "stcg_quantity": str(self.stcg_quantity),
            "ltcg_quantity": str(self.ltcg_quantity),
            "transaction_costs": str(self.transaction_costs),
            "num_lots_matched": len(self.matches),
            "matches": [m.to_dict() for m in self.matches],
        }


class FIFOEngine:
    """
    FIFO matching engine for processing security sales.

    Implements First-In-First-Out matching as required by Indian tax law.
    When securities are sold, the oldest lots are matched first.
    """

    # LTCG holding period for equity (12 months)
    EQUITY_LTCG_HOLDING_MONTHS = 12
    # LTCG holding period for debt (36 months, pre-2023 rule)
    DEBT_LTCG_HOLDING_MONTHS = 36

    def __init__(self, holding_period_months: int = 12):
        """
        Initialize FIFO engine.

        Args:
            holding_period_months: Months required for LTCG classification
        """
        self.holding_period_months = holding_period_months
        self.logger = logger.bind(component="FIFOEngine")

    def process_sale(
        self,
        lots: list[TaxLot],
        quantity_to_sell: Decimal,
        sale_date: date,
        sale_price: Decimal,
        security_id: str,
        symbol: str,
        transaction_costs: Decimal = Decimal("0"),
    ) -> FIFOSaleResult:
        """
        Process a sale using FIFO matching.

        Args:
            lots: Available tax lots for the security (should be sorted by purchase date)
            quantity_to_sell: Number of units to sell
            sale_date: Date of sale
            sale_price: Price per unit at sale
            security_id: Security identifier
            symbol: Security symbol
            transaction_costs: Brokerage, STT, stamp duty, etc.

        Returns:
            FIFOSaleResult with all matches and tax calculations

        Raises:
            ValueError: If insufficient quantity available in lots
        """
        # Sort lots by purchase date (FIFO order)
        sorted_lots = sorted(lots, key=lambda x: (x.purchase_date, x.id))

        # Check total available quantity
        total_available = sum(lot.remaining_quantity for lot in sorted_lots)
        if total_available < quantity_to_sell:
            raise ValueError(
                f"Insufficient quantity available. "
                f"Need {quantity_to_sell}, have {total_available}"
            )

        sale_id = str(uuid4())
        result = FIFOSaleResult(
            sale_id=sale_id,
            security_id=security_id,
            symbol=symbol,
            sale_date=sale_date,
            total_quantity_sold=quantity_to_sell,
            total_sale_proceeds=quantity_to_sell * sale_price,
            sale_price_per_unit=sale_price,
            transaction_costs=transaction_costs,
        )

        remaining_to_sell = quantity_to_sell

        for lot in sorted_lots:
            if remaining_to_sell <= 0:
                break

            if lot.remaining_quantity <= 0:
                continue

            # Determine quantity to match from this lot
            quantity_from_lot = min(lot.remaining_quantity, remaining_to_sell)

            # Calculate holding period
            holding_days = lot.holding_period_days(sale_date)
            is_ltcg = lot.is_ltcg_eligible(sale_date, self.holding_period_months)

            # Get effective cost (with grandfathering if applicable)
            effective_cost_per_unit = lot.effective_cost_per_unit(sale_price)
            cost_basis = quantity_from_lot * effective_cost_per_unit

            # Calculate gain/loss
            sale_proceeds = quantity_from_lot * sale_price
            gain_loss = sale_proceeds - cost_basis

            # Create match record
            match = FIFOMatch(
                lot_id=lot.id,
                lot_purchase_date=lot.purchase_date,
                quantity_matched=quantity_from_lot,
                cost_basis=cost_basis,
                cost_per_unit=effective_cost_per_unit,
                sale_proceeds=sale_proceeds,
                sale_price_per_unit=sale_price,
                gain_loss=gain_loss,
                holding_period_days=holding_days,
                is_ltcg=is_ltcg,
                grandfathered_cost=lot.grandfathered_cost,
                jan_31_2018_fmv=lot.jan_31_2018_fmv,
            )

            result.add_match(match)

            # Create tax event
            from tensor_portfolio.tax.lot_tracker import TaxEvent

            tax_event = TaxEvent(
                event_type="SALE",
                event_date=sale_date,
                lot_id=lot.id,
                security_id=security_id,
                quantity=quantity_from_lot,
                price=sale_price,
                cost_basis=cost_basis,
                proceeds=sale_proceeds,
                gain_loss=gain_loss,
                is_ltcg=is_ltcg,
                holding_period_days=holding_days,
                description=f"FIFO sale: {quantity_from_lot} units of {symbol}",
            )
            result.tax_events.append(tax_event)

            # Update remaining
            remaining_to_sell -= quantity_from_lot

            self.logger.debug(
                "fifo_match",
                lot_id=lot.id,
                lot_date=lot.purchase_date.isoformat(),
                quantity=str(quantity_from_lot),
                cost_per_unit=str(effective_cost_per_unit),
                sale_price=str(sale_price),
                gain_loss=str(gain_loss),
                is_ltcg=is_ltcg,
            )

        self.logger.info(
            "fifo_sale_processed",
            sale_id=sale_id,
            symbol=symbol,
            quantity=str(quantity_to_sell),
            total_gain_loss=str(result.total_gain_loss),
            stcg=str(result.stcg_amount),
            ltcg=str(result.ltcg_amount),
            lots_matched=len(result.matches),
        )

        return result

    def simulate_sale(
        self,
        lots: list[TaxLot],
        quantity_to_sell: Decimal,
        sale_date: date,
        sale_price: Decimal,
        security_id: str,
        symbol: str,
    ) -> FIFOSaleResult:
        """
        Simulate a sale without modifying lots.

        Useful for tax planning and what-if analysis.

        Args:
            lots: Available tax lots
            quantity_to_sell: Number of units to sell
            sale_date: Date of sale
            sale_price: Price per unit

        Returns:
            FIFOSaleResult with projected tax impact
        """
        # Create copies to avoid modifying originals
        lot_copies = [
            TaxLot(
                id=lot.id,
                security_id=lot.security_id,
                symbol=lot.symbol,
                purchase_date=lot.purchase_date,
                quantity=lot.quantity,
                remaining_quantity=lot.remaining_quantity,
                cost_per_unit=lot.cost_per_unit,
                total_cost=lot.total_cost,
                transaction_costs=lot.transaction_costs,
                security_type=lot.security_type,
                grandfathered_cost=lot.grandfathered_cost,
                jan_31_2018_fmv=lot.jan_31_2018_fmv,
                parent_lot_id=lot.parent_lot_id,
                is_bonus=lot.is_bonus,
                notes=lot.notes,
            )
            for lot in lots
        ]

        return self.process_sale(
            lots=lot_copies,
            quantity_to_sell=quantity_to_sell,
            sale_date=sale_date,
            sale_price=sale_price,
            security_id=security_id,
            symbol=symbol,
        )

    def find_optimal_lots_for_tax(
        self,
        lots: list[TaxLot],
        quantity_to_sell: Decimal,
        sale_date: date,
        sale_price: Decimal,
        prefer_ltcg: bool = True,
    ) -> list[tuple[TaxLot, Decimal]]:
        """
        Find optimal lot selection for tax efficiency.

        Note: Indian tax law requires FIFO, but this method is useful for
        understanding the tax impact of waiting for LTCG status.

        Args:
            lots: Available tax lots
            quantity_to_sell: Quantity to sell
            sale_date: Sale date
            sale_price: Current price
            prefer_ltcg: If True, prefer LTCG-eligible lots

        Returns:
            List of (lot, quantity) tuples showing optimal selection
        """
        # Sort by tax efficiency
        def tax_efficiency_key(lot: TaxLot) -> tuple:
            is_ltcg = lot.is_ltcg_eligible(sale_date)
            effective_cost = lot.effective_cost_per_unit(sale_price)
            gain = sale_price - effective_cost

            if prefer_ltcg:
                # Prefer LTCG, then higher cost basis (lower gain)
                return (not is_ltcg, -effective_cost)
            else:
                # Prefer harvesting losses (negative gains first)
                return (gain,)

        sorted_lots = sorted(lots, key=tax_efficiency_key)

        result = []
        remaining = quantity_to_sell

        for lot in sorted_lots:
            if remaining <= 0:
                break
            if lot.remaining_quantity <= 0:
                continue

            qty = min(lot.remaining_quantity, remaining)
            result.append((lot, qty))
            remaining -= qty

        return result

    def calculate_tax_if_wait(
        self,
        lots: list[TaxLot],
        quantity_to_sell: Decimal,
        sale_price: Decimal,
        wait_days: int,
    ) -> dict:
        """
        Calculate tax impact if sale is delayed.

        Useful for deciding whether to wait for LTCG status.

        Args:
            lots: Available tax lots
            quantity_to_sell: Quantity to sell
            sale_price: Expected sale price
            wait_days: Days to wait

        Returns:
            Dict with current vs future tax comparison
        """
        from datetime import timedelta

        today = date.today()
        future_date = today + timedelta(days=wait_days)

        current_result = self.simulate_sale(
            lots=lots,
            quantity_to_sell=quantity_to_sell,
            sale_date=today,
            sale_price=sale_price,
            security_id=lots[0].security_id if lots else "",
            symbol=lots[0].symbol if lots else "",
        )

        future_result = self.simulate_sale(
            lots=lots,
            quantity_to_sell=quantity_to_sell,
            sale_date=future_date,
            sale_price=sale_price,
            security_id=lots[0].security_id if lots else "",
            symbol=lots[0].symbol if lots else "",
        )

        # Estimate tax (simplified - actual rates applied in classification module)
        stcg_rate = Decimal("0.15")  # 15% STCG
        ltcg_rate = Decimal("0.10")  # 10% LTCG

        current_tax = (
            max(current_result.stcg_amount, Decimal("0")) * stcg_rate
            + max(current_result.ltcg_amount, Decimal("0")) * ltcg_rate
        )

        future_tax = (
            max(future_result.stcg_amount, Decimal("0")) * stcg_rate
            + max(future_result.ltcg_amount, Decimal("0")) * ltcg_rate
        )

        return {
            "current_date": today.isoformat(),
            "future_date": future_date.isoformat(),
            "wait_days": wait_days,
            "current_stcg": str(current_result.stcg_amount),
            "current_ltcg": str(current_result.ltcg_amount),
            "future_stcg": str(future_result.stcg_amount),
            "future_ltcg": str(future_result.ltcg_amount),
            "current_estimated_tax": str(current_tax),
            "future_estimated_tax": str(future_tax),
            "tax_savings_if_wait": str(current_tax - future_tax),
            "lots_becoming_ltcg": self._count_lots_becoming_ltcg(lots, today, future_date),
        }

    def _count_lots_becoming_ltcg(
        self, lots: list[TaxLot], current_date: date, future_date: date
    ) -> int:
        """Count lots that will become LTCG-eligible between dates."""
        count = 0
        for lot in lots:
            if lot.remaining_quantity <= 0:
                continue
            is_ltcg_now = lot.is_ltcg_eligible(current_date)
            is_ltcg_future = lot.is_ltcg_eligible(future_date)
            if not is_ltcg_now and is_ltcg_future:
                count += 1
        return count

    def get_fifo_queue_status(self, lots: list[TaxLot], sale_date: date) -> list[dict]:
        """
        Get current FIFO queue status for analysis.

        Args:
            lots: Tax lots
            sale_date: Reference date for calculations

        Returns:
            List of lot status dictionaries in FIFO order
        """
        sorted_lots = sorted(lots, key=lambda x: (x.purchase_date, x.id))

        result = []
        for i, lot in enumerate(sorted_lots):
            if lot.remaining_quantity <= 0:
                continue

            days_to_ltcg = lot.days_to_ltcg(sale_date)

            result.append({
                "fifo_position": i + 1,
                "lot_id": lot.id,
                "purchase_date": lot.purchase_date.isoformat(),
                "remaining_quantity": str(lot.remaining_quantity),
                "cost_per_unit": str(lot.cost_per_unit),
                "holding_days": lot.holding_period_days(sale_date),
                "is_ltcg_eligible": lot.is_ltcg_eligible(sale_date),
                "days_to_ltcg": days_to_ltcg,
                "is_bonus": lot.is_bonus,
                "has_grandfathering": lot.jan_31_2018_fmv is not None,
            })

        return result
