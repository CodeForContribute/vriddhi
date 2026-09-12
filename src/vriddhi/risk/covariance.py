"""
Robust Covariance Estimation for Portfolio Optimization.

Provides multiple methods for estimating covariance matrices:
- Sample covariance
- Ledoit-Wolf shrinkage
- Oracle Approximating Shrinkage (OAS)
- Gerber statistic (noise filtering)
- Random Matrix Theory denoising
- Exponentially weighted covariance

All methods aim to produce more stable and invertible
covariance matrices for portfolio optimization.
"""

from dataclasses import dataclass
from enum import Enum

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


class ShrinkageMethod(Enum):
    """Covariance shrinkage methods."""

    SAMPLE = "sample"  # No shrinkage
    LEDOIT_WOLF = "ledoit_wolf"  # Ledoit-Wolf to identity
    LEDOIT_WOLF_CONSTANT = "ledoit_wolf_constant"  # LW to constant correlation
    OAS = "oas"  # Oracle Approximating Shrinkage
    GERBER = "gerber"  # Gerber statistic
    RMT = "rmt"  # Random Matrix Theory denoising
    EXPONENTIAL = "exponential"  # Exponentially weighted
    FACTOR = "factor"  # Factor model implied


@dataclass
class CovarianceResult:
    """Result of covariance estimation."""

    covariance: np.ndarray
    correlation: np.ndarray
    volatilities: np.ndarray
    method: ShrinkageMethod
    shrinkage_intensity: float
    condition_number: float
    eigenvalues: np.ndarray
    is_positive_definite: bool
    n_observations: int
    n_assets: int

    def to_dict(self) -> dict:
        """Convert to dictionary (without large arrays)."""
        return {
            "method": self.method.value,
            "shrinkage_intensity": self.shrinkage_intensity,
            "condition_number": self.condition_number,
            "min_eigenvalue": float(np.min(self.eigenvalues)),
            "max_eigenvalue": float(np.max(self.eigenvalues)),
            "is_positive_definite": self.is_positive_definite,
            "n_observations": self.n_observations,
            "n_assets": self.n_assets,
            "avg_correlation": float(
                np.mean(np.abs(self.correlation[np.triu_indices(self.n_assets, k=1)]))
            ),
        }


