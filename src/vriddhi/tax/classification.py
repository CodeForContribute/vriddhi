"""
Tax Classification for Indian Capital Gains.

Classifies gains as STCG/LTCG per security type and computes the resulting tax.

All rates, exemption limits and holding periods are resolved by DATE OF
TRANSFER through :mod:`vriddhi.tax.rules`. This module holds no rate literals.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import structlog

from vriddhi.tax import rules
from vriddhi.tax.types import SecurityTaxCategory, TaxType

logger = structlog.get_logger(__name__)


def _pct(rate: Decimal) -> str:
    """Format a decimal rate as a percentage without trailing zeros."""
    return f"{(rate * 100).normalize():f}"


# Re-exported for backwards compatibility; canonical home is vriddhi.tax.types.
__all__ = [
    "SecurityTaxCategory",
    "TaxType",
    "TaxCalculation",
    "TaxClassifier",
]


@dataclass
class TaxCalculation:
    """Result of tax calculation for a capital gain."""

    tax_type: TaxType
    security_category: SecurityTaxCategory
    holding_period_days: int
    holding_period_months: int
    gross_gain: Decimal
    exemption_used: Decimal
    taxable_gain: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    surcharge: Decimal
    cess: Decimal
    total_tax: Decimal
    effective_rate: Decimal
    notes: list[str]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "tax_type": self.tax_type.value,
            "security_category": self.security_category.value,
            "holding_period_days": self.holding_period_days,
            "holding_period_months": self.holding_period_months,
            "gross_gain": str(self.gross_gain),
            "exemption_used": str(self.exemption_used),
            "taxable_gain": str(self.taxable_gain),
            "tax_rate": str(self.tax_rate),
            "tax_amount": str(self.tax_amount),
            "surcharge": str(self.surcharge),
            "cess": str(self.cess),
            "total_tax": str(self.total_tax),
            "effective_rate": str(self.effective_rate),
            "notes": self.notes,
        }


class TaxClassifier:
    """
    Tax classifier for Indian capital gains.

    Every rate, exemption limit and holding period is resolved by date of
    transfer via :mod:`vriddhi.tax.rules`. A portfolio sold across the
    2024-07-23 boundary is taxed under two different regimes, correctly, by the
    same classifier instance.

    The LTCG exemption is tracked per financial year on the instance, so callers
    computing a full-year liability should feed sales in chronological order and
    call :meth:`reset_exemption_tracking` between financial years.
    """

    #: Date when specified mutual fund (s.50AA) rules took effect.
    DEBT_RULE_CHANGE_DATE = rules.DEBT_MF_SLAB_ONLY_FROM

    def __init__(
        self,
        ltcg_exemption_limit: Decimal | None = None,
        user_slab_rate: Decimal | None = None,
    ):
        """
        Initialize tax classifier.

        Args:
            ltcg_exemption_limit: Override the statutory LTCG exemption. Leave
                as None in production -- the limit is regime-dependent and
                resolves from the transfer date. Intended for tests only.
            user_slab_rate: User's income tax slab rate for debt/other taxation
        """
        self._exemption_override = ltcg_exemption_limit
        self.user_slab_rate = user_slab_rate or Decimal("0.30")  # Default 30% slab
        self.ltcg_exemption_used_ytd = Decimal("0")
        self.logger = logger.bind(component="TaxClassifier")

    def reset_exemption_tracking(self) -> None:
        """Reset exemption tracking for new financial year."""
        self.ltcg_exemption_used_ytd = Decimal("0")

    def ltcg_exemption_for(self, transfer_date: date) -> Decimal:
        """LTCG exemption applicable to a transfer on ``transfer_date``."""
        if self._exemption_override is not None:
            return self._exemption_override
        return rules.equity_ltcg_exemption(transfer_date)

    def get_holding_period_for_ltcg(
        self,
        category: SecurityTaxCategory,
        transfer_date: date | None = None,
    ) -> int:
        """
        Get required holding period for LTCG in months.

        Args:
            category: Security tax category
            transfer_date: Date of transfer; holding periods changed on
                2024-07-23. Defaults to today.

        Returns:
            Holding period in months
        """
        regime = rules.resolve_regime(transfer_date or date.today())
        return rules.required_holding_months(category, regime)

    def classify_gain(
        self,
        security_category: SecurityTaxCategory,
        purchase_date: date,
        sale_date: date,
    ) -> TaxType:
        """
        Classify a gain as STCG or LTCG.

        Args:
            security_category: Type of security
            purchase_date: Date of purchase
            sale_date: Date of sale

        Returns:
            Tax type classification
        """
        # Calendar-accurate: an asset bought 2024-01-15 turns long-term on
        # 2025-01-15, not after an approximate 360-day year.
        is_long_term = rules.is_long_term(security_category, purchase_date, sale_date)

        # Equity-oriented securities
        if security_category in {
            SecurityTaxCategory.LISTED_EQUITY,
            SecurityTaxCategory.EQUITY_MF,
            SecurityTaxCategory.EQUITY_ETF,
            SecurityTaxCategory.HYBRID_MF_EQUITY,
            SecurityTaxCategory.REIT,
            SecurityTaxCategory.INVIT,
        }:
            return TaxType.LTCG_EQUITY if is_long_term else TaxType.STCG_EQUITY

        # Debt securities
        if security_category in {
            SecurityTaxCategory.DEBT_MF,
            SecurityTaxCategory.DEBT_ETF,
            SecurityTaxCategory.HYBRID_MF_DEBT,
            SecurityTaxCategory.LIQUID_MF,
        }:
            if rules.is_slab_only_debt(security_category, purchase_date):
                # s.50AA: specified mutual funds are always short-term.
                return TaxType.STCG_DEBT
            return TaxType.LTCG_DEBT if is_long_term else TaxType.STCG_DEBT

        # Gold
        if security_category in {
            SecurityTaxCategory.GOLD_ETF,
            SecurityTaxCategory.GOLD_MF,
        }:
            return TaxType.LTCG_OTHER if is_long_term else TaxType.STCG_OTHER

        # SGBs have special treatment (exempt if held to maturity)
        if security_category == SecurityTaxCategory.SGS:
            return TaxType.EXEMPT if is_long_term else TaxType.STCG_OTHER

        # Government securities
        if security_category in {
            SecurityTaxCategory.GSEC,
            SecurityTaxCategory.SDL,
            SecurityTaxCategory.TBILL,
        }:
            return TaxType.LTCG_DEBT if is_long_term else TaxType.STCG_DEBT

        # Unlisted equity
        if security_category == SecurityTaxCategory.UNLISTED_EQUITY:
            return TaxType.LTCG_OTHER if is_long_term else TaxType.STCG_OTHER

        # Foreign equity
        if security_category == SecurityTaxCategory.FOREIGN_EQUITY:
            return TaxType.LTCG_OTHER if is_long_term else TaxType.STCG_OTHER

        return TaxType.STCG_OTHER

    def compute_tax(
        self,
        gain: Decimal,
        tax_type: TaxType,
        security_category: SecurityTaxCategory,
        holding_days: int,
        sale_date: date,
        apply_exemption: bool = True,
        track_exemption: bool = True,
        surcharge_rate: Decimal | None = None,
    ) -> TaxCalculation:
        """
        Compute tax on a capital gain.

        Args:
            gain: Capital gain amount (can be negative for loss)
            tax_type: Classification (STCG/LTCG)
            security_category: Security category
            holding_days: Days held
            sale_date: Date of transfer. Determines which regime's rates apply --
                a transfer on 2024-07-22 is taxed differently from one on
                2024-07-23.
            apply_exemption: Whether to apply LTCG exemption
            track_exemption: Whether to track exemption usage for YTD
            surcharge_rate: Applicable surcharge rate, if known. Capped at the
                statutory ceiling for special-rate gains. Defaults to zero,
                which understates liability for high-income taxpayers.

        Returns:
            TaxCalculation with full breakdown
        """
        notes = []
        regime = rules.resolve_regime(sale_date)
        # Recover the purchase date so months can be counted on the calendar
        # rather than in approximate 30-day blocks.
        purchase_date = sale_date - timedelta(days=holding_days)
        holding_months = rules.holding_period_months(purchase_date, sale_date)

        # Handle losses
        if gain <= 0:
            return TaxCalculation(
                tax_type=tax_type,
                security_category=security_category,
                holding_period_days=holding_days,
                holding_period_months=holding_months,
                gross_gain=gain,
                exemption_used=Decimal("0"),
                taxable_gain=Decimal("0"),
                tax_rate=Decimal("0"),
                tax_amount=Decimal("0"),
                surcharge=Decimal("0"),
                cess=Decimal("0"),
                total_tax=Decimal("0"),
                effective_rate=Decimal("0"),
                notes=["Capital loss - no tax applicable"],
            )

        exemption_used = Decimal("0")
        taxable_gain = gain
        tax_rate = Decimal("0")

        # Determine tax rate and apply exemptions. All rates come from the
        # regime in force on the date of transfer.
        if tax_type == TaxType.STCG_EQUITY:
            tax_rate = regime.stcg_equity_rate
            notes.append(
                f"Equity STCG taxed at {_pct(tax_rate)}% "
                f"(s.{regime.stcg_section}, {regime.name})"
            )

        elif tax_type == TaxType.LTCG_EQUITY:
            tax_rate = regime.ltcg_equity_rate

            if apply_exemption:
                limit = self.ltcg_exemption_for(sale_date)
                remaining_exemption = max(Decimal("0"), limit - self.ltcg_exemption_used_ytd)
                exemption_used = min(gain, remaining_exemption)
                taxable_gain = gain - exemption_used

                if track_exemption and exemption_used > 0:
                    self.ltcg_exemption_used_ytd += exemption_used

                if exemption_used > 0:
                    notes.append(
                        f"LTCG exemption applied: Rs {exemption_used:,.2f} "
                        f"(annual limit Rs {limit:,.0f})"
                    )

            notes.append(
                f"Equity LTCG taxed at {_pct(tax_rate)}% "
                f"(s.{regime.ltcg_section}, {regime.name})"
            )

        elif tax_type == TaxType.STCG_DEBT:
            tax_rate = self.user_slab_rate
            notes.append(f"Debt STCG taxed at slab rate ({_pct(self.user_slab_rate)}%)")

        elif tax_type == TaxType.LTCG_DEBT:
            tax_rate = regime.ltcg_other_rate
            if regime.indexation_available:
                notes.append(
                    f"Debt LTCG taxed at {_pct(tax_rate)}% with indexation benefit"
                )
            else:
                notes.append(
                    f"Debt LTCG taxed at {_pct(tax_rate)}% "
                    "(indexation withdrawn from 2024-07-23)"
                )

        elif tax_type == TaxType.STCG_OTHER:
            tax_rate = self.user_slab_rate
            notes.append(f"Other STCG taxed at slab rate ({_pct(self.user_slab_rate)}%)")

        elif tax_type == TaxType.LTCG_OTHER:
            tax_rate = regime.ltcg_other_rate
            notes.append(f"Other LTCG taxed at {_pct(tax_rate)}%")

        elif tax_type == TaxType.EXEMPT:
            notes.append("Gain is tax-exempt")
            return TaxCalculation(
                tax_type=tax_type,
                security_category=security_category,
                holding_period_days=holding_days,
                holding_period_months=holding_months,
                gross_gain=gain,
                exemption_used=gain,
                taxable_gain=Decimal("0"),
                tax_rate=Decimal("0"),
                tax_amount=Decimal("0"),
                surcharge=Decimal("0"),
                cess=Decimal("0"),
                total_tax=Decimal("0"),
                effective_rate=Decimal("0"),
                notes=notes,
            )

        # Calculate tax
        tax_amount = (taxable_gain * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Surcharge, capped at the statutory ceiling for special-rate gains.
        # Depends on the taxpayer's total income, so callers must supply it;
        # zero is assumed otherwise.
        if surcharge_rate is not None and surcharge_rate > 0:
            capped = rules.cap_surcharge(surcharge_rate, sale_date)
            surcharge = (tax_amount * capped).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if capped < surcharge_rate:
                notes.append(
                    f"Surcharge capped at {_pct(capped)}% for special-rate gains"
                )
            else:
                notes.append(f"Surcharge: {_pct(capped)}%")
        else:
            surcharge = Decimal("0")

        # Cess is levied on tax plus surcharge.
        cess = ((tax_amount + surcharge) * regime.cess_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        total_tax = tax_amount + surcharge + cess

        # Effective rate
        effective_rate = Decimal("0")
        if gain > 0:
            effective_rate = (total_tax / gain).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        notes.append(f"Health & Education Cess: {_pct(regime.cess_rate)}%")

        return TaxCalculation(
            tax_type=tax_type,
            security_category=security_category,
            holding_period_days=holding_days,
            holding_period_months=holding_months,
            gross_gain=gain,
            exemption_used=exemption_used,
            taxable_gain=taxable_gain,
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            surcharge=surcharge,
            cess=cess,
            total_tax=total_tax,
            effective_rate=effective_rate,
            notes=notes,
        )

    def estimate_tax_on_sale(
        self,
        security_category: SecurityTaxCategory,
        purchase_date: date,
        sale_date: date,
        cost_basis: Decimal,
        sale_proceeds: Decimal,
    ) -> TaxCalculation:
        """
        Estimate tax on a potential sale.

        Args:
            security_category: Type of security
            purchase_date: Original purchase date
            sale_date: Proposed sale date
            cost_basis: Total cost basis
            sale_proceeds: Expected sale proceeds

        Returns:
            TaxCalculation with estimated tax
        """
        gain = sale_proceeds - cost_basis
        holding_days = (sale_date - purchase_date).days
        tax_type = self.classify_gain(security_category, purchase_date, sale_date)

        return self.compute_tax(
            gain=gain,
            tax_type=tax_type,
            security_category=security_category,
            holding_days=holding_days,
            sale_date=sale_date,
            apply_exemption=True,
            track_exemption=False,  # Don't track for estimates
        )

    def get_category_from_symbol(self, symbol: str) -> SecurityTaxCategory:
        """
        Infer security category from symbol.

        This is a heuristic - actual classification should come from
        master data.

        Args:
            symbol: Security symbol

        Returns:
            Inferred security category
        """
        symbol_upper = symbol.upper()

        # ETFs
        if "ETF" in symbol_upper or "BEES" in symbol_upper:
            if "GOLD" in symbol_upper or "GOLDBEES" in symbol_upper:
                return SecurityTaxCategory.GOLD_ETF
            elif "LIQUID" in symbol_upper or "LIQUIDBEES" in symbol_upper:
                return SecurityTaxCategory.LIQUID_MF
            elif any(x in symbol_upper for x in ["NIFTYBEES", "BANKBEES", "JUNIORBEES"]):
                return SecurityTaxCategory.EQUITY_ETF
            else:
                return SecurityTaxCategory.EQUITY_ETF

        # REITs and InvITs
        if any(x in symbol_upper for x in ["EMBASSY", "MINDSPACE", "BROOKFIELD"]):
            return SecurityTaxCategory.REIT
        if any(x in symbol_upper for x in ["POWERGRID", "IIFL", "INDIGRID"]):
            return SecurityTaxCategory.INVIT

        # SGBs
        if "SGBMAR" in symbol_upper or "SGB" in symbol_upper:
            return SecurityTaxCategory.SGS

        # Default to listed equity
        return SecurityTaxCategory.LISTED_EQUITY

    def get_exemption_status(self, as_of: date | None = None) -> dict:
        """
        Get current LTCG exemption usage status.

        Args:
            as_of: Date whose regime sets the exemption limit. Defaults to today.
        """
        limit = self.ltcg_exemption_for(as_of or date.today())
        remaining = max(Decimal("0"), limit - self.ltcg_exemption_used_ytd)
        utilization = (
            (self.ltcg_exemption_used_ytd / limit * 100).quantize(Decimal("0.01"))
            if limit > 0
            else Decimal("0")
        )
        return {
            "total_exemption_limit": str(limit),
            "exemption_used_ytd": str(self.ltcg_exemption_used_ytd),
            "exemption_remaining": str(remaining),
            "utilization_percentage": str(utilization),
        }

    def summarize_tax_rules(
        self,
        security_category: SecurityTaxCategory,
        as_of: date | None = None,
    ) -> dict:
        """
        Get tax rules summary for a security category.

        Args:
            security_category: Security category
            as_of: Date whose regime should be described. Defaults to today.

        Returns:
            Dictionary with applicable rules
        """
        as_of = as_of or date.today()
        regime = rules.resolve_regime(as_of)
        holding_period = self.get_holding_period_for_ltcg(security_category, as_of)

        summary = {
            "security_category": security_category.value,
            "ltcg_holding_period_months": holding_period,
            "regime": regime.name,
            "as_of": as_of.isoformat(),
        }

        if security_category in {
            SecurityTaxCategory.LISTED_EQUITY,
            SecurityTaxCategory.EQUITY_MF,
            SecurityTaxCategory.EQUITY_ETF,
            SecurityTaxCategory.HYBRID_MF_EQUITY,
        }:
            summary.update(
                {
                    "stcg_rate": f"{_pct(regime.stcg_equity_rate)}%",
                    "ltcg_rate": f"{_pct(regime.ltcg_equity_rate)}%",
                    "ltcg_exemption": f"Rs {self.ltcg_exemption_for(as_of):,.0f}",
                    "grandfathering": "Applicable for pre-31-Jan-2018 purchases",
                    "indexation": "Not applicable",
                    "section": f"s.{regime.stcg_section} / s.{regime.ltcg_section}",
                }
            )
        elif security_category in {
            SecurityTaxCategory.DEBT_MF,
            SecurityTaxCategory.DEBT_ETF,
            SecurityTaxCategory.LIQUID_MF,
        }:
            indexation = (
                "Only for pre-Apr-2023 purchases"
                if regime.indexation_available
                else "Withdrawn from 2024-07-23"
            )
            summary.update(
                {
                    "stcg_rate": "As per income tax slab",
                    "ltcg_rate": (
                        f"As per slab (units acquired on/after 1-Apr-2023) / "
                        f"{_pct(regime.ltcg_other_rate)}% otherwise"
                    ),
                    "ltcg_exemption": "Not applicable",
                    "grandfathering": "Not applicable",
                    "indexation": indexation,
                    "note": (
                        "Specified mutual funds (s.50AA) acquired on/after "
                        "1-Apr-2023 have no long-term benefit"
                    ),
                }
            )
        elif security_category == SecurityTaxCategory.SGS:
            summary.update(
                {
                    "stcg_rate": "As per income tax slab",
                    "ltcg_rate": "Exempt if held to maturity",
                    "ltcg_exemption": "Full exemption at maturity",
                    "grandfathering": "Not applicable",
                    "indexation": "Available for premature redemption",
                }
            )

        return summary
