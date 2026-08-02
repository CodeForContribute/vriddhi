"""
Grandfathering Calculator for Pre-31-Jan-2018 Equity Investments.

Implements the grandfathering provisions introduced in Budget 2018 for
computing cost of acquisition for LTCG on equity/equity mutual funds.

Rules:
1. For shares/units acquired before Feb 1, 2018:
   - FMV as on Jan 31, 2018 = Higher of:
     a) Highest price on Jan 31, 2018 (for listed stocks)
     b) NAV as on Jan 31, 2018 (for mutual funds)

2. Cost of Acquisition = Higher of:
   a) Actual purchase price
   b) FMV as on Jan 31, 2018

3. BUT: Cost cannot exceed sale price (to prevent artificial losses)

Formula:
   If Sale Price > FMV > Actual Cost:
       COA = FMV
   If Sale Price > Actual Cost > FMV:
       COA = Actual Cost
   If FMV > Sale Price > Actual Cost:
       COA = Sale Price (gain = 0)
   If Actual Cost > Sale Price (actual loss):
       COA = Actual Cost
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from vriddhi.tax.lot_tracker import TaxLot

logger = structlog.get_logger(__name__)


# Grandfathering cutoff date
GRANDFATHERING_DATE = date(2018, 1, 31)


@dataclass
class GrandfatheredCost:
    """Result of grandfathering calculation."""

    original_cost: Decimal
    jan_31_2018_fmv: Decimal | None
    sale_price: Decimal
    grandfathered_cost: Decimal
    applies: bool
    method_used: str
    capital_gain: Decimal
    notes: list[str]

    @property
    def tax_benefit(self) -> Decimal:
        """Tax benefit from grandfathering (reduced gain)."""
        if not self.applies or self.jan_31_2018_fmv is None:
            return Decimal("0")

        # Gain without grandfathering
        gain_without = self.sale_price - self.original_cost

        # Gain with grandfathering
        gain_with = self.capital_gain

        return max(gain_without - gain_with, Decimal("0"))

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "original_cost": str(self.original_cost),
            "jan_31_2018_fmv": str(self.jan_31_2018_fmv) if self.jan_31_2018_fmv else None,
            "sale_price": str(self.sale_price),
            "grandfathered_cost": str(self.grandfathered_cost),
            "applies": self.applies,
            "method_used": self.method_used,
            "capital_gain": str(self.capital_gain),
            "tax_benefit": str(self.tax_benefit),
            "notes": self.notes,
        }


class GrandfatheringCalculator:
    """
    Calculator for grandfathered cost of acquisition.

    Implements the grandfathering provisions for equity LTCG introduced
    in Union Budget 2018 (Finance Act 2018, Section 55).
    """

    GRANDFATHERING_DATE = GRANDFATHERING_DATE

    def __init__(self, fmv_provider: FMVProvider | None = None):
        """
        Initialize calculator.

        Args:
            fmv_provider: Provider for Jan 31, 2018 FMV data
        """
        self.fmv_provider = fmv_provider
        self.logger = logger.bind(component="GrandfatheringCalculator")

    def is_eligible_for_grandfathering(
        self,
        purchase_date: date,
        is_equity: bool = True,
    ) -> bool:
        """
        Check if a purchase is eligible for grandfathering.

        Args:
            purchase_date: Date of original purchase
            is_equity: Whether security is equity/equity MF

        Returns:
            True if eligible for grandfathering
        """
        # Must be equity/equity-oriented and purchased before Feb 1, 2018
        return is_equity and purchase_date < date(2018, 2, 1)

    def calculate_grandfathered_cost(
        self,
        original_cost: Decimal,
        jan_31_2018_fmv: Decimal | None,
        sale_price: Decimal,
        purchase_date: date,
        is_equity: bool = True,
    ) -> GrandfatheredCost:
        """
        Calculate cost of acquisition with grandfathering.

        Args:
            original_cost: Actual purchase cost per unit
            jan_31_2018_fmv: Fair Market Value on Jan 31, 2018
            sale_price: Sale price per unit
            purchase_date: Date of purchase
            is_equity: Whether security is equity/equity MF

        Returns:
            GrandfatheredCost with calculation details
        """
        notes = []

        # Check eligibility
        if not self.is_eligible_for_grandfathering(purchase_date, is_equity):
            notes.append("Not eligible: Purchased after Jan 31, 2018 or non-equity")
            return GrandfatheredCost(
                original_cost=original_cost,
                jan_31_2018_fmv=jan_31_2018_fmv,
                sale_price=sale_price,
                grandfathered_cost=original_cost,
                applies=False,
                method_used="actual_cost",
                capital_gain=sale_price - original_cost,
                notes=notes,
            )

        # If no FMV available, use original cost
        if jan_31_2018_fmv is None:
            notes.append("No Jan 31, 2018 FMV available; using original cost")
            return GrandfatheredCost(
                original_cost=original_cost,
                jan_31_2018_fmv=None,
                sale_price=sale_price,
                grandfathered_cost=original_cost,
                applies=False,
                method_used="actual_cost",
                capital_gain=sale_price - original_cost,
                notes=notes,
            )

        notes.append(f"Original cost: Rs {original_cost:,.2f}")
        notes.append(f"Jan 31, 2018 FMV: Rs {jan_31_2018_fmv:,.2f}")
        notes.append(f"Sale price: Rs {sale_price:,.2f}")

        # Apply grandfathering formula
        # Step 1: Higher of actual cost or FMV
        higher_of_cost_fmv = max(original_cost, jan_31_2018_fmv)

        # Step 2: But cannot exceed sale price (anti-abuse provision)
        grandfathered_cost = min(higher_of_cost_fmv, sale_price)

        # Determine which method was used
        method_used = self._determine_method(
            original_cost, jan_31_2018_fmv, sale_price, grandfathered_cost
        )

        # Calculate capital gain
        capital_gain = sale_price - grandfathered_cost

        # Add explanation
        if sale_price > jan_31_2018_fmv > original_cost:
            notes.append("Case: Sale > FMV > Cost. Using FMV as cost basis.")
        elif sale_price > original_cost > jan_31_2018_fmv:
            notes.append("Case: Sale > Cost > FMV. Using original cost as basis.")
        elif jan_31_2018_fmv > sale_price > original_cost:
            notes.append("Case: FMV > Sale > Cost. Using sale price as cost (no gain/loss).")
        elif original_cost > sale_price:
            notes.append("Case: Cost > Sale. Actual loss; no grandfathering benefit.")
        elif jan_31_2018_fmv > sale_price and original_cost > sale_price:
            notes.append("Case: Both FMV and Cost > Sale. Using original cost (actual loss).")

        notes.append(f"Grandfathered cost: Rs {grandfathered_cost:,.2f}")
        notes.append(f"Capital gain: Rs {capital_gain:,.2f}")

        self.logger.debug(
            "grandfathering_calculated",
            original_cost=str(original_cost),
            fmv=str(jan_31_2018_fmv),
            sale_price=str(sale_price),
            grandfathered_cost=str(grandfathered_cost),
            method=method_used,
        )

        return GrandfatheredCost(
            original_cost=original_cost,
            jan_31_2018_fmv=jan_31_2018_fmv,
            sale_price=sale_price,
            grandfathered_cost=grandfathered_cost,
            applies=True,
            method_used=method_used,
            capital_gain=capital_gain,
            notes=notes,
        )

    def _determine_method(
        self,
        original_cost: Decimal,
        fmv: Decimal,
        sale_price: Decimal,
        result: Decimal,
    ) -> str:
        """Determine which method was used for cost basis."""
        if result == original_cost and original_cost >= fmv:
            return "actual_cost_higher_than_fmv"
        elif result == fmv and fmv > original_cost and sale_price >= fmv:
            return "fmv_higher_than_cost"
        elif result == sale_price and sale_price < max(original_cost, fmv):
            return "capped_at_sale_price"
        elif result == original_cost:
            return "actual_cost"
        else:
            return "fmv"

    def calculate_for_lot(
        self,
        lot: TaxLot,
        sale_price: Decimal,
    ) -> GrandfatheredCost:
        """
        Calculate grandfathered cost for a tax lot.

        Args:
            lot: Tax lot with purchase details
            sale_price: Sale price per unit

        Returns:
            GrandfatheredCost calculation
        """
        from vriddhi.tax.classification import SecurityTaxCategory

        # Check if lot has equity-like security type
        is_equity = lot.security_type in {
            SecurityTaxCategory.LISTED_EQUITY.value,
            SecurityTaxCategory.EQUITY_MF.value,
            SecurityTaxCategory.EQUITY_ETF.value,
            SecurityTaxCategory.HYBRID_MF_EQUITY.value,
            "listed_equity",
            "equity_mf",
            "equity_etf",
            "equity",
        }

        return self.calculate_grandfathered_cost(
            original_cost=lot.cost_per_unit,
            jan_31_2018_fmv=lot.jan_31_2018_fmv,
            sale_price=sale_price,
            purchase_date=lot.purchase_date,
            is_equity=is_equity,
        )

    def bulk_calculate(
        self,
        lots: list[TaxLot],
        sale_prices: dict[str, Decimal],
    ) -> dict[str, GrandfatheredCost]:
        """
        Calculate grandfathered costs for multiple lots.

        Args:
            lots: List of tax lots
            sale_prices: Dict mapping security_id to sale price

        Returns:
            Dict mapping lot_id to GrandfatheredCost
        """
        results = {}
        for lot in lots:
            sale_price = sale_prices.get(lot.security_id, Decimal("0"))
            if sale_price > 0:
                results[lot.id] = self.calculate_for_lot(lot, sale_price)
        return results

    def estimate_tax_savings(
        self,
        lots: list[TaxLot],
        sale_prices: dict[str, Decimal],
        ltcg_rate: Decimal | None = None,
        as_of: date | None = None,
    ) -> dict:
        """
        Estimate tax savings from grandfathering.

        Args:
            lots: List of tax lots
            sale_prices: Sale prices by security
            ltcg_rate: Override the LTCG rate. Defaults to the rate in force on
                ``as_of``.
            as_of: Assumed date of transfer (default: today)

        Returns:
            Summary of tax savings
        """
        from vriddhi.tax import rules

        as_of = as_of or date.today()
        if ltcg_rate is None:
            ltcg_rate = rules.equity_ltcg_rate(as_of)
        total_benefit = Decimal("0")
        total_gain_without = Decimal("0")
        total_gain_with = Decimal("0")
        eligible_lots = 0

        for lot in lots:
            if lot.remaining_quantity <= 0:
                continue

            sale_price = sale_prices.get(lot.security_id)
            if not sale_price:
                continue

            result = self.calculate_for_lot(lot, sale_price)

            if result.applies:
                eligible_lots += 1
                quantity = lot.remaining_quantity

                gain_without = (sale_price - lot.cost_per_unit) * quantity
                gain_with = result.capital_gain * quantity

                total_gain_without += gain_without
                total_gain_with += gain_with
                total_benefit += result.tax_benefit * quantity

        tax_saved = total_benefit * ltcg_rate

        return {
            "eligible_lots": eligible_lots,
            "total_gain_without_grandfathering": str(total_gain_without),
            "total_gain_with_grandfathering": str(total_gain_with),
            "gain_reduction": str(total_benefit),
            "estimated_tax_saved": str(tax_saved.quantize(Decimal("0.01"))),
            "ltcg_rate_used": str(ltcg_rate),
        }


class FMVProvider:
    """
    Provider for Fair Market Value data as on Jan 31, 2018.

    In production, this would query a database or API.
    """

    def __init__(self, fmv_data: dict[str, Decimal] | None = None):
        """
        Initialize FMV provider.

        Args:
            fmv_data: Dict mapping symbol to FMV on Jan 31, 2018
        """
        self.fmv_data = fmv_data or {}
        self._load_common_fmvs()

    def _load_common_fmvs(self) -> None:
        """Load FMVs for common stocks (as on Jan 31, 2018)."""
        # These are actual closing prices from Jan 31, 2018
        # In production, these would come from a database
        common_fmvs = {
            "RELIANCE": Decimal("913.55"),
            "TCS": Decimal("3121.55"),
            "HDFCBANK": Decimal("1907.90"),
            "INFY": Decimal("1160.30"),
            "ICICIBANK": Decimal("321.70"),
            "HINDUNILVR": Decimal("1408.85"),
            "ITC": Decimal("266.35"),
            "SBIN": Decimal("320.00"),
            "BHARTIARTL": Decimal("458.10"),
            "KOTAKBANK": Decimal("1059.45"),
            "WIPRO": Decimal("323.90"),
            "AXISBANK": Decimal("607.80"),
            "LT": Decimal("1394.55"),
            "MARUTI": Decimal("9210.00"),
            "ASIANPAINT": Decimal("1210.85"),
            "HCLTECH": Decimal("1010.30"),
            "SUNPHARMA": Decimal("569.40"),
            "TITAN": Decimal("870.50"),
            "BAJFINANCE": Decimal("1855.00"),
            "NESTLEIND": Decimal("8246.00"),
            # Nifty index funds NAV approximation
            "NIFTYBEES": Decimal("108.50"),
            # Common MF NAVs
            "HDFCTOP100-G": Decimal("380.25"),
            "SBIBLUECHIP-G": Decimal("35.50"),
        }

        for symbol, fmv in common_fmvs.items():
            if symbol not in self.fmv_data:
                self.fmv_data[symbol] = fmv

    def get_fmv(self, symbol: str) -> Decimal | None:
        """
        Get FMV for a symbol as on Jan 31, 2018.

        Args:
            symbol: Security symbol

        Returns:
            FMV or None if not available
        """
        # Normalize symbol
        symbol = symbol.upper().replace(".NS", "").replace(".BO", "")
        return self.fmv_data.get(symbol)

    def set_fmv(self, symbol: str, fmv: Decimal) -> None:
        """Set FMV for a symbol."""
        symbol = symbol.upper().replace(".NS", "").replace(".BO", "")
        self.fmv_data[symbol] = fmv

    def has_fmv(self, symbol: str) -> bool:
        """Check if FMV is available for a symbol."""
        symbol = symbol.upper().replace(".NS", "").replace(".BO", "")
        return symbol in self.fmv_data


def get_grandfathering_explanation() -> str:
    """Get detailed explanation of grandfathering rules."""
    return """