class CovarianceEstimator:
    """
    Robust covariance matrix estimator.

    Provides multiple shrinkage and denoising methods to produce
    stable covariance estimates for portfolio optimization.
    """

    def __init__(
        self,
        method: ShrinkageMethod = ShrinkageMethod.LEDOIT_WOLF,
        annualize: bool = True,
        trading_days: int = 252,
    ):
        """
        Initialize estimator.

        Args:
            method: Shrinkage method to use
            annualize: Whether to annualize covariance
            trading_days: Number of trading days per year
        """
        self.method = method
        self.annualize = annualize
        self.trading_days = trading_days
        self.logger = logger.bind(component="CovarianceEstimator")

    def estimate(
        self,
        returns: np.ndarray,
        method: ShrinkageMethod | None = None,
        **kwargs,
    ) -> CovarianceResult:
        """
        Estimate covariance matrix.

        Args:
            returns: Return matrix of shape (n_observations, n_assets)
            method: Override default method
            **kwargs: Method-specific parameters

        Returns:
            CovarianceResult with covariance and metadata
        """
        method = method or self.method
        n_obs, n_assets = returns.shape

        # Demean returns
        returns_centered = returns - np.mean(returns, axis=0)

        # Estimate based on method
        if method == ShrinkageMethod.SAMPLE:
            cov, shrinkage = self._sample_covariance(returns_centered)
        elif method == ShrinkageMethod.LEDOIT_WOLF:
            cov, shrinkage = self._ledoit_wolf_identity(returns_centered)
        elif method == ShrinkageMethod.LEDOIT_WOLF_CONSTANT:
            cov, shrinkage = self._ledoit_wolf_constant_correlation(returns_centered)
        elif method == ShrinkageMethod.OAS:
            cov, shrinkage = self._oracle_approximating_shrinkage(returns_centered)
        elif method == ShrinkageMethod.GERBER:
            threshold = kwargs.get("threshold", 0.5)
            cov, shrinkage = self._gerber_covariance(returns_centered, threshold)
        elif method == ShrinkageMethod.RMT:
            cov, shrinkage = self._rmt_denoising(returns_centered)
        elif method == ShrinkageMethod.EXPONENTIAL:
            halflife = kwargs.get("halflife", 60)
            cov, shrinkage = self._exponential_weighted(returns_centered, halflife)
        else:
            cov, shrinkage = self._sample_covariance(returns_centered)

        # Annualize if requested
        if self.annualize:
            cov = cov * self.trading_days

        # Ensure positive semi-definite
        cov = self._nearest_positive_definite(cov)

        # Extract components
        volatilities = np.sqrt(np.diag(cov))
        vol_matrix = np.outer(volatilities, volatilities)
        correlation = np.divide(
            cov,
            vol_matrix,
            out=np.eye(n_assets),
            where=vol_matrix != 0,
        )

        # Eigenvalues and condition number
        eigenvalues = np.linalg.eigvalsh(cov)
        eigenvalues = np.maximum(eigenvalues, 1e-10)  # Floor small values
        condition_number = float(np.max(eigenvalues) / np.min(eigenvalues))

        # Check positive definiteness
        is_pd = np.all(eigenvalues > 0)

        return CovarianceResult(
            covariance=cov,
            correlation=correlation,
            volatilities=volatilities,
            method=method,
            shrinkage_intensity=shrinkage,
            condition_number=condition_number,
            eigenvalues=eigenvalues,
            is_positive_definite=is_pd,
            n_observations=n_obs,
            n_assets=n_assets,
        )

    def _sample_covariance(
        self,
        returns: np.ndarray,
    ) -> tuple[np.ndarray, float]:
        """Compute sample covariance (no shrinkage)."""
        n = len(returns)
        cov = returns.T @ returns / (n - 1)
        return cov, 0.0

    def _ledoit_wolf_identity(
        self,
        returns: np.ndarray,
    ) -> tuple[np.ndarray, float]:
        """
        Ledoit-Wolf shrinkage toward scaled identity matrix.

        Reference: Ledoit & Wolf (2004)
        """
        n, p = returns.shape

        # Sample covariance
        sample_cov = returns.T @ returns / n

        # Shrinkage target: scaled identity
        mu = np.trace(sample_cov) / p
        target = mu * np.eye(p)

        # Dispersion of the sample covariance around the target, as the full
        # Frobenius norm. This used to subtract the diagonal, but in Ledoit &
        # Wolf d^2 = ||S - mu*I||^2 includes it - and the diagonal is where
        # most of the dispersion lives, since it carries how far each variance
        # sits from their common mean. Dropping it made d^2 far too small and
        # the ratio below saturated: shrinkage came out 1.0 for every shape
        # tested, i.e. the estimator always returned a scaled identity and
        # threw away the data entirely.
        delta = sample_cov - target
        gamma = float(np.sum(delta**2))

        # Estimated total variance of the entries of S (pi in the paper).
        x = returns**2
        pi_hat = float(np.sum(x.T @ x / n - sample_cov**2))
        kappa = pi_hat / n

        shrinkage = 1.0 if gamma == 0 else max(0, min(1, kappa / gamma))

        # Shrunk covariance
        cov = shrinkage * target + (1 - shrinkage) * sample_cov

        return cov, shrinkage

    def _ledoit_wolf_constant_correlation(
        self,
        returns: np.ndarray,
    ) -> tuple[np.ndarray, float]:
        """
        Ledoit-Wolf shrinkage toward constant correlation matrix.

        Reference: Ledoit & Wolf (2004)
        """
        n, p = returns.shape

        # Sample covariance and correlation
        sample_cov = returns.T @ returns / n
        std = np.sqrt(np.diag(sample_cov))
        std_outer = np.outer(std, std)

        # Sample correlation
        with np.errstate(divide="ignore", invalid="ignore"):
            sample_corr = np.divide(
                sample_cov,
                std_outer,
                out=np.eye(p),
                where=std_outer != 0,
            )

        # Target: constant correlation
        avg_corr = (np.sum(sample_corr) - p) / (p * (p - 1))
        target_corr = avg_corr * np.ones((p, p))
        np.fill_diagonal(target_corr, 1.0)
        target = target_corr * std_outer

        # NOTE: this intensity is a placeholder, not the Ledoit-Wolf estimator.
        # It is 1/n whatever the data says - 0.4% for a year of history - so
        # this method is effectively the sample covariance with a constant-
        # correlation tint. Deriving the real intensity needs the paper's
        # pi/rho/gamma decomposition. Until then, prefer LEDOIT_WOLF (shrinks
        # toward a scaled identity) or OAS, both of which are correct here.
        delta = sample_cov - target
        gamma = np.sum(delta**2)

        shrinkage = min(1.0, max(0.0, 1.0 / n)) if gamma > 0 else 0.0

        # Shrunk covariance
        cov = shrinkage * target + (1 - shrinkage) * sample_cov

        return cov, shrinkage

    def _oracle_approximating_shrinkage(
        self,
        returns: np.ndarray,
    ) -> tuple[np.ndarray, float]:
        """
        Oracle Approximating Shrinkage (OAS).

        Improves on Ledoit-Wolf with better finite-sample properties.
        Reference: Chen, Wiesel, Eldar, Hero (2010)
        """
        n, p = returns.shape

        # Sample covariance
        sample_cov = returns.T @ returns / n

        # Trace statistics
        trace_S = np.trace(sample_cov)
        trace_S2 = np.trace(sample_cov @ sample_cov)

        # OAS shrinkage intensity
        rho_num = (1 - 2 / p) * trace_S2 + trace_S**2
        rho_den = (n + 1 - 2 / p) * (trace_S2 - trace_S**2 / p)

        shrinkage = 1.0 if rho_den == 0 else max(0, min(1, rho_num / rho_den))

        # Shrinkage target
        mu = trace_S / p
        target = mu * np.eye(p)

        # Shrunk covariance
        cov = shrinkage * target + (1 - shrinkage) * sample_cov

        return cov, shrinkage

    def _gerber_covariance(
        self,
        returns: np.ndarray,
        threshold: float = 0.5,
    ) -> tuple[np.ndarray, float]:
        """
        Gerber statistic for noise-filtered covariance.

        Filters out small co-movements that are likely noise.
        Reference: Gerber, Henseler, Muller (2022)
        """
        n, p = returns.shape

        # Compute volatilities for thresholding
        vols = np.std(returns, axis=0)

        # Initialize concordance matrix
        H = np.zeros((p, p))
        U = np.zeros((p, p))  # Count of significant moves

        for t in range(n):
            r = returns[t]

            # Check which returns exceed threshold * volatility
            significant = np.abs(r) > threshold * vols

            # Concordant moves (same sign and both significant)
            for i in range(p):
                for j in range(i, p):
                    if significant[i] and significant[j]:
                        U[i, j] += 1
                        U[j, i] += 1
                        if np.sign(r[i]) == np.sign(r[j]):
                            H[i, j] += 1
                            H[j, i] += 1
                        else:
                            H[i, j] -= 1
                            H[j, i] -= 1

        # Gerber correlation
        with np.errstate(divide="ignore", invalid="ignore"):
            gerber_corr = np.divide(
                H,
                U,
                out=np.eye(p),
                where=U != 0,
            )

        # Convert to covariance
        vol_outer = np.outer(vols, vols)
        cov = gerber_corr * vol_outer

        # Effective shrinkage (based on filtered observations)
        shrinkage = 1 - np.mean(U) / n

        return cov, shrinkage

    def _rmt_denoising(
        self,
        returns: np.ndarray,
    ) -> tuple[np.ndarray, float]:
        """
        Random Matrix Theory denoising.

        Removes eigenvalues within the Marcenko-Pastur distribution
        and replaces with average value.
        Reference: Laloux, Cizeau, Bouchaud, Potters (1999)
        """
        n, p = returns.shape
        q = n / p  # Ratio

        # Sample covariance
        sample_cov = returns.T @ returns / n

        # Eigendecomposition
        eigenvalues, eigenvectors = np.linalg.eigh(sample_cov)

        # Marcenko-Pastur bounds
        lambda_plus = (1 + 1 / np.sqrt(q)) ** 2
        lambda_minus = (1 - 1 / np.sqrt(q)) ** 2

        # Scale eigenvalues by trace
        trace = np.sum(eigenvalues)
        eigenvalues_scaled = eigenvalues * p / trace

        # Identify noise eigenvalues
        noise_mask = (eigenvalues_scaled >= lambda_minus) & (eigenvalues_scaled <= lambda_plus)

        # Replace noise eigenvalues with average
        if np.any(noise_mask):
            noise_avg = np.mean(eigenvalues[noise_mask])
            eigenvalues_denoised = eigenvalues.copy()
            eigenvalues_denoised[noise_mask] = noise_avg
        else:
            eigenvalues_denoised = eigenvalues

        # Reconstruct covariance
        cov = eigenvectors @ np.diag(eigenvalues_denoised) @ eigenvectors.T

        # Shrinkage = fraction of eigenvalues denoised
        shrinkage = np.sum(noise_mask) / p

        return cov, shrinkage

    def _exponential_weighted(
        self,
        returns: np.ndarray,
        halflife: int = 60,
    ) -> tuple[np.ndarray, float]:
        """
        Exponentially weighted covariance.

        More recent observations get higher weight.
        """
        n, p = returns.shape

        # Decay factor
        alpha = 1 - np.exp(-np.log(2) / halflife)

        # Weights
        weights = np.array([(1 - alpha) ** i for i in range(n - 1, -1, -1)])
        weights = weights / np.sum(weights)

        # Weighted covariance
        weighted_mean = np.average(returns, axis=0, weights=weights)
        centered = returns - weighted_mean

        cov = np.zeros((p, p))
        for t in range(n):
            cov += weights[t] * np.outer(centered[t], centered[t])

        # Effective shrinkage (based on effective sample size)
        ess = 1 / np.sum(weights**2)
        shrinkage = 1 - ess / n

        return cov, shrinkage

    def _nearest_positive_definite(
        self,
        cov: np.ndarray,
        epsilon: float = 1e-8,
    ) -> np.ndarray:
        """
        Find nearest positive definite matrix.

        Uses eigenvalue flooring.
        """
        # Eigendecomposition
        eigenvalues, eigenvectors = np.linalg.eigh(cov)

        # Floor small/negative eigenvalues
        eigenvalues = np.maximum(eigenvalues, epsilon)

        # Reconstruct
        cov_pd = eigenvectors @ np.diag(eigenvalues) @ eigenvectors.T

        # Ensure symmetry
        cov_pd = (cov_pd + cov_pd.T) / 2

        return cov_pd

    def compare_methods(
        self,
        returns: np.ndarray,
    ) -> dict:
        """
        Compare all shrinkage methods.

        Args:
            returns: Return matrix

        Returns:
            Dictionary with results for each method
        """
        results = {}

        for method in ShrinkageMethod:
            if method == ShrinkageMethod.FACTOR:
                continue  # Requires factor model

            try:
                result = self.estimate(returns, method=method)
                results[method.value] = result.to_dict()
            except Exception as e:
                results[method.value] = {"error": str(e)}

        return results

    def regime_conditional_covariance(
        self,
        returns: np.ndarray,
        regime_labels: np.ndarray,
        current_regime: int,
        blend_weight: float = 0.7,
    ) -> CovarianceResult:
        """
        Compute regime-conditional covariance.

        Blends regime-specific and full-sample estimates.

        Args:
            returns: Full return matrix
            regime_labels: Regime label for each observation
            current_regime: Current regime index
            blend_weight: Weight on regime-specific estimate

        Returns:
            CovarianceResult for current regime
        """
        # Full sample estimate
        full_result = self.estimate(returns)

        # Regime-specific estimate
        regime_mask = regime_labels == current_regime
        regime_returns = returns[regime_mask]

        if len(regime_returns) < 30:
            # Insufficient data for regime estimate
            return full_result

        regime_result = self.estimate(regime_returns)

        # Blend covariances
        blended_cov = (
            blend_weight * regime_result.covariance + (1 - blend_weight) * full_result.covariance
        )

        # Update result with blended covariance
        return CovarianceResult(
            covariance=blended_cov,
            correlation=regime_result.correlation,
            volatilities=np.sqrt(np.diag(blended_cov)),
            method=self.method,
            shrinkage_intensity=regime_result.shrinkage_intensity,
            condition_number=float(np.linalg.cond(blended_cov)),
            eigenvalues=np.linalg.eigvalsh(blended_cov),
            is_positive_definite=True,
            n_observations=len(regime_returns),
            n_assets=returns.shape[1],
        )
