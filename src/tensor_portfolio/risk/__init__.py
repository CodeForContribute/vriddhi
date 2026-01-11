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

from tensor_portfolio.risk.regime_detector import (
    RegimeDetector,
    MarketRegime,
    RegimeFeatures,
    RegimePrediction,
    RegimeStatistics,
)
from tensor_portfolio.risk.factor_model import (
    IndianFactorModel,
    FactorExposure,
    FactorReturn,
    FactorRiskDecomposition,
    INDIAN_FACTORS,
)
from tensor_portfolio.risk.covariance import (
    CovarianceEstimator,
    ShrinkageMethod,
    CovarianceResult,
)
from tensor_portfolio.risk.tail_risk import (
    TailRiskCalculator,
    VaRMethod,
    RiskMetrics,
    ExtremeValueAnalysis,
)
from tensor_portfolio.risk.stress_test import (
    StressTester,
    HistoricalScenario,
    StressTestResult,
    INDIAN_CRISIS_SCENARIOS,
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
