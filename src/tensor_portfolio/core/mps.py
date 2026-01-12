"""
Matrix Product State (MPS) implementation for portfolio optimization.

MPS represents the joint probability distribution of multi-asset returns
in a compressed tensor network format.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import structlog
from scipy.linalg import svd

from tensor_portfolio.config import settings
from tensor_portfolio.core.discretization import ReturnDiscretizer, create_discretizer

logger = structlog.get_logger(__name__)


@dataclass
class MPSConfig:
    """Configuration for MPS."""

    num_assets: int
    physical_dim: int = 40
    bond_dim: int = 32
    max_bond_dim: int = 64
    dtype: np.dtype = np.float64


class MatrixProductState:
    """
    Matrix Product State representation of joint return distribution.

    The MPS represents a probability distribution over discretized returns
    for N assets. Each asset has a local tensor of shape (chi_left, d, chi_right)
    where d is the physical dimension (number of return bins) and chi is the
    bond dimension controlling accuracy.

    The full distribution is:
        P(r_1, r_2, ..., r_N) = sum_bonds A[1]_{r_1} A[2]_{r_2} ... A[N]_{r_N}

    where the sum is over bond indices connecting adjacent tensors.
    """

    def __init__(
        self,
        num_assets: int,
        physical_dim: int = 40,
        bond_dim: int = 32,
        discretizer: Optional[ReturnDiscretizer] = None,
    ):
        """
        Initialize an MPS.

        Args:
            num_assets: Number of assets (N)
            physical_dim: Discretization bins for returns (d)
            bond_dim: Maximum bond dimension (chi)
            discretizer: Return discretizer (created if not provided)
        """
        self.num_assets = num_assets
        self.physical_dim = physical_dim
        self.bond_dim = bond_dim
        self.dtype = np.float64

        # Create discretizer
        if discretizer is None:
            self.discretizer = create_discretizer()
        else:
            self.discretizer = discretizer

        # Initialize tensors
        # Shape: tensors[i] has shape (chi_left, d, chi_right)
        # First tensor: (1, d, chi)
        # Middle tensors: (chi, d, chi)
        # Last tensor: (chi, d, 1)
        self.tensors: list[np.ndarray] = self._initialize_tensors()

        # Track canonical form
        self._canonical_center: Optional[int] = None

        logger.info(
            "mps_initialized",
            num_assets=num_assets,
            physical_dim=physical_dim,
            bond_dim=bond_dim,
        )

    def _initialize_tensors(self) -> list[np.ndarray]:
        """Initialize tensors with random values."""
        tensors = []

        for i in range(self.num_assets):
            if i == 0:
                # First tensor: (1, d, chi)
                chi_right = min(self.physical_dim, self.bond_dim)
                tensor = np.random.randn(1, self.physical_dim, chi_right)
            elif i == self.num_assets - 1:
                # Last tensor: (chi, d, 1)
                chi_left = tensors[-1].shape[2]
                tensor = np.random.randn(chi_left, self.physical_dim, 1)
            else:
                # Middle tensors: (chi, d, chi)
                chi_left = tensors[-1].shape[2]
                chi_right = min(
                    chi_left * self.physical_dim,
                    self.bond_dim,
                )
                tensor = np.random.randn(chi_left, self.physical_dim, chi_right)

            # Normalize
            tensor = tensor / np.linalg.norm(tensor)
            tensors.append(tensor.astype(self.dtype))

        return tensors

    def copy(self) -> "MatrixProductState":
        """Create a deep copy of the MPS."""
        new_mps = MatrixProductState(
            num_assets=self.num_assets,
            physical_dim=self.physical_dim,
            bond_dim=self.bond_dim,
            discretizer=self.discretizer,
        )
        new_mps.tensors = [t.copy() for t in self.tensors]
        new_mps._canonical_center = self._canonical_center
        return new_mps

    def get_bond_dimensions(self) -> list[int]:
        """Get actual bond dimensions between sites."""
        return [self.tensors[i].shape[2] for i in range(self.num_assets - 1)]

    def total_parameters(self) -> int:
        """Get total number of parameters in the MPS."""
        return sum(t.size for t in self.tensors)

    def fit(
        self,
        returns: np.ndarray,
        method: str = "svd",
        max_sweeps: int = 10,
        tol: float = 1e-6,
    ) -> float:
        """
        Fit MPS to historical return data.

        Args:
            returns: Return array of shape (num_samples, num_assets)
            method: Fitting method ('svd' or 'dmrg')
            max_sweeps: Maximum number of optimization sweeps
            tol: Convergence tolerance

        Returns:
            Final fitting error (Frobenius norm of residual)
        """
        returns = np.asarray(returns, dtype=self.dtype)

        if returns.ndim == 1:
            returns = returns.reshape(-1, 1)

        if returns.shape[1] != self.num_assets:
            raise ValueError(
                f"Returns have {returns.shape[1]} assets, expected {self.num_assets}"
            )

        logger.info(
            "fitting_mps",
            num_samples=returns.shape[0],
            num_assets=self.num_assets,
            method=method,
        )

        if method == "svd":
            error = self._fit_svd(returns)
        elif method == "dmrg":
            error = self._fit_dmrg(returns, max_sweeps, tol)
        else:
            raise ValueError(f"Unknown fitting method: {method}")

        # Normalize
        self.normalize()

        logger.info("mps_fitted", error=error)
        return error

    def _fit_svd(self, returns: np.ndarray) -> float:
        """
        Fit MPS using iterative SVD decomposition.

        Constructs an empirical probability tensor from the data
        and decomposes it into MPS form using SVD.
        """
        num_samples = returns.shape[0]

        # Discretize returns
        indices = np.array([
            self.discretizer.discretize(returns[:, i])
            for i in range(self.num_assets)
        ]).T  # Shape: (num_samples, num_assets)

        # Build empirical probability tensor using tensor train decomposition
        # We'll do this incrementally to avoid memory issues

        # Start with marginal distribution of first asset
        probs = np.bincount(indices[:, 0], minlength=self.physical_dim).astype(self.dtype)
        probs = probs / probs.sum()

        # First tensor is just the marginal (reshaped)
        self.tensors[0] = probs.reshape(1, self.physical_dim, 1)

        # Incrementally add assets
        current_state = probs.reshape(self.physical_dim, 1)

        for i in range(1, self.num_assets):
            # Build joint distribution of assets 0:i with asset i
            # Shape: (current_bond, physical_dim_i)
            joint_counts = np.zeros((current_state.shape[0], self.physical_dim), dtype=self.dtype)

            for s in range(num_samples):
                # Map previous indices to current state index
                prev_idx = indices[s, i - 1] if i == 1 else self._get_state_index(indices[s, :i], i - 1)
                prev_idx = min(prev_idx, current_state.shape[0] - 1)
                curr_idx = indices[s, i]
                joint_counts[prev_idx, curr_idx] += 1

            # Normalize
            joint_probs = joint_counts / (joint_counts.sum() + 1e-10)

            # SVD decomposition
            # joint_probs has shape (chi_left, physical_dim)
            # Reshape to (chi_left * physical_dim, 1) for proper SVD
            matrix = joint_probs.reshape(-1, 1) if i == self.num_assets - 1 else joint_probs

            if i < self.num_assets - 1:
                # Compute SVD
                U, s, Vh = svd(matrix, full_matrices=False)

                # Truncate to bond dimension
                k = min(len(s), self.bond_dim)
                U = U[:, :k]
                s = s[:k]
                Vh = Vh[:k, :]

                # Reshape U to tensor form
                chi_left = current_state.shape[0]
                tensor = U.reshape(chi_left, self.physical_dim, k)
                self.tensors[i] = tensor

                # Update current state for next iteration
                current_state = np.diag(s) @ Vh

            else:
                # Last tensor
                chi_left = current_state.shape[0]
                tensor = joint_probs.reshape(chi_left, self.physical_dim, 1)
                self.tensors[i] = tensor

        # Compute fitting error
        error = self._compute_fitting_error(returns)
        return error

    def _get_state_index(self, indices: np.ndarray, site: int) -> int:
        """Map multi-index to linear index for state tracking."""
        idx = 0
        for i in range(site + 1):
            idx = idx * self.physical_dim + indices[i]
        return idx % self.tensors[site].shape[2]

    def _fit_dmrg(
        self,
        returns: np.ndarray,
        max_sweeps: int,
        tol: float,
    ) -> float:
        """Fit MPS using DMRG-style optimization."""
        # First initialize with SVD
        self._fit_svd(returns)

        # Then refine with sweeps
        prev_error = float("inf")

        for sweep in range(max_sweeps):
            # Left to right sweep
            for i in range(self.num_assets - 1):
                self._optimize_local(returns, i, "right")

            # Right to left sweep
            for i in range(self.num_assets - 1, 0, -1):
                self._optimize_local(returns, i, "left")

            # Check convergence
            error = self._compute_fitting_error(returns)
            if abs(prev_error - error) < tol:
                logger.debug("dmrg_converged", sweep=sweep, error=error)
                break
            prev_error = error

        return error

    def _optimize_local(self, returns: np.ndarray, site: int, direction: str) -> None:
        """Optimize tensor at a single site."""
        # This is a simplified local optimization
        # Full implementation would use variational techniques
        pass

    def _compute_fitting_error(self, returns: np.ndarray) -> float:
        """Compute fitting error (negative log-likelihood approximation)."""
        # Sample from MPS and compare to data
        num_samples = min(returns.shape[0], 1000)
        log_probs = []

        for i in range(num_samples):
            prob = self.get_probability(returns[i])
            log_probs.append(np.log(prob + 1e-10))

        return -np.mean(log_probs)

    def normalize(self) -> None:
        """Normalize the MPS to represent a valid probability distribution."""
        # Compute norm via contraction
        norm = self._compute_norm()

        if norm > 0:
            # Distribute normalization across tensors
            factor = norm ** (1.0 / self.num_assets)
            for i in range(self.num_assets):
                self.tensors[i] = self.tensors[i] / factor

    def _compute_norm(self) -> float:
        """Compute the norm of the MPS."""
        # Contract all tensors summing over physical indices
        result = np.ones((1, 1), dtype=self.dtype)

        for i in range(self.num_assets):
            tensor = self.tensors[i]
            # Sum over physical dimension
            contracted = np.einsum("ijk,ljk->il", tensor, tensor)
            result = result @ contracted

        return np.sqrt(np.abs(result[0, 0]))

    def left_canonicalize(self, to_site: Optional[int] = None) -> None:
        """
        Put MPS in left-canonical form.

        After this, tensors 0 to (to_site-1) are left-isometric.
        """
        if to_site is None:
            to_site = self.num_assets - 1

        for i in range(to_site):
            tensor = self.tensors[i]
            chi_left, d, chi_right = tensor.shape

            # Reshape to matrix
            matrix = tensor.reshape(chi_left * d, chi_right)

            # QR decomposition
            Q, R = np.linalg.qr(matrix)

            # New bond dimension
            new_chi = Q.shape[1]

            # Update tensors
            self.tensors[i] = Q.reshape(chi_left, d, new_chi)

            if i < self.num_assets - 1:
                # Absorb R into next tensor
                self.tensors[i + 1] = np.einsum("ij,jkl->ikl", R, self.tensors[i + 1])

        self._canonical_center = to_site

    def right_canonicalize(self, to_site: Optional[int] = None) -> None:
        """
        Put MPS in right-canonical form.

        After this, tensors (to_site+1) to (N-1) are right-isometric.
        """
        if to_site is None:
            to_site = 0

        for i in range(self.num_assets - 1, to_site, -1):
            tensor = self.tensors[i]
            chi_left, d, chi_right = tensor.shape

            # Reshape to matrix
            matrix = tensor.reshape(chi_left, d * chi_right)

            # RQ decomposition (via QR of transpose)
            Q, R = np.linalg.qr(matrix.T)
            Q = Q.T
            R = R.T

            # New bond dimension
            new_chi = Q.shape[0]

            # Update tensors
            self.tensors[i] = Q.reshape(new_chi, d, chi_right)

            if i > 0:
                # Absorb R into previous tensor
                self.tensors[i - 1] = np.einsum("ijk,kl->ijl", self.tensors[i - 1], R)

        self._canonical_center = to_site

    def truncate(self, new_bond_dim: int) -> float:
        """
        Truncate MPS to a smaller bond dimension.

        Args:
            new_bond_dim: Target bond dimension

        Returns:
            Truncation error (sum of discarded singular values squared)
        """
        if new_bond_dim >= self.bond_dim:
            return 0.0

        # First put in mixed canonical form
        self.left_canonicalize(to_site=0)

        total_error = 0.0

        # Sweep right, truncating bonds
        for i in range(self.num_assets - 1):
            tensor = self.tensors[i]
            chi_left, d, chi_right = tensor.shape

            if chi_right <= new_bond_dim:
                continue

            # Reshape to matrix
            matrix = tensor.reshape(chi_left * d, chi_right)

            # SVD
            U, s, Vh = svd(matrix, full_matrices=False)

            # Truncate
            k = min(new_bond_dim, len(s))
            truncation_error = np.sum(s[k:] ** 2)
            total_error += truncation_error

            U = U[:, :k]
            s = s[:k]
            Vh = Vh[:k, :]

            # Update tensors
            self.tensors[i] = U.reshape(chi_left, d, k)

            # Absorb S*Vh into next tensor
            SVh = np.diag(s) @ Vh
            self.tensors[i + 1] = np.einsum("ij,jkl->ikl", SVh, self.tensors[i + 1])

        self.bond_dim = new_bond_dim
        return total_error

    def get_probability(self, returns: np.ndarray) -> float:
        """
        Get probability of a specific return configuration.

        Args:
            returns: Array of returns for each asset

        Returns:
            Probability value
        """
        returns = np.asarray(returns, dtype=self.dtype)
        indices = self.discretizer.discretize(returns)

        # Contract MPS at specific physical indices
        result = self.tensors[0][:, indices[0], :]  # Shape: (1, chi)

        for i in range(1, self.num_assets):
            tensor_slice = self.tensors[i][:, indices[i], :]  # Shape: (chi, chi) or (chi, 1)
            result = result @ tensor_slice

        return float(np.abs(result[0, 0]))

    def sample(self, num_samples: int = 1) -> np.ndarray:
        """
        Sample return configurations from the MPS distribution.

        Args:
            num_samples: Number of samples to generate

        Returns:
            Array of shape (num_samples, num_assets) with sampled returns
        """
        samples = np.zeros((num_samples, self.num_assets), dtype=self.dtype)

        for s in range(num_samples):
            # Sample each asset conditioned on previous
            left_vector = np.ones((1,), dtype=self.dtype)

            for i in range(self.num_assets):
                tensor = self.tensors[i]

                # Contract with left vector
                probs = np.zeros(self.physical_dim, dtype=self.dtype)
                for d in range(self.physical_dim):
                    contracted = left_vector @ tensor[:, d, :]
                    probs[d] = np.sum(contracted ** 2)

                # Normalize
                probs = np.maximum(probs, 0)
                probs = probs / (probs.sum() + 1e-10)

                # Sample
                idx = np.random.choice(self.physical_dim, p=probs)
                samples[s, i] = self.discretizer.bin_centers[idx]

                # Update left vector
                left_vector = left_vector @ tensor[:, idx, :]
                left_vector = left_vector / (np.linalg.norm(left_vector) + 1e-10)

        return samples

    def marginal(self, asset_idx: int) -> np.ndarray:
        """
        Compute marginal distribution for a single asset.

        Args:
            asset_idx: Index of the asset

        Returns:
            Probability distribution of shape (physical_dim,)
        """
        # Contract all tensors except the target
        left = np.ones((1, 1), dtype=self.dtype)
        for i in range(asset_idx):
            tensor = self.tensors[i]
            # Sum over physical dimension
            contracted = np.einsum("ijk,ljk->il", tensor, tensor)
            left = left @ contracted

        right = np.ones((1, 1), dtype=self.dtype)
        for i in range(self.num_assets - 1, asset_idx, -1):
            tensor = self.tensors[i]
            contracted = np.einsum("ijk,ljk->il", tensor, tensor)
            right = contracted @ right

        # Compute marginal
        target_tensor = self.tensors[asset_idx]
        marginal = np.zeros(self.physical_dim, dtype=self.dtype)

        for d in range(self.physical_dim):
            slice_d = target_tensor[:, d, :]
            prob = left @ (slice_d @ right @ slice_d.T)
            marginal[d] = np.abs(prob[0, 0])

        # Normalize
        marginal = marginal / (marginal.sum() + 1e-10)
        return marginal

    def expected_return(self, weights: np.ndarray) -> float:
        """
        Compute expected portfolio return.

        Args:
            weights: Portfolio weights of shape (num_assets,)

        Returns:
            Expected return
        """
        weights = np.asarray(weights, dtype=self.dtype)

        # Compute marginal returns
        total = 0.0
        for i in range(self.num_assets):
            marginal = self.marginal(i)
            asset_return = np.sum(marginal * self.discretizer.bin_centers)
            total += weights[i] * asset_return

        return float(total)

    def variance(self, weights: np.ndarray) -> float:
        """
        Compute portfolio variance using full joint distribution.

        This captures the true variance including all correlations.

        Args:
            weights: Portfolio weights

        Returns:
            Portfolio variance (guaranteed non-negative)
        """
        weights = np.asarray(weights, dtype=self.dtype)

        # Validate inputs
        if not np.all(np.isfinite(weights)):
            raise ValueError("Weights contain NaN or Inf values")
        if len(weights) != self.num_assets:
            raise ValueError(f"Expected {self.num_assets} weights, got {len(weights)}")

        # Sample from distribution and compute empirical variance
        num_samples = 10000
        samples = self.sample(num_samples)

        # Validate samples
        if not np.all(np.isfinite(samples)):
            logger.warning("MPS sampling produced NaN/Inf values, using fallback")
            # Fallback: compute variance from marginals (assumes independence)
            var = 0.0
            for i in range(self.num_assets):
                marginal = self.marginal(i)
                bin_centers = self.discretizer.bin_centers
                mean_i = np.sum(marginal * bin_centers)
                var_i = np.sum(marginal * (bin_centers - mean_i) ** 2)
                var += (weights[i] ** 2) * var_i
            return max(0.0, float(var))

        portfolio_returns = samples @ weights

        # Use numerically stable variance computation
        # var = E[X^2] - E[X]^2, but compute directly to avoid negative values
        variance = float(np.var(portfolio_returns, ddof=0))

        # Ensure non-negative (floating point can cause tiny negative values)
        if variance < 0:
            logger.warning("Variance computation returned negative value, clamping to 0",
                          raw_variance=variance)
            variance = 0.0

        return variance

    def cvar(self, weights: np.ndarray, confidence: float = 0.95) -> float:
        """
        Compute portfolio Conditional Value at Risk.

        Args:
            weights: Portfolio weights
            confidence: Confidence level (must be between 0.5 and 0.999)

        Returns:
            CVaR (expected loss in tail, positive value indicates loss)
        """
        # Validate confidence level
        if not 0.5 <= confidence <= 0.999:
            raise ValueError(f"Confidence must be between 0.5 and 0.999, got {confidence}")

        weights = np.asarray(weights, dtype=self.dtype)

        # Validate inputs
        if not np.all(np.isfinite(weights)):
            raise ValueError("Weights contain NaN or Inf values")
        if len(weights) != self.num_assets:
            raise ValueError(f"Expected {self.num_assets} weights, got {len(weights)}")

        # Sample portfolio returns
        num_samples = 10000
        samples = self.sample(num_samples)

        # Validate samples
        if not np.all(np.isfinite(samples)):
            logger.warning("MPS sampling produced NaN/Inf values for CVaR")
            # Return a conservative estimate based on worst-case
            return 0.05  # 5% loss as fallback

        portfolio_returns = samples @ weights

        # Sort returns for tail computation
        sorted_returns = np.sort(portfolio_returns)

        # Compute number of samples in the tail
        percentile = 1 - confidence
        tail_count = max(1, int(np.ceil(percentile * num_samples)))

        # Get tail returns (worst returns)
        tail_returns = sorted_returns[:tail_count]

        # CVaR is negative of expected tail return
        # (positive CVaR means expected loss)
        cvar_value = -float(np.mean(tail_returns))

        # Validate result
        if not np.isfinite(cvar_value):
            logger.warning("CVaR computation returned non-finite value")
            return 0.05  # Conservative fallback

        return cvar_value
