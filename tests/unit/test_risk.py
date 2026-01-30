"""
Unit tests for Risk Analysis modules.

Tests VaR, CVaR, regime detection, and other risk metrics
used for portfolio risk assessment.
"""

import numpy as np
import pytest

from tensor_portfolio.risk.covariance import CovarianceEstimator, CovarianceResult, ShrinkageMethod
from tensor_portfolio.risk.regime_detector import MarketRegime, RegimeDetector, RegimeFeatures
from tensor_portfolio.risk.tail_risk import RiskMetrics, TailRiskCalculator, VaRMethod


class TestTailRiskCalculator:
    """Test TailRiskCalculator class."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample returns for testing."""
        np.random.seed(42)
        # Generate returns with some fat tails
        n_samples = 500
        returns = np.concatenate(
            [
                np.random.normal(0.0005, 0.015, n_samples - 20),  # Normal returns
                np.random.normal(-0.05, 0.03, 10),  # Crash returns
                np.random.normal(0.04, 0.02, 10),  # Rally returns
            ]
        )
        return returns

    @pytest.fixture
    def calculator(self):
        """Create calculator instance."""
        return TailRiskCalculator(confidence_level=0.95, method=VaRMethod.HISTORICAL)

    def test_var_historical(self, calculator, sample_returns):
        """Test Historical VaR calculation."""
        var_95 = calculator.calculate_var(
            sample_returns, confidence=0.95, method=VaRMethod.HISTORICAL
        )

        assert isinstance(var_95, float)
        assert var_95 > 0  # VaR is returned as positive (loss)

    def test_var_parametric(self, calculator, sample_returns):
        """Test Parametric (Gaussian) VaR calculation."""
        var_95 = calculator.calculate_var(
            sample_returns, confidence=0.95, method=VaRMethod.PARAMETRIC_NORMAL
        )

        assert isinstance(var_95, float)
        assert var_95 > 0

    def test_var_cornish_fisher(self, calculator, sample_returns):
        """Test Cornish-Fisher VaR (accounts for skewness/kurtosis)."""
        var_95 = calculator.calculate_var(
            sample_returns, confidence=0.95, method=VaRMethod.CORNISH_FISHER
        )

        assert isinstance(var_95, float)
        assert var_95 >= 0

    def test_cvar(self, calculator, sample_returns):
        """Test Conditional VaR (Expected Shortfall)."""
        cvar_95 = calculator.calculate_cvar(sample_returns, confidence=0.95)
        var_95 = calculator.calculate_var(sample_returns, confidence=0.95)

        assert isinstance(cvar_95, float)
        assert cvar_95 > 0
        # CVaR should be at least as extreme as VaR
        assert cvar_95 >= var_95

    def test_var_different_confidence_levels(self, calculator, sample_returns):
        """Test VaR at different confidence levels."""
        var_90 = calculator.calculate_var(sample_returns, confidence=0.90)
        var_95 = calculator.calculate_var(sample_returns, confidence=0.95)
        var_99 = calculator.calculate_var(sample_returns, confidence=0.99)

        # Higher confidence = more extreme VaR
        assert var_99 >= var_95 >= var_90

    def test_risk_metrics_calculation(self, calculator, sample_returns):
        """Test comprehensive risk metrics calculation."""
        metrics = calculator.calculate_risk_metrics(sample_returns)

        assert isinstance(metrics, RiskMetrics)
        assert metrics.var_95 > 0
        assert metrics.cvar_95 >= metrics.var_95
        assert metrics.max_drawdown >= 0
        assert metrics.volatility > 0

    def test_risk_metrics_dataclass(self, sample_returns):
        """Test RiskMetrics dataclass creation."""
        calculator = TailRiskCalculator()

        metrics = calculator.calculate_risk_metrics(sample_returns)

        assert metrics.var_95 > 0
        assert metrics.cvar_95 >= metrics.var_95
        assert metrics.max_drawdown >= 0
        assert metrics.volatility > 0


