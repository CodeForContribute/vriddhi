"""
Unit tests for Risk Analysis modules.

Tests VaR, CVaR, regime detection, and other risk metrics
used for portfolio risk assessment.
"""

import numpy as np
import pytest
from datetime import date
from unittest.mock import Mock, patch

from tensor_portfolio.risk.tail_risk import TailRiskCalculator, RiskMetrics
from tensor_portfolio.risk.regime_detector import RegimeDetector, MarketRegime
from tensor_portfolio.risk.covariance import CovarianceEstimator, CovarianceResult


class TestTailRiskCalculator:
    """Test TailRiskCalculator class."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample returns for testing."""
        np.random.seed(42)
        # Generate returns with some fat tails
        n_samples = 500
        returns = np.concatenate([
            np.random.normal(0.0005, 0.015, n_samples - 20),  # Normal returns
            np.random.normal(-0.05, 0.03, 10),  # Crash returns
            np.random.normal(0.04, 0.02, 10),  # Rally returns
        ])
        return returns

    @pytest.fixture
    def analyzer(self, sample_returns):
        """Create analyzer with sample data."""
        return TailRiskCalculator(returns=sample_returns)

    def test_var_historical(self, analyzer):
        """Test Historical VaR calculation."""
        var_95 = analyzer.var_historical(confidence=0.95)

        assert isinstance(var_95, float)
        assert var_95 < 0  # VaR should be negative (loss)

    def test_var_parametric(self, analyzer):
        """Test Parametric (Gaussian) VaR calculation."""
        var_95 = analyzer.var_parametric(confidence=0.95)

        assert isinstance(var_95, float)
        assert var_95 < 0

    def test_var_cornish_fisher(self, analyzer):
        """Test Cornish-Fisher VaR (accounts for skewness/kurtosis)."""
        var_95 = analyzer.var_cornish_fisher(confidence=0.95)

        assert isinstance(var_95, float)
        assert var_95 < 0

    def test_cvar(self, analyzer):
        """Test Conditional VaR (Expected Shortfall)."""
        cvar_95 = analyzer.cvar(confidence=0.95)
        var_95 = analyzer.var_historical(confidence=0.95)

        assert isinstance(cvar_95, float)
        assert cvar_95 < 0
        # CVaR should be more extreme than VaR
        assert cvar_95 <= var_95

    def test_var_different_confidence_levels(self, analyzer):
        """Test VaR at different confidence levels."""
        var_90 = analyzer.var_historical(confidence=0.90)
        var_95 = analyzer.var_historical(confidence=0.95)
        var_99 = analyzer.var_historical(confidence=0.99)

        # Higher confidence = more extreme VaR
        assert var_99 <= var_95 <= var_90

    def test_maximum_drawdown(self, analyzer):
        """Test maximum drawdown calculation."""
        max_dd = analyzer.maximum_drawdown()

        assert isinstance(max_dd, float)
        assert max_dd <= 0  # Drawdown is negative
        assert max_dd >= -1  # Can't lose more than 100%

    def test_average_drawdown(self, analyzer):
        """Test average drawdown calculation."""
        avg_dd = analyzer.average_drawdown()

        assert isinstance(avg_dd, float)
        assert avg_dd <= 0

    def test_sortino_ratio(self, analyzer):
        """Test Sortino ratio calculation."""
        sortino = analyzer.sortino_ratio(target_return=0.0)

        assert isinstance(sortino, float)
        assert np.isfinite(sortino)

    def test_calmar_ratio(self, analyzer):
        """Test Calmar ratio calculation."""
        calmar = analyzer.calmar_ratio()

        assert isinstance(calmar, float)
        assert np.isfinite(calmar)


class TestRiskMetrics:
    """Test RiskMetrics calculations."""

    @pytest.fixture
    def portfolio_returns(self):
        """Generate portfolio returns."""
        np.random.seed(123)
        return np.random.normal(0.0004, 0.012, 252)

    def test_risk_metrics_dataclass(self, portfolio_returns):
        """Test RiskMetrics dataclass creation."""
        analyzer = TailRiskCalculator(returns=portfolio_returns)

        metrics = RiskMetrics(
            var_95=analyzer.var_historical(0.95),
            var_99=analyzer.var_historical(0.99),
            cvar_95=analyzer.cvar(0.95),
            cvar_99=analyzer.cvar(0.99),
            max_drawdown=analyzer.maximum_drawdown(),
            volatility=np.std(portfolio_returns) * np.sqrt(252),
        )

        assert metrics.var_95 < 0
        assert metrics.cvar_95 <= metrics.var_95
        assert metrics.max_drawdown <= 0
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
        true_cov = np.array([
            [0.04, 0.02, 0.01, 0.015, 0.01],
            [0.02, 0.05, 0.015, 0.02, 0.012],
            [0.01, 0.015, 0.03, 0.01, 0.008],
            [0.015, 0.02, 0.01, 0.045, 0.015],
            [0.01, 0.012, 0.008, 0.015, 0.035],
        ])

        returns = np.random.multivariate_normal(
            mean=np.zeros(n_assets),
            cov=true_cov / 252,
            size=n_samples,
        )
        return returns

    @pytest.fixture
    def estimator(self, multi_asset_returns):
        """Create covariance estimator."""
        return CovarianceEstimator(returns=multi_asset_returns)

    def test_sample_covariance(self, estimator):
        """Test sample covariance estimation."""
        result = estimator.estimate(method="sample")

        assert isinstance(result, CovarianceResult)
        assert result.covariance.shape == (5, 5)
        # Should be symmetric
        assert np.allclose(result.covariance, result.covariance.T)
        # Should be positive semi-definite
        eigenvalues = np.linalg.eigvalsh(result.covariance)
        assert np.all(eigenvalues >= -1e-10)

    def test_ledoit_wolf_shrinkage(self, estimator):
        """Test Ledoit-Wolf shrinkage estimation."""
        result = estimator.estimate(method="ledoit_wolf")

        assert result.covariance.shape == (5, 5)
        assert 0 <= result.shrinkage_intensity <= 1

    def test_oas_shrinkage(self, estimator):
        """Test Oracle Approximating Shrinkage estimation."""
        result = estimator.estimate(method="oas")

        assert result.covariance.shape == (5, 5)
        # OAS should produce well-conditioned matrix
        condition_number = np.linalg.cond(result.covariance)
        assert condition_number < 1e6

    def test_exponential_weighting(self, estimator):
        """Test exponentially weighted covariance."""
        result = estimator.estimate(method="ewma", halflife=60)

        assert result.covariance.shape == (5, 5)

    def test_correlation_matrix(self, estimator):
        """Test correlation matrix extraction."""
        result = estimator.estimate(method="sample")
        correlation = result.correlation

        # Diagonal should be 1
        assert np.allclose(np.diag(correlation), 1.0)
        # Off-diagonal should be in [-1, 1]
        assert np.all(correlation >= -1.0)
        assert np.all(correlation <= 1.0)


