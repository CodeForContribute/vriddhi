"""
Risk Models for Indian Portfolio Management.

Provides comprehensive risk analytics including:
- HMM-based market regime detection
- Indian-specific 11-factor model
- Robust covariance estimation
- Tail risk measures (VaR, CVaR)
- Historical stress testing

Key Features:
- Regime-aware risk estimation
- Factor decomposition of portfolio risk
- Multiple covariance shrinkage methods
- Extreme value theory for tail estimation
- Indian market-specific historical scenarios
"""

from vriddhi.risk.covariance import CovarianceEstimator, CovarianceResult, ShrinkageMethod
from vriddhi.risk.factor_model import (
    INDIAN_FACTORS,
    FactorExposure,
    FactorReturn,
    FactorRiskDecomposition,
    IndianFactorModel,
)
from vriddhi.risk.regime_detector import (
    MarketRegime,
    RegimeDetector,
    RegimeFeatures,
    RegimePrediction,
    RegimeStatistics,
)
from vriddhi.risk.stress_test import (
    INDIAN_CRISIS_SCENARIOS,
    HistoricalScenario,
    StressTester,
    StressTestResult,
)
from vriddhi.risk.tail_risk import (
    ExtremeValueAnalysis,
    RiskMetrics,
    TailRiskCalculator,
    VaRMethod,
)

__all__ = [
    # Regime Detection
    "RegimeDetector",
    "MarketRegime",
    "RegimeFeatures",
    "RegimePrediction",
    "RegimeStatistics",
    # Factor Model
    "IndianFactorModel",
    "FactorExposure",
    "FactorReturn",
    "FactorRiskDecomposition",
    "INDIAN_FACTORS",
    # Covariance
    "CovarianceEstimator",
    "ShrinkageMethod",
    "CovarianceResult",
    # Tail Risk
    "TailRiskCalculator",
    "VaRMethod",
    "RiskMetrics",
    "ExtremeValueAnalysis",
    # Stress Testing
    "StressTester",
    "HistoricalScenario",
    "StressTestResult",
    "INDIAN_CRISIS_SCENARIOS",
]