class TestCovarianceEstimator:
    """Test CovarianceEstimator class."""

    @pytest.fixture
    def multi_asset_returns(self):
        """Generate multi-asset return data."""
        np.random.seed(42)
        n_samples = 252
        n_assets = 5

        # Create correlated returns
        true_cov = np.array(
            [
                [0.04, 0.02, 0.01, 0.015, 0.01],
                [0.02, 0.05, 0.015, 0.02, 0.012],
                [0.01, 0.015, 0.03, 0.01, 0.008],
                [0.015, 0.02, 0.01, 0.045, 0.015],
                [0.01, 0.012, 0.008, 0.015, 0.035],
            ]
        )

        returns = np.random.multivariate_normal(
            mean=np.zeros(n_assets),
            cov=true_cov / 252,
            size=n_samples,
        )
        return returns

    @pytest.fixture
    def estimator(self):
        """Create covariance estimator."""
        return CovarianceEstimator(method=ShrinkageMethod.LEDOIT_WOLF)

    def test_sample_covariance(self, estimator, multi_asset_returns):
        """Test sample covariance estimation."""
        result = estimator.estimate(multi_asset_returns, method=ShrinkageMethod.SAMPLE)

        assert isinstance(result, CovarianceResult)
        assert result.covariance.shape == (5, 5)
        # Should be symmetric
        assert np.allclose(result.covariance, result.covariance.T)
        # Should be positive semi-definite
        eigenvalues = np.linalg.eigvalsh(result.covariance)
        assert np.all(eigenvalues >= -1e-10)

    def test_ledoit_wolf_shrinkage(self, estimator, multi_asset_returns):
        """Test Ledoit-Wolf shrinkage estimation."""
        result = estimator.estimate(multi_asset_returns, method=ShrinkageMethod.LEDOIT_WOLF)

        assert result.covariance.shape == (5, 5)
        assert 0 <= result.shrinkage_intensity <= 1

    def test_oas_shrinkage(self, estimator, multi_asset_returns):
        """Test Oracle Approximating Shrinkage estimation."""
        result = estimator.estimate(multi_asset_returns, method=ShrinkageMethod.OAS)

        assert result.covariance.shape == (5, 5)
        # OAS should produce well-conditioned matrix
        condition_number = np.linalg.cond(result.covariance)
        assert condition_number < 1e6

    def test_exponential_weighting(self, estimator, multi_asset_returns):
        """Test exponentially weighted covariance."""
        result = estimator.estimate(
            multi_asset_returns, method=ShrinkageMethod.EXPONENTIAL, halflife=60
        )

        assert result.covariance.shape == (5, 5)

    def test_correlation_matrix(self, estimator, multi_asset_returns):
        """Test correlation matrix extraction."""
        result = estimator.estimate(multi_asset_returns, method=ShrinkageMethod.SAMPLE)
        correlation = result.correlation

        # Diagonal should be 1
        assert np.allclose(np.diag(correlation), 1.0)
        # Off-diagonal should be in [-1, 1] (with small tolerance for floating point)
        assert np.all(correlation >= -1.0 - 1e-10)
        assert np.all(correlation <= 1.0 + 1e-10)


class TestRegimeDetector:
    """Test RegimeDetector class."""

    @pytest.fixture
    def market_features(self):
        """Generate market features with different regimes."""
        np.random.seed(42)
        n_samples = 250

        # Create feature data simulating different regimes
        features = []
        for _i in range(n_samples):
            feature = RegimeFeatures(
                nifty_volatility_20d=0.15 + np.random.normal(0, 0.05),
                india_vix=18.0 + np.random.normal(0, 5),
                vix_percentile=50.0 + np.random.normal(0, 20),
                fii_flow_5d=np.random.normal(0, 1),
                dii_flow_5d=np.random.normal(0, 1),
                net_flow_5d=np.random.normal(0, 1.5),
                advance_decline_ratio=1.0 + np.random.normal(0, 0.3),
                percent_above_200dma=50.0 + np.random.normal(0, 15),
                sector_dispersion=0.02 + np.random.normal(0, 0.01),
                nifty_sp500_correlation=0.6 + np.random.normal(0, 0.15),
                inr_usd_change_5d=np.random.normal(0, 0.02),
                crude_change_5d=np.random.normal(0, 0.05),
                nifty_return_20d=0.01 + np.random.normal(0, 0.03),
                nifty_return_60d=0.03 + np.random.normal(0, 0.06),
            )
            features.append(feature)
        return features

    @pytest.fixture
    def detector(self):
        """Create regime detector."""
        return RegimeDetector(n_regimes=5, random_state=42)

    def test_detector_initialization(self, detector):
        """Test detector initialization."""
        assert detector.n_regimes == 5
        assert not detector.is_fitted

    def test_rule_based_prediction(self, detector):
        """Test rule-based regime prediction (without HMM fitting)."""
        # Create a bull market feature set
        bull_features = RegimeFeatures(
            nifty_volatility_20d=0.12,
            india_vix=15.0,
            vix_percentile=30.0,
            fii_flow_5d=0.5,
            dii_flow_5d=0.3,
            net_flow_5d=0.8,
            advance_decline_ratio=1.3,
            percent_above_200dma=65.0,
            sector_dispersion=0.015,
            nifty_sp500_correlation=0.55,
            inr_usd_change_5d=-0.005,
            crude_change_5d=0.01,
            nifty_return_20d=0.03,
            nifty_return_60d=0.08,
        )

        prediction = detector.predict_regime(bull_features)

        assert prediction.regime in list(MarketRegime)
        assert 0 <= prediction.probability <= 1
        assert prediction.confidence in ["high", "medium", "low"]

    def test_crisis_detection(self, detector):
        """Test crisis regime detection."""
        # Create crisis features (high VIX, negative returns)
        crisis_features = RegimeFeatures(
            nifty_volatility_20d=0.40,
            india_vix=40.0,
            vix_percentile=95.0,
            fii_flow_5d=-2.0,
            dii_flow_5d=1.0,
            net_flow_5d=-1.0,
            advance_decline_ratio=0.5,
            percent_above_200dma=25.0,
            sector_dispersion=0.04,
            nifty_sp500_correlation=0.85,
            inr_usd_change_5d=0.03,
            crude_change_5d=-0.10,
            nifty_return_20d=-0.15,
            nifty_return_60d=-0.25,
        )

        prediction = detector.predict_regime(crisis_features)

        assert prediction.regime == MarketRegime.CRISIS

    def test_market_regime_enum(self):
        """Test MarketRegime enum properties."""
        bull_regime = MarketRegime.BULL_LOW_VOL

        assert bull_regime.display_name == "Bull Market (Low Volatility)"
        assert bull_regime.risk_level == "Low"
        assert bull_regime.recommended_equity_allocation == 0.80

    def test_regime_features_to_array(self):
        """Test RegimeFeatures conversion to array."""
        features = RegimeFeatures(
            nifty_volatility_20d=0.15,
            india_vix=18.0,
            vix_percentile=50.0,
            fii_flow_5d=0.0,
            dii_flow_5d=0.0,
            net_flow_5d=0.0,
            advance_decline_ratio=1.0,
            percent_above_200dma=50.0,
            sector_dispersion=0.02,
            nifty_sp500_correlation=0.6,
            inr_usd_change_5d=0.0,
            crude_change_5d=0.0,
            nifty_return_20d=0.01,
            nifty_return_60d=0.03,
        )

        arr = features.to_array()

        assert isinstance(arr, np.ndarray)
        assert len(arr) == 14  # 14 features