class TestRegimeDetector:
    """Test RegimeDetector class."""

    @pytest.fixture
    def market_data(self):
        """Generate market data with different regimes."""
        np.random.seed(42)

        # Bull market (positive returns, low volatility)
        bull = np.random.normal(0.001, 0.01, 100)

        # Bear market (negative returns, high volatility)
        bear = np.random.normal(-0.002, 0.025, 50)

        # Sideways market (near-zero returns)
        sideways = np.random.normal(0.0, 0.008, 100)

        return np.concatenate([bull, bear, sideways])

    @pytest.fixture
    def detector(self, market_data):
        """Create regime detector."""
        return RegimeDetector(returns=market_data, n_regimes=3)

    def test_fit_hmm(self, detector):
        """Test HMM fitting for regime detection."""
        detector.fit(method="hmm")

        assert detector.is_fitted
        assert detector.n_regimes == 3

    def test_current_regime(self, detector):
        """Test current regime identification."""
        detector.fit(method="hmm")
        regime = detector.current_regime()

        assert isinstance(regime, MarketRegime)
        assert regime.name in ["bull", "bear", "sideways", "high_vol", "low_vol"]

    def test_regime_history(self, detector):
        """Test regime history extraction."""
        detector.fit(method="hmm")
        history = detector.regime_history()

        assert len(history) == len(detector.returns)
        assert all(0 <= r < 3 for r in history)

    def test_transition_matrix(self, detector):
        """Test transition probability matrix."""
        detector.fit(method="hmm")
        trans_mat = detector.transition_matrix()

        assert trans_mat.shape == (3, 3)
        # Rows should sum to 1
        assert np.allclose(trans_mat.sum(axis=1), 1.0)
        # All probabilities should be in [0, 1]
        assert np.all(trans_mat >= 0)
        assert np.all(trans_mat <= 1)

    def test_regime_statistics(self, detector):
        """Test regime-specific statistics."""
        detector.fit(method="hmm")
        stats = detector.regime_statistics()

        assert len(stats) == 3
        for regime_stats in stats.values():
            assert "mean" in regime_stats
            assert "volatility" in regime_stats
            assert "duration" in regime_stats

    def test_regime_probability(self, detector):
        """Test current regime probabilities."""
        detector.fit(method="hmm")
        probs = detector.regime_probabilities()

        assert len(probs) == 3
        assert np.isclose(sum(probs.values()), 1.0)


class TestMarketRegime:
    """Test MarketRegime dataclass."""

    def test_regime_creation(self):
        """Test creating a MarketRegime."""
        regime = MarketRegime(
            name="bull",
            mean_return=0.0008,
            volatility=0.012,
            probability=0.45,
            expected_duration=60,
        )

        assert regime.name == "bull"
        assert regime.mean_return == 0.0008
        assert regime.annualized_return == pytest.approx(0.0008 * 252, rel=0.01)

    def test_regime_comparison(self):
        """Test regime comparison."""
        bull = MarketRegime(
            name="bull",
            mean_return=0.001,
            volatility=0.01,
            probability=0.5,
        )
        bear = MarketRegime(
            name="bear",
            mean_return=-0.002,
            volatility=0.025,
            probability=0.3,
        )

        assert bull.sharpe_ratio > bear.sharpe_ratio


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

        analyzer = TailRiskCalculator(returns=portfolio_returns)
        var_95 = analyzer.var_historical(0.95)

        assert var_95 < 0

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
            impact = sum(
                portfolio.get(asset, 0) * shock
                for asset, shock in shocks.items()
            )
            # All scenarios should have negative impact
            assert impact < 0, f"Scenario {scenario_name} should have negative impact"

    def test_worst_case_scenario(self, stress_scenarios):
        """Test identifying worst case scenario."""
        portfolio = {"equity": 0.70, "bond": 0.30}

        impacts = {}
        for scenario_name, shocks in stress_scenarios.items():
            impacts[scenario_name] = sum(
                portfolio.get(asset, 0) * shock
                for asset, shock in shocks.items()
            )

        worst_case = min(impacts, key=impacts.get)
        assert worst_case == "covid_shock"  # Should be worst
