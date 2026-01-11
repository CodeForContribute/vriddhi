"""
Tax Classification for Indian Capital Gains.

Implements STCG/LTCG classification rules for different security types
with correct tax rates for FY 2024-25.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Optional

import structlog

logger = structlog.get_logger(__name__)


class TaxType(Enum):
    """Tax classification types."""

    STCG_EQUITY = "stcg_equity"  # 15% flat
    LTCG_EQUITY = "ltcg_equity"  # 10% above exemption
    STCG_DEBT = "stcg_debt"  # Slab rate
    LTCG_DEBT = "ltcg_debt"  # Slab rate (post Apr 2023)
    STCG_OTHER = "stcg_other"  # Slab rate
    LTCG_OTHER = "ltcg_other"  # 20% with indexation (legacy)
    EXEMPT = "exempt"  # No tax


class SecurityTaxCategory(Enum):
    """Security categories for tax treatment."""

    # Equity and equity-oriented
    LISTED_EQUITY = "listed_equity"  # Direct stocks on NSE/BSE
    EQUITY_MF = "equity_mf"  # Equity mutual funds (>65% equity)
    EQUITY_ETF = "equity_etf"  # Equity ETFs
    HYBRID_MF_EQUITY = "hybrid_mf_equity"  # Hybrid funds (>=65% equity)

    # Debt and debt-oriented
    DEBT_MF = "debt_mf"  # Debt mutual funds
    DEBT_ETF = "debt_etf"  # Debt ETFs (like Bharat Bond)
    HYBRID_MF_DEBT = "hybrid_mf_debt"  # Hybrid funds (<65% equity)
    LIQUID_MF = "liquid_mf"  # Liquid/money market funds

    # Special categories
    GOLD_ETF = "gold_etf"  # Gold ETFs
    GOLD_MF = "gold_mf"  # Gold mutual funds
    REIT = "reit"  # Real Estate Investment Trusts
    INVIT = "invit"  # Infrastructure Investment Trusts
    SGS = "sgs"  # Sovereign Gold Bonds

    # Government securities
    GSEC = "gsec"  # Government securities
    SDL = "sdl"  # State development loans
    TBILL = "tbill"  # Treasury bills

    # Other
    UNLISTED_EQUITY = "unlisted_equity"  # Pre-IPO, unlisted shares
    FOREIGN_EQUITY = "foreign_equity"  # US stocks, etc.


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

    Implements rules as per Income Tax Act for FY 2024-25.

    Tax Rates (FY 2024-25):
    - Equity STCG: 15% (holding < 12 months)
    - Equity LTCG: 10% above Rs 1.25 lakh exemption (holding >= 12 months)
    - Debt MF (purchased after Apr 1, 2023): Taxed at slab rate, no LTCG benefit
    - Debt MF (purchased before Apr 1, 2023): LTCG 20% with indexation if held > 36 months
    """

    # Holding periods for LTCG eligibility (in months)
    EQUITY_LTCG_HOLDING = 12
    DEBT_LTCG_HOLDING = 36  # Pre-2023 rule
    UNLISTED_LTCG_HOLDING = 24
    GOLD_LTCG_HOLDING = 36

    # Tax rates (FY 2024-25)
    EQUITY_STCG_RATE = Decimal("0.15")  # 15%
    EQUITY_LTCG_RATE = Decimal("0.10")  # 10%
    DEBT_LTCG_RATE = Decimal("0.20")  # 20% with indexation (pre-2023 purchases)

    # Exemption limit for LTCG (Rs 1.25 lakh for FY 2024-25)
    LTCG_EXEMPTION_LIMIT = Decimal("125000")

    # Date when debt MF rules changed
    DEBT_RULE_CHANGE_DATE = date(2023, 4, 1)

    # Cess rate
    CESS_RATE = Decimal("0.04")  # 4% health and education cess

    def __init__(
        self,
        ltcg_exemption_limit: Optional[Decimal] = None,
        user_slab_rate: Optional[Decimal] = None,
    ):
        """
        Initialize tax classifier.

        Args:
            ltcg_exemption_limit: Override default LTCG exemption (for testing)
            user_slab_rate: User's income tax slab rate for debt taxation
        """
        self.ltcg_exemption = ltcg_exemption_limit or self.LTCG_EXEMPTION_LIMIT
        self.user_slab_rate = user_slab_rate or Decimal("0.30")  # Default 30% slab
        self.ltcg_exemption_used_ytd = Decimal("0")
        self.logger = logger.bind(component="TaxClassifier")

    def reset_exemption_tracking(self) -> None:
        """Reset exemption tracking for new financial year."""
        self.ltcg_exemption_used_ytd = Decimal("0")

    def get_holding_period_for_ltcg(self, category: SecurityTaxCategory) -> int:
        """
        Get required holding period for LTCG in months.

        Args:
            category: Security tax category

        Returns:
            Holding period in months
        """
        equity_categories = {
            SecurityTaxCategory.LISTED_EQUITY,
            SecurityTaxCategory.EQUITY_MF,
            SecurityTaxCategory.EQUITY_ETF,
            SecurityTaxCategory.HYBRID_MF_EQUITY,
            SecurityTaxCategory.REIT,
            SecurityTaxCategory.INVIT,
        }

        gold_categories = {
            SecurityTaxCategory.GOLD_ETF,
            SecurityTaxCategory.GOLD_MF,
        }

        if category in equity_categories:
            return self.EQUITY_LTCG_HOLDING
        elif category in gold_categories:
            return self.GOLD_LTCG_HOLDING
        elif category == SecurityTaxCategory.UNLISTED_EQUITY:
            return self.UNLISTED_LTCG_HOLDING
        else:
            return self.DEBT_LTCG_HOLDING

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
        holding_days = (sale_date - purchase_date).days
        holding_months = holding_days // 30  # Approximate

        required_holding = self.get_holding_period_for_ltcg(security_category)
        is_long_term = holding_months >= required_holding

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

        # Debt securities (post Apr 2023)
        if security_category in {
            SecurityTaxCategory.DEBT_MF,
            SecurityTaxCategory.DEBT_ETF,
            SecurityTaxCategory.HYBRID_MF_DEBT,
            SecurityTaxCategory.LIQUID_MF,
        }:
            if purchase_date >= self.DEBT_RULE_CHANGE_DATE:
                # New rule: Always taxed at slab rate
                return TaxType.STCG_DEBT
            else:
                # Old rule: LTCG with indexation if held > 36 months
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
        apply_exemption: bool = True,
        track_exemption: bool = True,
    ) -> TaxCalculation:
        """
        Compute tax on a capital gain.

        Args:
            gain: Capital gain amount (can be negative for loss)
            tax_type: Classification (STCG/LTCG)
            security_category: Security category
            holding_days: Days held
            apply_exemption: Whether to apply LTCG exemption
            track_exemption: Whether to track exemption usage for YTD

        Returns:
            TaxCalculation with full breakdown
        """
        notes = []
        holding_months = holding_days // 30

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

        # Determine tax rate and apply exemptions
        if tax_type == TaxType.STCG_EQUITY:
            tax_rate = self.EQUITY_STCG_RATE
            notes.append("Equity STCG taxed at 15%")

        elif tax_type == TaxType.LTCG_EQUITY:
            tax_rate = self.EQUITY_LTCG_RATE

            # Apply Rs 1.25 lakh exemption
            if apply_exemption:
                remaining_exemption = self.ltcg_exemption - self.ltcg_exemption_used_ytd
                exemption_used = min(gain, remaining_exemption)
                taxable_gain = gain - exemption_used

                if track_exemption and exemption_used > 0:
                    self.ltcg_exemption_used_ytd += exemption_used

                if exemption_used > 0:
                    notes.append(
                        f"LTCG exemption applied: Rs {exemption_used:,.2f}"
                    )

            notes.append("Equity LTCG taxed at 10%")

        elif tax_type == TaxType.STCG_DEBT:
            tax_rate = self.user_slab_rate
            notes.append(f"Debt STCG taxed at slab rate ({self.user_slab_rate * 100}%)")

        elif tax_type == TaxType.LTCG_DEBT:
            # Pre-Apr 2023 debt with indexation
            tax_rate = self.DEBT_LTCG_RATE
            notes.append("Debt LTCG taxed at 20% with indexation benefit")

        elif tax_type == TaxType.STCG_OTHER:
            tax_rate = self.user_slab_rate
            notes.append(f"Other STCG taxed at slab rate ({self.user_slab_rate * 100}%)")

        elif tax_type == TaxType.LTCG_OTHER:
            tax_rate = self.DEBT_LTCG_RATE
            notes.append("Other LTCG taxed at 20%")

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
        tax_amount = (taxable_gain * tax_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Calculate cess (4% on tax)
        cess = (tax_amount * self.CESS_RATE).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Surcharge calculation (simplified - actual depends on total income)
        surcharge = Decimal("0")

        total_tax = tax_amount + surcharge + cess

        # Effective rate
        effective_rate = Decimal("0")
        if gain > 0:
            effective_rate = (total_tax / gain).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )

        notes.append(f"Health & Education Cess: 4%")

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

    def get_exemption_status(self) -> dict:
        """Get current LTCG exemption usage status."""
        return {
            "total_exemption_limit": str(self.ltcg_exemption),
            "exemption_used_ytd": str(self.ltcg_exemption_used_ytd),
            "exemption_remaining": str(self.ltcg_exemption - self.ltcg_exemption_used_ytd),
            "utilization_percentage": str(
                (self.ltcg_exemption_used_ytd / self.ltcg_exemption * 100).quantize(
                    Decimal("0.01")
                )
            ),
        }

    def summarize_tax_rules(self, security_category: SecurityTaxCategory) -> dict:
        """
        Get tax rules summary for a security category.

        Args:
            security_category: Security category

        Returns:
            Dictionary with applicable rules
        """
        holding_period = self.get_holding_period_for_ltcg(security_category)

        rules = {
            "security_category": security_category.value,
            "ltcg_holding_period_months": holding_period,
        }

        if security_category in {
            SecurityTaxCategory.LISTED_EQUITY,
            SecurityTaxCategory.EQUITY_MF,
            SecurityTaxCategory.EQUITY_ETF,
            SecurityTaxCategory.HYBRID_MF_EQUITY,
        }:
            rules.update({
                "stcg_rate": "15%",
                "ltcg_rate": "10%",
                "ltcg_exemption": f"Rs {self.ltcg_exemption:,.0f}",
                "grandfathering": "Applicable for pre-31-Jan-2018 purchases",
                "indexation": "Not applicable",
            })
        elif security_category in {
            SecurityTaxCategory.DEBT_MF,
            SecurityTaxCategory.DEBT_ETF,
            SecurityTaxCategory.LIQUID_MF,
        }:
            rules.update({
                "stcg_rate": "As per income tax slab",
                "ltcg_rate": "As per slab (post Apr-2023) / 20% with indexation (pre Apr-2023)",
                "ltcg_exemption": "Not applicable",
                "grandfathering": "Not applicable",
                "indexation": "Only for pre-Apr-2023 purchases",
                "note": "Debt MFs purchased after Apr 1, 2023 have no LTCG benefit",
            })
        elif security_category == SecurityTaxCategory.SGS:
            rules.update({
                "stcg_rate": "As per income tax slab",
                "ltcg_rate": "Exempt if held to maturity",
                "ltcg_exemption": "Full exemption at maturity",
                "grandfathering": "Not applicable",
                "indexation": "Available for premature redemption",
            })

        return rules