class TestPortfolioRisk:
    """Test portfolio-level risk calculations."""

    @pytest.fixture
    def portfolio_data(self):
        """Generate portfolio data for testing."""
        np.random.seed(42)
        n_samples = 252
        n_assets = 4

        returns = np.random.multivariate_normal(
            mean=[0.0005, 0.0004, 0.0003, 0.0006],
            cov=np.eye(n_assets) * 0.0004,
            size=n_samples,
        )
        weights = np.array([0.3, 0.3, 0.2, 0.2])
        return returns, weights

    def test_portfolio_var(self, portfolio_data):
        """Test portfolio VaR calculation."""
        returns, weights = portfolio_data
        portfolio_returns = returns @ weights

        calculator = TailRiskCalculator()
        var_95 = calculator.calculate_var(portfolio_returns, confidence=0.95)

        assert var_95 > 0

    def test_component_var(self, portfolio_data):
        """Test component VaR (marginal contribution)."""
        returns, weights = portfolio_data

        # Calculate marginal VaR contribution
        cov = np.cov(returns.T)
        portfolio_vol = np.sqrt(weights @ cov @ weights)
        marginal_var = (cov @ weights) / portfolio_vol

        # All marginal contributions should be positive for long-only
        assert np.all(marginal_var > 0)

    def test_diversification_ratio(self, portfolio_data):
        """Test diversification ratio calculation."""
        returns, weights = portfolio_data

        # Calculate individual volatilities
        individual_vols = np.std(returns, axis=0) * np.sqrt(252)

        # Portfolio volatility
        cov = np.cov(returns.T) * 252
        portfolio_vol = np.sqrt(weights @ cov @ weights)

        # Diversification ratio = weighted avg vol / portfolio vol
        weighted_avg_vol = weights @ individual_vols
        div_ratio = weighted_avg_vol / portfolio_vol

        # Should be >= 1 (benefits from diversification)
        assert div_ratio >= 1.0


class TestStressScenarios:
    """Test stress testing functionality."""

    @pytest.fixture
    def stress_scenarios(self):
        """Define stress scenarios."""
        return {
            "market_crash": {"equity": -0.30, "bond": 0.05},
            "rate_hike": {"equity": -0.10, "bond": -0.15},
            "covid_shock": {"equity": -0.35, "bond": 0.08},
            "inflation_spike": {"equity": -0.15, "bond": -0.20},
        }

    def test_scenario_impact(self, stress_scenarios):
        """Test stress scenario impact calculation."""
        portfolio = {"equity": 0.70, "bond": 0.30}

        for scenario_name, shocks in stress_scenarios.items():
            impact = sum(portfolio.get(asset, 0) * shock for asset, shock in shocks.items())
            # All scenarios should have negative impact
            assert impact < 0, f"Scenario {scenario_name} should have negative impact"

    def test_worst_case_scenario(self, stress_scenarios):
        """Test identifying worst case scenario."""
        portfolio = {"equity": 0.70, "bond": 0.30}

        impacts = {}
        for scenario_name, shocks in stress_scenarios.items():
            impacts[scenario_name] = sum(
                portfolio.get(asset, 0) * shock for asset, shock in shocks.items()
            )

        worst_case = min(impacts, key=impacts.get)
        assert worst_case == "covid_shock"  # Should be worst
