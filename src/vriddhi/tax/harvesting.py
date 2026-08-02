"""
Tax-Loss Harvesting Module.

Identifies opportunities to harvest tax losses and suggests replacement
securities to maintain market exposure while realizing losses for tax benefits.

Indian Tax Rules for Loss Set-off:
- STCG losses can be set off against both STCG and LTCG
- LTCG losses can only be set off against LTCG
- Unabsorbed losses can be carried forward for 8 years
- No wash sale rule in India (unlike US)
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

import structlog

from vriddhi.tax import rules
from vriddhi.tax.classification import TaxClassifier
from vriddhi.tax.lot_tracker import TaxLot

logger = structlog.get_logger(__name__)


class LossType(Enum):
    """Type of capital loss."""

    STCL = "stcl"  # Short-term capital loss
    LTCL = "ltcl"  # Long-term capital loss


@dataclass
class HarvestOpportunity:
    """A tax-loss harvesting opportunity."""

    lot_id: str
    security_id: str
    symbol: str
    quantity: Decimal
    cost_basis: Decimal
    current_value: Decimal
    unrealized_loss: Decimal
    loss_type: LossType
    holding_days: int
    days_to_ltcg: int | None
    estimated_tax_benefit: Decimal
    priority_score: float
    notes: list[str] = field(default_factory=list)

    @property
    def loss_percentage(self) -> Decimal:
        """Loss as percentage of cost basis."""
        if self.cost_basis == 0:
            return Decimal("0")
        return ((self.unrealized_loss / self.cost_basis) * 100).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "lot_id": self.lot_id,
            "security_id": self.security_id,
            "symbol": self.symbol,
            "quantity": str(self.quantity),
            "cost_basis": str(self.cost_basis),
            "current_value": str(self.current_value),
            "unrealized_loss": str(self.unrealized_loss),
            "loss_percentage": str(self.loss_percentage),
            "loss_type": self.loss_type.value,
            "holding_days": self.holding_days,
            "days_to_ltcg": self.days_to_ltcg,
            "estimated_tax_benefit": str(self.estimated_tax_benefit),
            "priority_score": self.priority_score,
            "notes": self.notes,
        }


@dataclass
class ReplacementSuggestion:
    """Suggested replacement security after harvesting."""

    security_id: str
    symbol: str
    name: str
    correlation_with_original: float
    sector: str
    market_cap_category: str
    expense_ratio: Decimal | None
    tracking_difference: Decimal | None
    reasoning: str

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "security_id": self.security_id,
            "symbol": self.symbol,
            "name": self.name,
            "correlation_with_original": self.correlation_with_original,
            "sector": self.sector,
            "market_cap_category": self.market_cap_category,
            "expense_ratio": str(self.expense_ratio) if self.expense_ratio else None,
            "tracking_difference": (
                str(self.tracking_difference) if self.tracking_difference else None
            ),
            "reasoning": self.reasoning,
        }


@dataclass
class HarvestingSummary:
    """Summary of tax-loss harvesting analysis."""

    total_harvestable_loss: Decimal
    stcl_amount: Decimal
    ltcl_amount: Decimal
    num_opportunities: int
    estimated_tax_benefit: Decimal
    opportunities: list[HarvestOpportunity]
    ytd_realized_gains: Decimal
    net_position_after_harvest: Decimal

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "total_harvestable_loss": str(self.total_harvestable_loss),
            "stcl_amount": str(self.stcl_amount),
            "ltcl_amount": str(self.ltcl_amount),
            "num_opportunities": self.num_opportunities,
            "estimated_tax_benefit": str(self.estimated_tax_benefit),
            "opportunities": [o.to_dict() for o in self.opportunities],
            "ytd_realized_gains": str(self.ytd_realized_gains),
            "net_position_after_harvest": str(self.net_position_after_harvest),
        }


class TaxHarvester:
    """
    Tax-loss harvesting engine.

    Identifies positions with unrealized losses that can be harvested
    for tax benefits, and suggests replacement securities.

    Key Features:
    - No wash sale rule in India (unlike US 30-day rule)
    - Can immediately repurchase same security
    - STCL can offset STCG + LTCG
    - LTCL can only offset LTCG
    - 8-year carry forward for unabsorbed losses
    """

    # Tax rates are not constants -- they resolve by date of transfer through
    # vriddhi.tax.rules.

    # Minimum loss to consider harvesting
    DEFAULT_MIN_LOSS = Decimal("1000")

    # Minimum loss percentage to consider
    DEFAULT_MIN_LOSS_PCT = Decimal("5")

    def __init__(
        self,
        classifier: TaxClassifier | None = None,
        min_loss: Decimal = DEFAULT_MIN_LOSS,
        min_loss_pct: Decimal = DEFAULT_MIN_LOSS_PCT,
    ):
        """
        Initialize tax harvester.

        Args:
            classifier: Tax classifier for determining loss type
            min_loss: Minimum absolute loss to consider (default Rs 1000)
            min_loss_pct: Minimum loss percentage to consider (default 5%)
        """
        self.classifier = classifier or TaxClassifier()
        self.min_loss = min_loss
        self.min_loss_pct = min_loss_pct
        self.logger = logger.bind(component="TaxHarvester")

    def find_opportunities(
        self,
        lots: list[TaxLot],
        current_prices: dict[str, Decimal],
        as_of_date: date | None = None,
        ytd_realized_gains: dict | None = None,
    ) -> HarvestingSummary:
        """
        Find tax-loss harvesting opportunities.

        Args:
            lots: List of tax lots
            current_prices: Dict mapping security_id to current price
            as_of_date: Reference date (default: today)
            ytd_realized_gains: Dict with 'stcg' and 'ltcg' realized YTD

        Returns:
            HarvestingSummary with opportunities
        """
        as_of_date = as_of_date or date.today()
        ytd_realized_gains = ytd_realized_gains or {"stcg": Decimal("0"), "ltcg": Decimal("0")}

        opportunities = []
        total_stcl = Decimal("0")
        total_ltcl = Decimal("0")
        total_tax_benefit = Decimal("0")

        for lot in lots:
            if lot.remaining_quantity <= 0:
                continue

            current_price = current_prices.get(lot.security_id)
            if not current_price:
                continue

            # Calculate unrealized gain/loss
            unrealized = lot.unrealized_gain(current_price)

            # Only interested in losses
            if unrealized >= 0:
                continue

            unrealized_loss = abs(unrealized)
            cost_basis = lot.remaining_quantity * lot.cost_per_unit
            current_value = lot.remaining_quantity * current_price

            # Check minimum thresholds
            loss_pct = (unrealized_loss / cost_basis * 100) if cost_basis > 0 else Decimal("0")

            if unrealized_loss < self.min_loss:
                continue
            if loss_pct < self.min_loss_pct:
                continue

            # Determine loss type
            holding_days = lot.holding_period_days(as_of_date)
            is_ltcg = lot.is_ltcg_eligible(as_of_date)
            loss_type = LossType.LTCL if is_ltcg else LossType.STCL

            # Calculate tax benefit
            tax_benefit = self._calculate_tax_benefit(
                unrealized_loss,
                loss_type,
                ytd_realized_gains,
                as_of_date,
            )

            # Calculate priority score
            priority = self._calculate_priority(
                unrealized_loss,
                loss_pct,
                tax_benefit,
                loss_type,
                lot,
                as_of_date,
            )

            # Days to LTCG
            days_to_ltcg = lot.days_to_ltcg(as_of_date)

            notes = []
            if loss_type == LossType.STCL:
                notes.append("STCL can offset both STCG and LTCG")
                total_stcl += unrealized_loss
            else:
                notes.append("LTCL can only offset LTCG")
                total_ltcl += unrealized_loss

            if days_to_ltcg and days_to_ltcg > 0 and days_to_ltcg <= 30:
                notes.append(f"Warning: {days_to_ltcg} days to LTCG status")

            opportunity = HarvestOpportunity(
                lot_id=lot.id,
                security_id=lot.security_id,
                symbol=lot.symbol,
                quantity=lot.remaining_quantity,
                cost_basis=cost_basis,
                current_value=current_value,
                unrealized_loss=unrealized_loss,
                loss_type=loss_type,
                holding_days=holding_days,
                days_to_ltcg=days_to_ltcg,
                estimated_tax_benefit=tax_benefit,
                priority_score=priority,
                notes=notes,
            )

            opportunities.append(opportunity)
            total_tax_benefit += tax_benefit

        # Sort by priority (highest first)
        opportunities.sort(key=lambda x: x.priority_score, reverse=True)

        # Calculate net position after harvest
        ytd_stcg = ytd_realized_gains.get("stcg", Decimal("0"))
        ytd_ltcg = ytd_realized_gains.get("ltcg", Decimal("0"))
        net_position = ytd_stcg + ytd_ltcg - total_stcl - total_ltcl

        return HarvestingSummary(
            total_harvestable_loss=total_stcl + total_ltcl,
            stcl_amount=total_stcl,
            ltcl_amount=total_ltcl,
            num_opportunities=len(opportunities),
            estimated_tax_benefit=total_tax_benefit,
            opportunities=opportunities,
            ytd_realized_gains=ytd_stcg + ytd_ltcg,
            net_position_after_harvest=net_position,
        )

    def _calculate_tax_benefit(
        self,
        loss: Decimal,
        loss_type: LossType,
        ytd_gains: dict,
        as_of_date: date | None = None,
    ) -> Decimal:
        """Calculate estimated tax benefit from harvesting a loss.

        Rates are those in force on ``as_of_date`` -- harvesting a loss to
        shelter a gain is only worth what that gain would have been taxed at.
        """
        as_of_date = as_of_date or date.today()
        stcg_rate = rules.equity_stcg_rate(as_of_date)
        ltcg_rate = rules.equity_ltcg_rate(as_of_date)

        ytd_stcg = ytd_gains.get("stcg", Decimal("0"))
        ytd_ltcg = ytd_gains.get("ltcg", Decimal("0"))

        if loss_type == LossType.STCL:
            # STCL can offset STCG first, then LTCG
            stcg_offset = min(loss, max(ytd_stcg, Decimal("0")))
            remaining = loss - stcg_offset
            ltcg_offset = min(remaining, max(ytd_ltcg, Decimal("0")))

            benefit = (stcg_offset * stcg_rate) + (ltcg_offset * ltcg_rate)
        else:
            # LTCL can only offset LTCG
            ltcg_offset = min(loss, max(ytd_ltcg, Decimal("0")))
            benefit = ltcg_offset * ltcg_rate

        return benefit.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def _calculate_priority(
        self,
        loss: Decimal,
        loss_pct: Decimal,
        tax_benefit: Decimal,
        loss_type: LossType,
        lot: TaxLot,
        as_of_date: date,
    ) -> float:
        """
        Calculate priority score for harvesting opportunity.

        Higher score = higher priority for harvesting.
        """
        score = 0.0

        # Absolute loss component (normalized to 0-30 range)
        score += float(min(loss / 10000, Decimal("30")))

        # Loss percentage component (0-20 range)
        score += float(min(loss_pct / 5, Decimal("20")))

        # Tax benefit component (normalized to 0-30 range)
        score += float(min(tax_benefit / 1000, Decimal("30")))

        # Prefer STCL over LTCL (STCL is more flexible)
        if loss_type == LossType.STCL:
            score += 10

        # Penalize if close to LTCG threshold (might want to wait)
        days_to_ltcg = lot.days_to_ltcg(as_of_date)
        if days_to_ltcg and 0 < days_to_ltcg <= 30:
            score -= 15  # Significant penalty - might want to wait

        return score

    def suggest_replacements(
        self,
        symbol: str,
        security_type: str = "listed_equity",
        sector: str | None = None,
    ) -> list[ReplacementSuggestion]:
        """
        Suggest replacement securities after harvesting.

        In India, there's no wash sale rule, so you can repurchase
        the same security immediately. However, for diversification
        or if you want similar exposure with different security, we
        provide alternatives.

        Args:
            symbol: Original security symbol
            security_type: Type of security
            sector: Sector of original security

        Returns:
            List of replacement suggestions
        """
        suggestions = []

        # Same security (allowed in India)
        suggestions.append(
            ReplacementSuggestion(
                security_id=symbol,
                symbol=symbol,
                name=f"{symbol} (Same security)",
                correlation_with_original=1.0,
                sector=sector or "Unknown",
                market_cap_category="Same",
                expense_ratio=None,
                tracking_difference=None,
                reasoning="No wash sale rule in India - can repurchase immediately",
            )
        )

        # Sector-specific replacements
        sector_replacements = self._get_sector_replacements(symbol, sector)
        suggestions.extend(sector_replacements)

        # Index fund alternatives
        index_alternatives = self._get_index_alternatives(symbol, sector)
        suggestions.extend(index_alternatives)

        return suggestions

    def _get_sector_replacements(
        self,
        symbol: str,
        sector: str | None,
    ) -> list[ReplacementSuggestion]:
        """Get sector-specific replacement suggestions."""
        # This would be populated from a securities database
        # Simplified mapping for common stocks
        sector_peers = {
            "RELIANCE": ["ONGC", "BPCL", "IOC"],
            "TCS": ["INFY", "WIPRO", "HCLTECH", "TECHM"],
            "HDFCBANK": ["ICICIBANK", "KOTAKBANK", "AXISBANK", "SBIN"],
            "INFY": ["TCS", "WIPRO", "HCLTECH", "LTIM"],
            "ICICIBANK": ["HDFCBANK", "KOTAKBANK", "AXISBANK", "SBIN"],
            "HINDUNILVR": ["ITC", "NESTLEIND", "BRITANNIA", "DABUR"],
            "ITC": ["HINDUNILVR", "NESTLEIND", "BRITANNIA"],
            "BHARTIARTL": ["JIO", "VODAIDEA", "TATACOMM"],
            "BAJFINANCE": ["BAJAJFINSV", "CHOLAFIN", "MUTHOOTFIN"],
            "MARUTI": ["TATAMOTORS", "M&M", "HEROMOTOCO"],
        }

        symbol_upper = symbol.upper()
        peers = sector_peers.get(symbol_upper, [])

        suggestions = []
        for peer in peers[:3]:  # Top 3 peers
            suggestions.append(
                ReplacementSuggestion(
                    security_id=peer,
                    symbol=peer,
                    name=peer,
                    correlation_with_original=0.7,  # Approximate
                    sector=sector or "Same Sector",
                    market_cap_category="Large Cap",
                    expense_ratio=None,
                    tracking_difference=None,
                    reasoning="Sector peer with similar business exposure",
                )
            )

        return suggestions

    def _get_index_alternatives(
        self,
        symbol: str,
        sector: str | None,
    ) -> list[ReplacementSuggestion]:
        """Get index fund alternatives for broad exposure."""
        suggestions = []

        # Nifty 50 ETF as general replacement
        suggestions.append(
            ReplacementSuggestion(
                security_id="NIFTYBEES",
                symbol="NIFTYBEES",
                name="Nippon India Nifty 50 BeES",
                correlation_with_original=0.8,
                sector="Diversified",
                market_cap_category="Large Cap",
                expense_ratio=Decimal("0.05"),
                tracking_difference=Decimal("0.02"),
                reasoning="Low-cost Nifty 50 exposure for broad market participation",
            )
        )

        # Sector-specific ETFs
        sector_etfs = {
            "Banking": ("BANKBEES", "Nippon India Bank BeES"),
            "IT": ("ITBEES", "Nippon India IT BeES"),
            "Infrastructure": ("INFRABEES", "Nippon India Infra BeES"),
            "PSU": ("PSUBNKBEES", "Nippon India PSU Bank BeES"),
        }

        if sector and sector in sector_etfs:
            etf_symbol, etf_name = sector_etfs[sector]
            suggestions.append(
                ReplacementSuggestion(
                    security_id=etf_symbol,
                    symbol=etf_symbol,
                    name=etf_name,
                    correlation_with_original=0.85,
                    sector=sector,
                    market_cap_category="Sector",
                    expense_ratio=Decimal("0.20"),
                    tracking_difference=Decimal("0.05"),
                    reasoning=f"Sector ETF for {sector} exposure",
                )
            )

        return suggestions

    def analyze_harvest_timing(
        self,
        lot: TaxLot,
        current_price: Decimal,
        expected_recovery_days: int = 90,
        as_of_date: date | None = None,
    ) -> dict:
        """
        Analyze optimal timing for harvesting.

        Args:
            lot: Tax lot to analyze
            current_price: Current market price
            expected_recovery_days: Expected days for price recovery
            as_of_date: Reference date

        Returns:
            Analysis with timing recommendations
        """
        as_of_date = as_of_date or date.today()
        days_to_ltcg = lot.days_to_ltcg(as_of_date)
        unrealized_loss = lot.unrealized_gain(current_price)

        if unrealized_loss >= 0:
            return {
                "recommendation": "NO_HARVEST",
                "reason": "No unrealized loss to harvest",
            }

        loss = abs(unrealized_loss)

        # Calculate benefit if harvested now vs waiting
        is_stcl_now = not lot.is_ltcg_eligible(as_of_date)

        analysis = {
            "current_loss": str(loss),
            "current_loss_type": "STCL" if is_stcl_now else "LTCL",
            "days_to_ltcg": days_to_ltcg,
        }

        if is_stcl_now and days_to_ltcg and days_to_ltcg <= 30:
            # Close to LTCG threshold
            analysis["recommendation"] = "WAIT"
            analysis["reason"] = (
                f"Only {days_to_ltcg} days to LTCG status. "
                "Consider waiting - STCL is more valuable than LTCL for offset."
            )
            analysis["wait_until"] = (as_of_date + timedelta(days=days_to_ltcg)).isoformat()
        elif is_stcl_now:
            # STCL - harvest now for flexibility
            analysis["recommendation"] = "HARVEST_NOW"
            analysis["reason"] = "STCL can offset both STCG and LTCG. Harvest now for tax benefit."
            analysis["estimated_benefit"] = str(loss * rules.equity_stcg_rate(as_of_date))
        else:
            # Already LTCL
            analysis["recommendation"] = "HARVEST_IF_LTCG_EXISTS"
            analysis["reason"] = "LTCL can only offset LTCG. Harvest if you have LTCG to offset."
            analysis["estimated_benefit"] = str(loss * rules.equity_ltcg_rate(as_of_date))

        # End of financial year consideration
        fy_end = date(as_of_date.year if as_of_date.month <= 3 else as_of_date.year + 1, 3, 31)
        days_to_fy_end = (fy_end - as_of_date).days

        if days_to_fy_end <= 60:
            analysis["fy_end_note"] = (
                f"Financial year ends in {days_to_fy_end} days. "
                "Consider harvesting before March 31 to offset current year gains."
            )

        return analysis

    def get_carry_forward_summary(
        self,
        loss_history: list[dict],
        as_of_date: date | None = None,
    ) -> dict:
        """
        Summarize carry-forward losses.

        Indian tax allows 8-year carry forward for capital losses.

        Args:
            loss_history: List of dicts with 'year', 'stcl', 'ltcl', 'utilized'
            as_of_date: Reference date

        Returns:
            Summary of carry-forward losses
        """
        as_of_date = as_of_date or date.today()
        current_fy = as_of_date.year if as_of_date.month <= 3 else as_of_date.year + 1

        available_stcl = Decimal("0")
        available_ltcl = Decimal("0")
        expiring_soon = []

        for entry in loss_history:
            fy_year = entry.get("year", 0)
            stcl = Decimal(str(entry.get("stcl", 0)))
            ltcl = Decimal(str(entry.get("ltcl", 0)))
            utilized = Decimal(str(entry.get("utilized", 0)))

            # Check if within 8-year window
            years_old = current_fy - fy_year
            if years_old > 8:
                continue  # Expired

            remaining = stcl + ltcl - utilized
            if remaining <= 0:
                continue

            # Assume proportional utilization
            stcl_remaining = max(
                stcl - (utilized * stcl / (stcl + ltcl) if stcl + ltcl > 0 else 0), Decimal("0")
            )
            ltcl_remaining = max(
                ltcl - (utilized * ltcl / (stcl + ltcl) if stcl + ltcl > 0 else 0), Decimal("0")
            )

            available_stcl += stcl_remaining
            available_ltcl += ltcl_remaining

            if years_old >= 7:  # Expiring in next FY
                expiring_soon.append(
                    {
                        "year": fy_year,
                        "amount": str(remaining),
                        "expires_fy": fy_year + 8,
                    }
                )

        return {
            "available_stcl": str(available_stcl),
            "available_ltcl": str(available_ltcl),
            "total_available": str(available_stcl + available_ltcl),
            "expiring_soon": expiring_soon,
            "note": "STCL can offset STCG+LTCG; LTCL can only offset LTCG",
        }
