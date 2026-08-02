"""
Shared enumerations for the tax engine.

These live in their own module so that :mod:`vriddhi.tax.rules` (the rate
source of truth) and :mod:`vriddhi.tax.classification` (which consumes rates)
can both import them without a circular dependency.

Note: no tax rate appears here. Rates are regime-dependent and resolve through
:mod:`vriddhi.tax.rules` by date of transfer.
"""

from enum import Enum


class TaxType(Enum):
    """Tax classification types.

    Rates are not fixed to these members -- an equity STCG transfer is taxed at
    15% before 2024-07-23 and 20% on or after it. Resolve via
    ``vriddhi.tax.rules.resolve_regime(transfer_date)``.
    """

    STCG_EQUITY = "stcg_equity"  # Special rate (s.111A / s.196)
    LTCG_EQUITY = "ltcg_equity"  # Special rate above exemption (s.112A / s.198)
    STCG_DEBT = "stcg_debt"  # Slab rate
    LTCG_DEBT = "ltcg_debt"  # Special rate; indexation only pre-FA2024
    STCG_OTHER = "stcg_other"  # Slab rate
    LTCG_OTHER = "ltcg_other"  # Special rate (s.112 / s.197)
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
