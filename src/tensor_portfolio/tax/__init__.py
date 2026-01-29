"""
Tax Engine for Indian Capital Gains.

Provides comprehensive tax lot tracking, FIFO matching, STCG/LTCG classification,
grandfathering calculations, tax-loss harvesting, and Schedule CG report generation.

Key Features:
- Per-lot tracking with full audit trail
- FIFO (First-In-First-Out) matching for sales
- Automatic STCG/LTCG classification based on holding period
- Jan 31, 2018 grandfathering for equity LTCG
- Tax-loss harvesting opportunity detection
- Tax-aware portfolio rebalancing
- ITR Schedule CG report generation

Tax Rates (FY 2024-25):
- Equity STCG: 15% (holding < 12 months)
- Equity LTCG: 10% above Rs 1.25 lakh exemption (holding >= 12 months)
- Debt MF (post Apr 2023): Taxed at slab rate, no indexation
"""

from tensor_portfolio.tax.classification import (
    SecurityTaxCategory,
    TaxCalculation,
    TaxClassifier,
    TaxType,
)
from tensor_portfolio.tax.fifo import FIFOEngine, FIFOMatch
from tensor_portfolio.tax.grandfathering import GrandfatheredCost, GrandfatheringCalculator
from tensor_portfolio.tax.harvesting import HarvestOpportunity, ReplacementSuggestion, TaxHarvester
from tensor_portfolio.tax.lot_tracker import TaxEvent, TaxLot, TaxLotTracker
from tensor_portfolio.tax.optimizer import TaxAwareOptimizer, TaxOptimizationResult
from tensor_portfolio.tax.reports import CapitalGainsReport, ScheduleCGGenerator

__all__ = [
    # Lot Tracking
    "TaxLot",
    "TaxLotTracker",
    "TaxEvent",
    # FIFO
    "FIFOEngine",
    "FIFOMatch",
    # Classification
    "TaxClassifier",
    "TaxType",
    "SecurityTaxCategory",
    "TaxCalculation",
    # Grandfathering
    "GrandfatheringCalculator",
    "GrandfatheredCost",
    # Harvesting
    "TaxHarvester",
    "HarvestOpportunity",
    "ReplacementSuggestion",
    # Optimizer
    "TaxAwareOptimizer",
    "TaxOptimizationResult",
    # Reports
    "ScheduleCGGenerator",
    "CapitalGainsReport",
]
