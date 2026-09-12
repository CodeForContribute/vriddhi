"""
Tail Risk Measures for Portfolio Risk Management.

Provides comprehensive tail risk analytics:
- Value at Risk (VaR) - Historical, Parametric, Monte Carlo
- Conditional VaR (CVaR) / Expected Shortfall
- Extreme Value Theory (EVT) for tail estimation
- Drawdown analysis
- Tail dependence measures

All measures focus on downside risk, which is critical for
Indian market portfolios with fat-tailed return distributions.
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np
import structlog
from scipy import stats

from vriddhi.config import get_settings

logger = structlog.get_logger(__name__)

# The one configured rate - see vriddhi.config.IndianMarketSettings.
RISK_FREE_RATE = get_settings().market.risk_free_rate


class VaRMethod(Enum):
    """VaR estimation methods."""

    HISTORICAL = "historical"  # Non-parametric
    PARAMETRIC_NORMAL = "parametric_normal"  # Assume normal distribution
    PARAMETRIC_T = "parametric_t"  # Student-t distribution
    CORNISH_FISHER = "cornish_fisher"  # Adjusted for skewness/kurtosis
    MONTE_CARLO = "monte_carlo"  # Simulation-based
    EVT = "evt"  # Extreme Value Theory


@dataclass
class RiskMetrics:
    """Comprehensive risk metrics for a portfolio."""

    # VaR at different confidence levels
    var_95: float
    var_99: float
    var_99_5: float

    # CVaR (Expected Shortfall)
    cvar_95: float
    cvar_99: float

    # Other risk measures
    volatility: float
    downside_volatility: float
    sortino_ratio: float | None
    max_drawdown: float
    avg_drawdown: float

    # Distribution characteristics
    skewness: float
    kurtosis: float
    tail_index: float | None

    # Method used
    method: VaRMethod
    confidence_level: float = 0.95
    time_horizon_days: int = 1

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "var_95": self.var_95,
            "var_99": self.var_99,
            "var_99_5": self.var_99_5,
            "cvar_95": self.cvar_95,
            "cvar_99": self.cvar_99,
            "volatility": self.volatility,
            "downside_volatility": self.downside_volatility,
            "sortino_ratio": self.sortino_ratio,
            "max_drawdown": self.max_drawdown,
            "avg_drawdown": self.avg_drawdown,
            "skewness": self.skewness,
            "kurtosis": self.kurtosis,
            "tail_index": self.tail_index,
            "method": self.method.value,
            "confidence_level": self.confidence_level,
            "time_horizon_days": self.time_horizon_days,
        }


@dataclass
class ExtremeValueAnalysis:
    """Results from Extreme Value Theory analysis."""

    # GPD parameters
    shape_parameter: float  # xi (tail index)
    scale_parameter: float  # sigma
    threshold: float  # u
    n_exceedances: int

    # Derived quantities
    tail_var_99: float
    tail_cvar_99: float
    expected_maximum_loss: float  # Expected worst loss in N observations

    # Fit quality
    anderson_darling_statistic: float
    p_value: float

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "shape_parameter": self.shape_parameter,
            "scale_parameter": self.scale_parameter,
            "threshold": self.threshold,
            "n_exceedances": self.n_exceedances,
            "tail_var_99": self.tail_var_99,
            "tail_cvar_99": self.tail_cvar_99,
            "expected_maximum_loss": self.expected_maximum_loss,
            "anderson_darling_statistic": self.anderson_darling_statistic,
            "p_value": self.p_value,
        }


class TailRiskCalculator:
    """
    Comprehensive tail risk calculator.

    Provides multiple methods for VaR/CVaR estimation and
    extreme value analysis for portfolio risk management.
    """

    TRADING_DAYS = get_settings().market.trading_days_per_year

    def __init__(
        self,
        confidence_level: float = 0.95,
        method: VaRMethod = VaRMethod.HISTORICAL,
    ):
        """
        Initialize calculator.

        Args:
            confidence_level: Default confidence level (0.95 = 95%)
            method: Default VaR method
        """
        self.confidence_level = confidence_level
        self.method = method
        self.logger = logger.bind(component="TailRiskCalculator")

    def calculate_risk_metrics(
        self,
        returns: np.ndarray,
        weights: np.ndarray | None = None,
        risk_free_rate: float = RISK_FREE_RATE,
        method: VaRMethod | None = None,
    ) -> RiskMetrics:
        """
        Calculate comprehensive risk metrics.

        Args:
            returns: Return matrix (n_obs, n_assets) or (n_obs,) for portfolio
            weights: Portfolio weights (if returns is matrix)
            risk_free_rate: Annual risk-free rate
            method: VaR method to use

        Returns:
            RiskMetrics with all risk measures
        """
        method = method or self.method

        # Compute portfolio returns if weights provided
        if weights is not None and returns.ndim == 2:
            portfolio_returns = returns @ weights
        else:
            portfolio_returns = returns.flatten()

        # Basic statistics
        volatility = float(np.std(portfolio_returns) * np.sqrt(self.TRADING_DAYS))
        skewness = float(stats.skew(portfolio_returns))
        kurtosis = float(stats.kurtosis(portfolio_returns))

        # Downside volatility (below mean)
        mean_return = np.mean(portfolio_returns)
        downside_returns = portfolio_returns[portfolio_returns < mean_return]
        downside_vol = float(np.std(downside_returns) * np.sqrt(self.TRADING_DAYS))

        # Sortino ratio
        annual_return = mean_return * self.TRADING_DAYS
        excess_return = annual_return - risk_free_rate
        sortino = excess_return / downside_vol if downside_vol > 0 else None

        # VaR at different levels
        var_95 = self.calculate_var(portfolio_returns, 0.95, method)
        var_99 = self.calculate_var(portfolio_returns, 0.99, method)
        var_99_5 = self.calculate_var(portfolio_returns, 0.995, method)

        # CVaR
        cvar_95 = self.calculate_cvar(portfolio_returns, 0.95, method)
        cvar_99 = self.calculate_cvar(portfolio_returns, 0.99, method)

        # Drawdown analysis
        max_dd, avg_dd = self._calculate_drawdowns(portfolio_returns)

        # Tail index from EVT (if applicable)
        tail_index = None
        if method == VaRMethod.EVT or len(portfolio_returns) > 250:
            try:
                evt_result = self.extreme_value_analysis(portfolio_returns)
                tail_index = evt_result.shape_parameter
            except Exception:
                pass

        return RiskMetrics(
            var_95=var_95,
            var_99=var_99,
            var_99_5=var_99_5,
            cvar_95=cvar_95,
            cvar_99=cvar_99,
            volatility=volatility,
            downside_volatility=downside_vol,
            sortino_ratio=sortino,
            max_drawdown=max_dd,
            avg_drawdown=avg_dd,
            skewness=skewness,
            kurtosis=kurtosis,
            tail_index=tail_index,
            method=method,
        )

    def calculate_var(
        self,
        returns: np.ndarray,
        confidence: float = 0.95,
        method: VaRMethod | None = None,
        time_horizon: int = 1,
    ) -> float:
        """
        Calculate Value at Risk.

        Args:
            returns: Return series
            confidence: Confidence level (e.g., 0.95 for 95%)
            method: VaR method
            time_horizon: Time horizon in days

        Returns:
            VaR as a positive number (loss)
        """
        method = method or self.method
        alpha = 1 - confidence

        if method == VaRMethod.HISTORICAL:
            var = -np.percentile(returns, alpha * 100)

        elif method == VaRMethod.PARAMETRIC_NORMAL:
            mu = np.mean(returns)
            sigma = np.std(returns)
            var = -(mu + stats.norm.ppf(alpha) * sigma)

        elif method == VaRMethod.PARAMETRIC_T:
            # Fit Student-t distribution
            params = stats.t.fit(returns)
            df, loc, scale = params
            var = -(loc + stats.t.ppf(alpha, df) * scale)

        elif method == VaRMethod.CORNISH_FISHER:
            var = self._cornish_fisher_var(returns, alpha)

        elif method == VaRMethod.MONTE_CARLO:
            var = self._monte_carlo_var(returns, alpha)

        elif method == VaRMethod.EVT:
            var = self._evt_var(returns, alpha)

        else:
            var = -np.percentile(returns, alpha * 100)

        # Scale for time horizon
        if time_horizon > 1:
            var = var * np.sqrt(time_horizon)

        return float(max(0, var))

    def calculate_cvar(
        self,
        returns: np.ndarray,
        confidence: float = 0.95,
        method: VaRMethod | None = None,
    ) -> float:
        """
        Calculate Conditional VaR (Expected Shortfall).

        CVaR is the expected loss given that loss exceeds VaR.

        Args:
            returns: Return series
            confidence: Confidence level
            method: VaR method

        Returns:
            CVaR as a positive number (expected loss in tail)
        """
        method = method or self.method
        alpha = 1 - confidence

        if method == VaRMethod.HISTORICAL:
            threshold = np.percentile(returns, alpha * 100)
            tail_returns = returns[returns <= threshold]
            cvar = -np.mean(tail_returns) if len(tail_returns) > 0 else -threshold

        elif method == VaRMethod.PARAMETRIC_NORMAL:
            mu = np.mean(returns)
            sigma = np.std(returns)
            z_alpha = stats.norm.ppf(alpha)
            cvar = -(mu - sigma * stats.norm.pdf(z_alpha) / alpha)

        elif method == VaRMethod.PARAMETRIC_T:
            params = stats.t.fit(returns)
            df, loc, scale = params
            t_alpha = stats.t.ppf(alpha, df)
            pdf_val = stats.t.pdf(t_alpha, df)
            cvar = -(loc - scale * (df + t_alpha**2) / (df - 1) * pdf_val / alpha)

        elif method == VaRMethod.EVT:
            cvar = self._evt_cvar(returns, alpha)

        else:
            # Default to historical
            threshold = np.percentile(returns, alpha * 100)
            tail_returns = returns[returns <= threshold]
            cvar = -np.mean(tail_returns) if len(tail_returns) > 0 else -threshold

        return float(max(0, cvar))

    def _cornish_fisher_var(
        self,
        returns: np.ndarray,
        alpha: float,
    ) -> float:
        """
        Cornish-Fisher expansion for VaR.

        Adjusts for skewness and kurtosis.
        """
        mu = np.mean(returns)
        sigma = np.std(returns)
        s = stats.skew(returns)
        k = stats.kurtosis(returns)

        z = stats.norm.ppf(alpha)

        # Cornish-Fisher expansion
        z_cf = z + (z**2 - 1) * s / 6 + (z**3 - 3 * z) * k / 24 - (2 * z**3 - 5 * z) * s**2 / 36

        var = -(mu + z_cf * sigma)
        return var

    def _monte_carlo_var(
        self,
        returns: np.ndarray,
        alpha: float,
        n_simulations: int = 10000,
    ) -> float:
        """
        Monte Carlo VaR using bootstrapping.
        """
        # Bootstrap samples
        n = len(returns)
        simulated = np.random.choice(returns, size=(n_simulations, n), replace=True)
        simulated_means = np.mean(simulated, axis=1)

        var = -np.percentile(simulated_means, alpha * 100)
        return var

    def _evt_var(
        self,
        returns: np.ndarray,
        alpha: float,
    ) -> float:
        """
        EVT-based VaR using GPD for tail.
        """
        try:
            evt_result = self.extreme_value_analysis(returns)
            xi = evt_result.shape_parameter
            sigma = evt_result.scale_parameter
            u = evt_result.threshold
            n_u = evt_result.n_exceedances
            n = len(returns)

            # GPD quantile
            p = alpha * n / n_u
            var = u + sigma / xi * (p ** (-xi) - 1) if xi != 0 else u - sigma * np.log(p)

            return var
        except Exception:
            # Fallback to historical
            return -np.percentile(returns, alpha * 100)

    def _evt_cvar(
        self,
        returns: np.ndarray,
        alpha: float,
    ) -> float:
        """
        EVT-based CVaR.
        """
        try:
            var = self._evt_var(returns, alpha)
            evt_result = self.extreme_value_analysis(returns)
            xi = evt_result.shape_parameter
            sigma = evt_result.scale_parameter

            if xi < 1:
                cvar = var / (1 - xi) + (sigma - xi * evt_result.threshold) / (1 - xi)
            else:
                cvar = var * 1.5  # Approximation for heavy tails

            return cvar
        except Exception:
            # Fallback to historical
            threshold = np.percentile(returns, alpha * 100)
            tail_returns = returns[returns <= threshold]
            return -np.mean(tail_returns) if len(tail_returns) > 0 else -threshold

    def _calculate_drawdowns(
        self,
        returns: np.ndarray,
    ) -> tuple[float, float]:
        """
        Calculate maximum and average drawdown.
        """
        # Cumulative returns
        cumulative = np.cumprod(1 + returns)

        # Running maximum
        running_max = np.maximum.accumulate(cumulative)

        # Drawdowns
        drawdowns = (cumulative - running_max) / running_max

        max_drawdown = float(np.min(drawdowns))
        avg_drawdown = float(np.mean(drawdowns[drawdowns < 0])) if np.any(drawdowns < 0) else 0.0

        return abs(max_drawdown), abs(avg_drawdown)

    def extreme_value_analysis(
        self,
        returns: np.ndarray,
        threshold_percentile: float = 10,
    ) -> ExtremeValueAnalysis:
        """
        Perform Extreme Value Theory analysis using GPD.

        Fits Generalized Pareto Distribution to tail losses.

        Args:
            returns: Return series
            threshold_percentile: Percentile for threshold (10 = 10th percentile)

        Returns:
            ExtremeValueAnalysis with GPD parameters
        """
        # Convert to losses (positive)
        losses = -returns

        # Set threshold
        threshold = np.percentile(losses, 100 - threshold_percentile)

        # Exceedances over threshold
        exceedances = losses[losses > threshold] - threshold
        n_exceed = len(exceedances)

        if n_exceed < 20:
            raise ValueError(f"Insufficient exceedances ({n_exceed}) for EVT analysis")

        # Fit GPD using maximum likelihood
        # GPD: F(x) = 1 - (1 + xi*x/sigma)^(-1/xi)
        def neg_log_likelihood(params):
            xi, sigma = params
            if sigma <= 0:
                return np.inf
            if xi != 0:
                if np.any(1 + xi * exceedances / sigma <= 0):
                    return np.inf
                ll = -n_exceed * np.log(sigma) - (1 + 1 / xi) * np.sum(
                    np.log(1 + xi * exceedances / sigma)
                )
            else:
                ll = -n_exceed * np.log(sigma) - np.sum(exceedances) / sigma
            return -ll

        # Initial estimates using method of moments
        mean_exc = np.mean(exceedances)
        var_exc = np.var(exceedances)
        xi_init = 0.5 * (mean_exc**2 / var_exc - 1)
        sigma_init = mean_exc * (1 - xi_init)

        # Optimize
        from scipy.optimize import minimize

        result = minimize(
            neg_log_likelihood,
            [xi_init, sigma_init],
            method="Nelder-Mead",
            options={"maxiter": 1000},
        )

        xi, sigma = result.x

        # Compute tail VaR and CVaR at 99%
        n = len(returns)
        alpha = 0.01
        p = alpha * n / n_exceed

        if xi != 0:
            tail_var = threshold + sigma / xi * (p ** (-xi) - 1)
            if xi < 1:
                tail_cvar = tail_var / (1 - xi) + (sigma - xi * threshold) / (1 - xi)
            else:
                tail_cvar = tail_var * 1.5
        else:
            tail_var = threshold - sigma * np.log(p)
            tail_cvar = tail_var + sigma

        # Expected maximum loss
        n_future = 252  # One year
        if xi != 0:
            expected_max = threshold + sigma / xi * ((n_future * n_exceed / n) ** xi - 1)
        else:
            expected_max = threshold + sigma * np.log(n_future * n_exceed / n)

        # Anderson-Darling test for GPD fit
        try:
            # Simplified test
            sorted_exc = np.sort(exceedances)
            if xi != 0:
                theoretical_cdf = 1 - (1 + xi * sorted_exc / sigma) ** (-1 / xi)
            else:
                theoretical_cdf = 1 - np.exp(-sorted_exc / sigma)

            n_exc = len(sorted_exc)
            i = np.arange(1, n_exc + 1)
            ad_stat = -n_exc - np.sum(
                (2 * i - 1)
                / n_exc
                * (np.log(theoretical_cdf + 1e-10) + np.log(1 - theoretical_cdf[::-1] + 1e-10))
            )
            p_value = 1 - stats.expon.cdf(ad_stat)  # Approximate
        except Exception:
            ad_stat = 0.0
            p_value = 0.5

        return ExtremeValueAnalysis(
            shape_parameter=float(xi),
            scale_parameter=float(sigma),
            threshold=float(threshold),
            n_exceedances=n_exceed,
            tail_var_99=float(tail_var),
            tail_cvar_99=float(tail_cvar),
            expected_maximum_loss=float(expected_max),
            anderson_darling_statistic=float(ad_stat),
            p_value=float(p_value),
        )

    def compare_methods(
        self,
        returns: np.ndarray,
        confidence: float = 0.95,
    ) -> dict:
        """
        Compare VaR estimates across all methods.

        Args:
            returns: Return series
            confidence: Confidence level

        Returns:
            Dictionary with VaR/CVaR from each method
        """
        results = {}

        for method in VaRMethod:
            try:
                var = self.calculate_var(returns, confidence, method)
                cvar = self.calculate_cvar(returns, confidence, method)
                results[method.value] = {
                    "var": var,
                    "cvar": cvar,
                    "ratio": cvar / var if var > 0 else 0,
                }
            except Exception as e:
                results[method.value] = {"error": str(e)}

        return results

    def rolling_var(
        self,
        returns: np.ndarray,
        window: int = 252,
        confidence: float = 0.95,
        method: VaRMethod | None = None,
    ) -> np.ndarray:
        """
        Compute rolling VaR.

        Args:
            returns: Return series
            window: Rolling window size
            confidence: Confidence level
            method: VaR method

        Returns:
            Array of rolling VaR values
        """
        method = method or self.method
        n = len(returns)

        var_series = np.full(n, np.nan)

        for i in range(window, n):
            window_returns = returns[i - window : i]
            var_series[i] = self.calculate_var(window_returns, confidence, method)

        return var_series

    def var_backtesting(
        self,
        returns: np.ndarray,
        var_estimates: np.ndarray,
        confidence: float = 0.95,
    ) -> dict:
        """
        Backtest VaR estimates.

        Args:
            returns: Actual return series
            var_estimates: VaR estimates (positive values)
            confidence: Confidence level used

        Returns:
            Backtesting results
        """
        # Align arrays
        valid_idx = ~np.isnan(var_estimates)
        actual = returns[valid_idx]
        predicted_var = var_estimates[valid_idx]

        # Count exceptions (losses exceeding VaR)
        exceptions = actual < -predicted_var
        n_exceptions = np.sum(exceptions)
        n_obs = len(actual)
        expected_exceptions = n_obs * (1 - confidence)

        # Kupiec POF test
        p = 1 - confidence
        if n_exceptions > 0 and n_exceptions < n_obs:
            lr_pof = -2 * (
                n_obs * np.log(p)
                + n_obs * np.log(1 - p)
                - n_exceptions * np.log(n_exceptions / n_obs)
                - (n_obs - n_exceptions) * np.log(1 - n_exceptions / n_obs)
            )
            pof_p_value = 1 - stats.chi2.cdf(lr_pof, 1)
        else:
            lr_pof = 0
            pof_p_value = 0

        # Exception rate
        exception_rate = n_exceptions / n_obs

        return {
            "n_observations": n_obs,
            "n_exceptions": n_exceptions,
            "expected_exceptions": expected_exceptions,
            "exception_rate": exception_rate,
            "expected_rate": 1 - confidence,
            "kupiec_lr_statistic": lr_pof,
            "kupiec_p_value": pof_p_value,
            "model_rejected": pof_p_value < 0.05,
            "var_too_aggressive": exception_rate > (1 - confidence) * 1.5,
            "var_too_conservative": exception_rate < (1 - confidence) * 0.5,
        }
