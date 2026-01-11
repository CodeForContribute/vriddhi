"""
Return discretization utilities for tensor network methods.

Maps continuous returns to discrete bins for MPS representation.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import structlog

from tensor_portfolio.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class DiscretizationConfig:
    """Configuration for return discretization."""

    num_bins: int = 40
    return_min: float = -0.15  # -15% (Indian circuit breaker)
    return_max: float = 0.15  # +15%
    smooth_boundaries: bool = True


class ReturnDiscretizer:
    """
    Discretizes continuous returns into bins for MPS representation.

    Maps continuous returns in range [return_min, return_max] to
    discrete bins {0, 1, ..., num_bins-1}.
    """

    def __init__(
        self,
        num_bins: int = 40,
        return_min: float = -0.15,
        return_max: float = 0.15,
        smooth_boundaries: bool = True,
    ):
        """
        Initialize the discretizer.

        Args:
            num_bins: Number of discrete bins (physical dimension)
            return_min: Minimum return value (clipped below this)
            return_max: Maximum return value (clipped above this)
            smooth_boundaries: Use smooth clipping at boundaries
        """
        self.num_bins = num_bins
        self.return_min = return_min
        self.return_max = return_max
        self.smooth_boundaries = smooth_boundaries

        # Compute bin edges
        self.bin_edges = np.linspace(return_min, return_max, num_bins + 1)
        self.bin_centers = (self.bin_edges[:-1] + self.bin_edges[1:]) / 2
        self.bin_width = (return_max - return_min) / num_bins

        logger.debug(
            "discretizer_initialized",
            num_bins=num_bins,
            return_range=(return_min, return_max),
            bin_width=self.bin_width,
        )

    @property
    def physical_dim(self) -> int:
        """Physical dimension for MPS tensors."""
        return self.num_bins

    def discretize(self, returns: np.ndarray) -> np.ndarray:
        """
        Convert continuous returns to discrete bin indices.

        Args:
            returns: Array of continuous returns

        Returns:
            Array of bin indices (integers in [0, num_bins-1])
        """
        returns = np.asarray(returns, dtype=np.float64)

        if self.smooth_boundaries:
            # Soft clipping using tanh
            scale = (self.return_max - self.return_min) / 2
            center = (self.return_max + self.return_min) / 2
            returns = center + scale * np.tanh((returns - center) / scale)
        else:
            # Hard clipping
            returns = np.clip(returns, self.return_min, self.return_max)

        # Map to bin indices
        indices = np.digitize(returns, self.bin_edges) - 1
        indices = np.clip(indices, 0, self.num_bins - 1)

        return indices.astype(np.int64)

    def to_continuous(self, indices: np.ndarray) -> np.ndarray:
        """
        Convert discrete bin indices back to continuous returns.

        Uses bin centers for reconstruction.

        Args:
            indices: Array of bin indices

        Returns:
            Array of continuous returns (bin centers)
        """
        indices = np.asarray(indices, dtype=np.int64)
        indices = np.clip(indices, 0, self.num_bins - 1)
        return self.bin_centers[indices]

    def get_probability_vector(
        self,
        returns: np.ndarray,
        normalize: bool = True,
    ) -> np.ndarray:
        """
        Compute probability vector from return samples.

        Args:
            returns: Array of return samples
            normalize: Whether to normalize to sum to 1

        Returns:
            Probability vector of shape (num_bins,)
        """
        indices = self.discretize(returns)
        probs = np.bincount(indices, minlength=self.num_bins).astype(np.float64)

        if normalize and probs.sum() > 0:
            probs /= probs.sum()

        return probs

    def get_cdf(self, returns: np.ndarray) -> np.ndarray:
        """
        Compute cumulative distribution function.

        Args:
            returns: Array of return samples

        Returns:
            CDF values at bin edges
        """
        probs = self.get_probability_vector(returns)
        return np.cumsum(probs)

    def sample(
        self,
        probabilities: np.ndarray,
        num_samples: int,
        add_noise: bool = True,
    ) -> np.ndarray:
        """
        Sample continuous returns from a probability distribution.

        Args:
            probabilities: Probability vector of shape (num_bins,)
            num_samples: Number of samples to generate
            add_noise: Add uniform noise within bins

        Returns:
            Array of sampled returns
        """
        # Normalize probabilities
        probs = np.asarray(probabilities, dtype=np.float64)
        probs = np.maximum(probs, 0)
        if probs.sum() > 0:
            probs /= probs.sum()
        else:
            probs = np.ones(self.num_bins) / self.num_bins

        # Sample bin indices
        indices = np.random.choice(self.num_bins, size=num_samples, p=probs)

        # Convert to continuous
        samples = self.bin_centers[indices]

        if add_noise:
            # Add uniform noise within each bin
            noise = np.random.uniform(
                -self.bin_width / 2,
                self.bin_width / 2,
                size=num_samples,
            )
            samples = samples + noise

        return samples

    def compute_moments(self, probabilities: np.ndarray) -> dict[str, float]:
        """
        Compute moments of the distribution.

        Args:
            probabilities: Probability vector

        Returns:
            Dictionary with mean, variance, skewness, kurtosis
        """
        probs = np.asarray(probabilities, dtype=np.float64)
        if probs.sum() > 0:
            probs /= probs.sum()

        # Mean
        mean = np.sum(probs * self.bin_centers)

        # Variance
        variance = np.sum(probs * (self.bin_centers - mean) ** 2)
        std = np.sqrt(variance)

        # Skewness
        if std > 0:
            skewness = np.sum(probs * ((self.bin_centers - mean) / std) ** 3)
        else:
            skewness = 0.0

        # Kurtosis (excess)
        if std > 0:
            kurtosis = np.sum(probs * ((self.bin_centers - mean) / std) ** 4) - 3
        else:
            kurtosis = 0.0

        return {
            "mean": float(mean),
            "variance": float(variance),
            "std": float(std),
            "skewness": float(skewness),
            "kurtosis": float(kurtosis),
        }

    def compute_var(
        self,
        probabilities: np.ndarray,
        confidence: float = 0.95,
    ) -> float:
        """
        Compute Value at Risk from probability distribution.

        Args:
            probabilities: Probability vector
            confidence: Confidence level (e.g., 0.95 for 95% VaR)

        Returns:
            VaR (negative of the percentile return)
        """
        probs = np.asarray(probabilities, dtype=np.float64)
        if probs.sum() > 0:
            probs /= probs.sum()

        cdf = np.cumsum(probs)
        percentile = 1 - confidence

        # Find first bin where CDF exceeds percentile
        idx = np.searchsorted(cdf, percentile)
        idx = min(idx, self.num_bins - 1)

        return -self.bin_centers[idx]

    def compute_cvar(
        self,
        probabilities: np.ndarray,
        confidence: float = 0.95,
    ) -> float:
        """
        Compute Conditional Value at Risk (Expected Shortfall).

        Args:
            probabilities: Probability vector
            confidence: Confidence level

        Returns:
            CVaR (negative of expected return in tail)
        """
        probs = np.asarray(probabilities, dtype=np.float64)
        if probs.sum() > 0:
            probs /= probs.sum()

        cdf = np.cumsum(probs)
        percentile = 1 - confidence

        # Find tail bins
        tail_mask = cdf <= percentile
        if not tail_mask.any():
            # Use first bin if no bins in tail
            return -self.bin_centers[0]

        # Expected value in tail
        tail_probs = probs[tail_mask]
        tail_centers = self.bin_centers[tail_mask]

        if tail_probs.sum() > 0:
            cvar = np.sum(tail_probs * tail_centers) / tail_probs.sum()
        else:
            cvar = self.bin_centers[0]

        return -cvar


def create_discretizer(config: Optional[DiscretizationConfig] = None) -> ReturnDiscretizer:
    """
    Create a return discretizer with the given or default configuration.

    Args:
        config: Optional configuration

    Returns:
        Configured ReturnDiscretizer
    """
    if config is None:
        return ReturnDiscretizer(
            num_bins=settings.tensor.default_physical_dim,
            return_min=settings.tensor.return_min,
            return_max=settings.tensor.return_max,
        )

    return ReturnDiscretizer(
        num_bins=config.num_bins,
        return_min=config.return_min,
        return_max=config.return_max,
        smooth_boundaries=config.smooth_boundaries,
    )