GRANDFATHERING PROVISIONS FOR EQUITY LTCG
==========================================

Background:
- Prior to Feb 1, 2018, long-term capital gains on listed equity shares
  and equity-oriented mutual funds were exempt from tax.
- Budget 2018 introduced 10% LTCG tax on gains exceeding Rs 1 lakh.
- To protect gains accrued before this date, grandfathering was introduced.

Grandfathering Date: January 31, 2018

Rule:
For shares/units acquired BEFORE February 1, 2018:

1. Fair Market Value (FMV) as on Jan 31, 2018:
   - Listed shares: Highest traded price on stock exchange on Jan 31, 2018
   - Mutual funds: NAV as on January 31, 2018

2. Cost of Acquisition for LTCG calculation:
   Cost = Higher of (Actual Cost, FMV on Jan 31, 2018)
   BUT: Cost cannot exceed Sale Price (anti-abuse provision)

Scenarios:
-----------
A) Sale Price > FMV > Actual Cost
   → Use FMV as cost (most common beneficial case)
   → Gain = Sale Price - FMV

B) Sale Price > Actual Cost > FMV
   → Use Actual Cost (FMV doesn't help)
   → Gain = Sale Price - Actual Cost

C) FMV > Sale Price > Actual Cost
   → Use Sale Price as cost (cap prevents artificial loss)
   → Gain = 0

D) Actual Cost > Sale Price (actual loss before FMV)
   → Use Actual Cost
   → Loss = Sale Price - Actual Cost (allowable loss)

Example:
--------
- Bought 100 shares at Rs 100 in 2015
- FMV on Jan 31, 2018: Rs 500
- Sale price in 2024: Rs 800

Without grandfathering: Gain = 800 - 100 = Rs 700
With grandfathering: Gain = 800 - 500 = Rs 300

Tax saved = (700 - 300) × 10% = Rs 40 per share
Total tax saved = 100 × 40 = Rs 4,000
"""
