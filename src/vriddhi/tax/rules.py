"""
Effective-dated rules engine for Indian capital gains.

This module is the SINGLE SOURCE OF TRUTH for capital gains tax rates, exemption
limits, holding periods and statutory section references. No other module in
Vriddhi may hold a rate literal.

Rates are resolved by DATE OF TRANSFER, never by "current financial year". A
portfolio held across 2023-2026 straddles three distinct regimes, and each lot
must be taxed under the regime in force on the day it was sold.

Regimes encoded
---------------
1. Pre Finance (No. 2) Act 2024  (transfers up to 2024-07-22)
   Equity STCG 15%, LTCG 10% above Rs 1,00,000. Three holding-period buckets
   (12 / 24 / 36 months). Indexation available for pre-Apr-2023 debt.

2. Finance (No. 2) Act 2024      (transfers 2024-07-23 to 2026-03-31)
   Equity STCG 20%, LTCG 12.5% above Rs 1,25,000. Holding periods collapsed to
   12 months (listed securities) / 24 months (everything else); the 36-month
   bucket is abolished. Indexation withdrawn.

3. Income-tax Act 2025           (transfers from 2026-04-01)
   Rates and holding periods unchanged from regime 2, but the governing sections
   are renumbered: 111A -> 196, 112 -> 197, 112A -> 198. Reports must cite the
   section in force on the date of transfer.

Sources: Finance (No. 2) Act 2024 (effective 2024-07-23); CBDT FAQs on the new
capital gains regime; Income-tax Act 2025 (effective 2026-04-01).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from vriddhi.tax.types import SecurityTaxCategory

# ---------------------------------------------------------------------------
# Statutory constants that are not regime-dependent
# ---------------------------------------------------------------------------

#: Grandfathering cut-off for equity LTCG under s.112A / s.198.
GRANDFATHERING_DATE = date(2018, 1, 31)

#: From this date, specified mutual funds (s.50AA) are deemed short-term and
#: taxed at slab rate regardless of holding period.
DEBT_MF_SLAB_ONLY_FROM = date(2023, 4, 1)

#: Date the Finance (No. 2) Act 2024 capital gains provisions took effect.
FA2024_EFFECTIVE = date(2024, 7, 23)

#: Date the Income-tax Act 2025 took effect.
ITA2025_EFFECTIVE = date(2026, 4, 1)


@dataclass(frozen=True)
class TaxRegime:
    """A capital gains tax regime in force over a closed or open date range."""

    name: str
    effective_from: date
    effective_to: date | None  # None == still in force

    # Equity (STT-paid listed equity, equity MF, equity ETF, hybrid >=65% equity)
    stcg_equity_rate: Decimal
    ltcg_equity_rate: Decimal
    ltcg_equity_exemption: Decimal

    # Non-equity long-term (gold, unlisted, foreign, pre-Apr-2023 debt)
    ltcg_other_rate: Decimal

    # Holding periods in months, by asset class
    listed_holding_months: int
    unlisted_holding_months: int
    gold_holding_months: int
    debt_holding_months: int
    business_trust_holding_months: int  # REIT / InVIT

    indexation_available: bool

    # Statutory references, for Schedule CG output
    stcg_section: str
    ltcg_section: str

    cess_rate: Decimal
    #: Surcharge on gains taxed under the STCG/LTCG special rates is capped.
    max_surcharge_rate: Decimal

    def contains(self, transfer_date: date) -> bool:
        """Whether a transfer on ``transfer_date`` falls in this regime."""
        if transfer_date < self.effective_from:
            return False
        return self.effective_to is None or transfer_date <= self.effective_to


#: Ordered oldest-first. ``resolve_regime`` scans in reverse.
REGIMES: tuple[TaxRegime, ...] = (
    TaxRegime(
        name="pre-FA2024",
        effective_from=date(1900, 1, 1),
        effective_to=FA2024_EFFECTIVE - relativedelta(days=1),
        stcg_equity_rate=Decimal("0.15"),
        ltcg_equity_rate=Decimal("0.10"),
        ltcg_equity_exemption=Decimal("100000"),
        ltcg_other_rate=Decimal("0.20"),
        listed_holding_months=12,
        unlisted_holding_months=24,
        gold_holding_months=36,
        debt_holding_months=36,
        business_trust_holding_months=36,
        indexation_available=True,
        stcg_section="111A",
        ltcg_section="112A",
        cess_rate=Decimal("0.04"),
        max_surcharge_rate=Decimal("0.15"),
    ),
    TaxRegime(
        name="FA2024",
        effective_from=FA2024_EFFECTIVE,
        effective_to=ITA2025_EFFECTIVE - relativedelta(days=1),
        stcg_equity_rate=Decimal("0.20"),
        ltcg_equity_rate=Decimal("0.125"),
        ltcg_equity_exemption=Decimal("125000"),
        ltcg_other_rate=Decimal("0.125"),
        listed_holding_months=12,
        unlisted_holding_months=24,
        gold_holding_months=24,
        debt_holding_months=24,
        business_trust_holding_months=12,
        indexation_available=False,
        stcg_section="111A",
        ltcg_section="112A",
        cess_rate=Decimal("0.04"),
        max_surcharge_rate=Decimal("0.15"),
    ),
    TaxRegime(
        name="ITA2025",
        effective_from=ITA2025_EFFECTIVE,
        effective_to=None,
        stcg_equity_rate=Decimal("0.20"),
        ltcg_equity_rate=Decimal("0.125"),
        ltcg_equity_exemption=Decimal("125000"),
        ltcg_other_rate=Decimal("0.125"),
        listed_holding_months=12,
        unlisted_holding_months=24,
        gold_holding_months=24,
        debt_holding_months=24,
        business_trust_holding_months=12,
        indexation_available=False,
        stcg_section="196",
        ltcg_section="198",
        cess_rate=Decimal("0.04"),
        max_surcharge_rate=Decimal("0.15"),
    ),
)


def resolve_regime(transfer_date: date) -> TaxRegime:
    """
    Resolve the tax regime in force on the date of transfer.

    Args:
        transfer_date: Date the asset was sold/transferred.

    Returns:
        The applicable :class:`TaxRegime`.

    Raises:
        ValueError: If ``transfer_date`` is not a ``date``.
    """
    if not isinstance(transfer_date, date):
        raise ValueError(f"transfer_date must be a date, got {type(transfer_date)!r}")

    for regime in reversed(REGIMES):
        if regime.contains(transfer_date):
            return regime

    # Unreachable: the oldest regime starts at 1900-01-01.
    raise ValueError(f"No tax regime covers transfer date {transfer_date}")


# ---------------------------------------------------------------------------
# Holding period
# ---------------------------------------------------------------------------

#: Categories treated as listed equity for holding-period purposes.
_EQUITY_CATEGORIES = frozenset(
    {
        SecurityTaxCategory.LISTED_EQUITY,
        SecurityTaxCategory.EQUITY_MF,
        SecurityTaxCategory.EQUITY_ETF,
        SecurityTaxCategory.HYBRID_MF_EQUITY,
    }
)

_BUSINESS_TRUST_CATEGORIES = frozenset(
    {SecurityTaxCategory.REIT, SecurityTaxCategory.INVIT}
)

_GOLD_CATEGORIES = frozenset(
    {SecurityTaxCategory.GOLD_ETF, SecurityTaxCategory.GOLD_MF}
)

_DEBT_CATEGORIES = frozenset(
    {
        SecurityTaxCategory.DEBT_MF,
        SecurityTaxCategory.DEBT_ETF,
        SecurityTaxCategory.HYBRID_MF_DEBT,
        SecurityTaxCategory.LIQUID_MF,
        SecurityTaxCategory.GSEC,
        SecurityTaxCategory.SDL,
        SecurityTaxCategory.TBILL,
    }
)


def holding_period_days(purchase_date: date, sale_date: date) -> int:
    """Exact number of days an asset was held."""
    return (sale_date - purchase_date).days


def holding_period_months(purchase_date: date, sale_date: date) -> int:
    """
    Completed calendar months between purchase and sale.

    Uses true calendar arithmetic. Never approximate with ``days // 30`` -- that
    treats a year as 360 days and misclassifies every lot sold 360-365 days
    after purchase as long-term when it is in fact short-term.
    """
    delta = relativedelta(sale_date, purchase_date)
    return delta.years * 12 + delta.months


def required_holding_months(
    category: SecurityTaxCategory,
    regime: TaxRegime,
) -> int:
    """Months an asset of this category must be held to qualify as long-term."""
    if category in _EQUITY_CATEGORIES:
        return regime.listed_holding_months
    if category in _BUSINESS_TRUST_CATEGORIES:
        return regime.business_trust_holding_months
    if category in _GOLD_CATEGORIES:
        return regime.gold_holding_months
    if category in _DEBT_CATEGORIES:
        return regime.debt_holding_months
    if category == SecurityTaxCategory.UNLISTED_EQUITY:
        return regime.unlisted_holding_months
    # Sovereign gold bonds, foreign equity and anything unrecognised fall to the
    # general "other assets" bucket.
    return regime.unlisted_holding_months


def is_long_term(
    category: SecurityTaxCategory,
    purchase_date: date,
    sale_date: date,
) -> bool:
    """
    Whether a lot qualifies for long-term treatment.

    The threshold is a calendar date, not a day count: an asset bought on
    2024-01-15 becomes long-term on 2025-01-15, not after 360 days.
    """
    regime = resolve_regime(sale_date)
    months = required_holding_months(category, regime)
    threshold = purchase_date + relativedelta(months=months)
    return sale_date >= threshold


def days_until_long_term(
    category: SecurityTaxCategory,
    purchase_date: date,
    as_of: date,
) -> int | None:
    """Days remaining until long-term status, or ``None`` if already long-term."""
    if is_long_term(category, purchase_date, as_of):
        return None
    regime = resolve_regime(as_of)
    months = required_holding_months(category, regime)
    threshold = purchase_date + relativedelta(months=months)
    return (threshold - as_of).days


# ---------------------------------------------------------------------------
# Specified mutual funds (s.50AA)
# ---------------------------------------------------------------------------


def is_slab_only_debt(
    category: SecurityTaxCategory,
    purchase_date: date,
) -> bool:
    """
    Whether a holding is a "specified mutual fund" deemed short-term.

    Units of debt-oriented mutual funds acquired on or after 2023-04-01 are
    always taxed at slab rate with no long-term benefit, however long they are
    held.
    """
    debt_mf_categories = {
        SecurityTaxCategory.DEBT_MF,
        SecurityTaxCategory.DEBT_ETF,
        SecurityTaxCategory.HYBRID_MF_DEBT,
        SecurityTaxCategory.LIQUID_MF,
    }
    return category in debt_mf_categories and purchase_date >= DEBT_MF_SLAB_ONLY_FROM


# ---------------------------------------------------------------------------
# Rate lookup
# ---------------------------------------------------------------------------


def equity_stcg_rate(transfer_date: date) -> Decimal:
    """Equity STCG rate in force on the date of transfer."""
    return resolve_regime(transfer_date).stcg_equity_rate


def equity_ltcg_rate(transfer_date: date) -> Decimal:
    """Equity LTCG rate in force on the date of transfer."""
    return resolve_regime(transfer_date).ltcg_equity_rate


def equity_ltcg_exemption(transfer_date: date) -> Decimal:
    """Annual equity LTCG exemption in force on the date of transfer."""
    return resolve_regime(transfer_date).ltcg_equity_exemption


def other_ltcg_rate(transfer_date: date) -> Decimal:
    """Non-equity LTCG rate in force on the date of transfer."""
    return resolve_regime(transfer_date).ltcg_other_rate


def cap_surcharge(surcharge_rate: Decimal, transfer_date: date) -> Decimal:
    """
    Cap a surcharge rate at the statutory ceiling for special-rate gains.

    Surcharge on gains charged under the STCG/LTCG special rates is capped
    (currently 15%) even where the taxpayer's total income would otherwise
    attract a higher rate.
    """
    return min(surcharge_rate, resolve_regime(transfer_date).max_surcharge_rate)
