"""
Matrix Product State (MPS) implementation for portfolio optimization.

MPS represents the joint probability distribution of multi-asset returns
in a compressed tensor network format.
"""

from dataclasses import dataclass

import numpy as np
import structlog
from scipy.linalg import svd

from tensor_portfolio.core.discretization import ReturnDiscretizer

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
        discretizer: ReturnDiscretizer | None = None,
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

        # Create discretizer with matching physical dimension
        if discretizer is None:
            self.discretizer = ReturnDiscretizer(num_bins=physical_dim)
        else:
            self.discretizer = discretizer

        # Initialize tensors
        # Shape: tensors[i] has shape (chi_left, d, chi_right)
        # First tensor: (1, d, chi)
        # Middle tensors: (chi, d, chi)
        # Last tensor: (chi, d, 1)
        self.tensors: list[np.ndarray] = self._initialize_tensors()

        # Track canonical form
        self._canonical_center: int | None = None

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

        if returns.shape[0] == 0:
            raise ValueError("Returns array is empty (0 samples)")

        if returns.shape[1] != self.num_assets:
            raise ValueError(f"Returns have {returns.shape[1]} assets, expected {self.num_assets}")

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
        and decomposes it into MPS form using sequential SVD.

        The algorithm builds joint distributions between consecutive assets
        and uses SVD to compress the representation while preserving
        the most significant correlations.
        """
        num_samples = returns.shape[0]

        # Discretize returns
        indices = np.array(
            [self.discretizer.discretize(returns[:, i]) for i in range(self.num_assets)]
        ).T  # Shape: (num_samples, num_assets)

        # Build empirical probability tensor using tensor train decomposition
        # First tensor: marginal distribution of first asset
        probs = np.bincount(indices[:, 0], minlength=self.physical_dim).astype(self.dtype)
        probs = probs / (probs.sum() + 1e-10)

        # First tensor has shape (1, physical_dim, chi_right)
        # We'll determine chi_right from SVD of joint distribution with next asset
        if self.num_assets == 1:
            self.tensors[0] = probs.reshape(1, self.physical_dim, 1)
            return 0.0

        # Build joint distribution P(asset_0, asset_1)
        joint_01 = np.zeros((self.physical_dim, self.physical_dim), dtype=self.dtype)
        for s in range(num_samples):
            joint_01[indices[s, 0], indices[s, 1]] += 1
        joint_01 = joint_01 / (joint_01.sum() + 1e-10)

        # SVD: joint_01 = U @ diag(s) @ Vh
        # U has shape (physical_dim, k), Vh has shape (k, physical_dim)
        U, s, Vh = svd(joint_01, full_matrices=False)

        # Truncate to bond dimension
        k = min(len(s), self.bond_dim, self.physical_dim)
        U = U[:, :k]
        s = s[:k]
        Vh = Vh[:k, :]

        # First tensor: (1, physical_dim, k)
        # We absorb sqrt(s) into both tensors for symmetry
        sqrt_s = np.sqrt(s + 1e-10)
        self.tensors[0] = (U * sqrt_s).reshape(1, self.physical_dim, k)

        # State matrix carries the right part: sqrt(s) @ Vh
        # Shape: (k, physical_dim)
        state_matrix = sqrt_s[:, np.newaxis] * Vh

        # Process middle and last tensors
        for i in range(1, self.num_assets):
            chi_left = state_matrix.shape[0]

            if i == self.num_assets - 1:
                # Last tensor: (chi_left, physical_dim, 1)
                # Just use the state matrix as the tensor
                self.tensors[i] = state_matrix.reshape(chi_left, self.physical_dim, 1)
            else:
                # Build conditional distribution P(asset_{i+1} | asset_i)
                # We need to combine with current state
                joint_next = np.zeros((self.physical_dim, self.physical_dim), dtype=self.dtype)
                for s_idx in range(num_samples):
                    joint_next[indices[s_idx, i], indices[s_idx, i + 1]] += 1
                joint_next = joint_next / (joint_next.sum() + 1e-10)

                # Combine state_matrix with joint_next
                # state_matrix: (chi_left, physical_dim)
                # joint_next: (physical_dim, physical_dim)
                # Result: (chi_left, physical_dim, physical_dim)
                # Reshape to (chi_left * physical_dim, physical_dim) for SVD
                combined = np.einsum("ij,jk->ijk", state_matrix, joint_next)
                matrix = combined.reshape(chi_left * self.physical_dim, self.physical_dim)

                # SVD
                U, s_vals, Vh = svd(matrix, full_matrices=False)

                # Truncate
                k = min(len(s_vals), self.bond_dim)
                U = U[:, :k]
                s_vals = s_vals[:k]
                Vh = Vh[:k, :]

                # Reshape U to tensor: (chi_left, physical_dim, k)
                self.tensors[i] = U.reshape(chi_left, self.physical_dim, k)

                # Update state matrix: sqrt(s) @ Vh
                sqrt_s = np.sqrt(s_vals + 1e-10)
                state_matrix = sqrt_s[:, np.newaxis] * Vh

        # Normalize the MPS
        self.normalize()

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
        """
        Optimize tensor at a single site using gradient-based optimization.

        This implements a variational update that maximizes the likelihood
        of the observed returns at the given site.

        Args:
            returns: Return data of shape (num_samples, num_assets)
            site: Site index to optimize
            direction: 'right' or 'left' for sweep direction
        """
        from scipy.optimize import minimize

        num_samples = returns.shape[0]

        # Discretize returns for this site
        indices = self.discretizer.discretize(returns[:, site])

        # Get tensor shape
        tensor = self.tensors[site]
        chi_left, d, chi_right = tensor.shape

        # Build left environment (contraction of all tensors to the left)
        if site == 0:
            left_envs = np.ones((num_samples, 1), dtype=self.dtype)
        else:
            left_envs = np.ones((num_samples, 1), dtype=self.dtype)
            for i in range(site):
                site_indices = self.discretizer.discretize(returns[:, i])
                new_left = np.zeros((num_samples, self.tensors[i].shape[2]), dtype=self.dtype)
                for s in range(num_samples):
                    new_left[s] = left_envs[s] @ self.tensors[i][:, site_indices[s], :]
                left_envs = new_left

        # Build right environment (contraction of all tensors to the right)
        if site == self.num_assets - 1:
            right_envs = np.ones((num_samples, 1), dtype=self.dtype)
        else:
            right_envs = np.ones((num_samples, 1), dtype=self.dtype)
            for i in range(self.num_assets - 1, site, -1):
                site_indices = self.discretizer.discretize(returns[:, i])
                new_right = np.zeros((num_samples, self.tensors[i].shape[0]), dtype=self.dtype)
                for s in range(num_samples):
                    result = self.tensors[i][:, site_indices[s], :] @ right_envs[s].reshape(-1, 1)
                    new_right[s] = result.flatten()
                right_envs = new_right

        # Define objective function (negative log-likelihood)
        def objective(flat_tensor):
            tensor_reshaped = flat_tensor.reshape(chi_left, d, chi_right)

            # Compute probabilities for all samples
            log_likelihood = 0.0
            for s in range(num_samples):
                idx = indices[s]
                # Contract: left_env @ tensor[:, idx, :] @ right_env
                prob = left_envs[s] @ tensor_reshaped[:, idx, :] @ right_envs[s].reshape(-1, 1)
                prob = float(np.abs(prob.item())) ** 2
                log_likelihood += np.log(prob + 1e-10)

            return -log_likelihood / num_samples

        # Define gradient (numerical for stability)
        def gradient(flat_tensor):
            eps = 1e-7
            grad = np.zeros_like(flat_tensor)
            f0 = objective(flat_tensor)
            for i in range(len(flat_tensor)):
                flat_tensor[i] += eps
                grad[i] = (objective(flat_tensor) - f0) / eps
                flat_tensor[i] -= eps
            return grad

        # Optimize
        initial = tensor.flatten()
        result = minimize(
            objective,
            initial,
            method="L-BFGS-B",
            jac=gradient,
            options={"maxiter": 50, "disp": False},
        )

        # Update tensor
        new_tensor = result.x.reshape(chi_left, d, chi_right)

        # Normalize the tensor
        norm = np.linalg.norm(new_tensor)
        if norm > 0:
            new_tensor = new_tensor / norm

        self.tensors[site] = new_tensor

        # Move canonical center based on direction
        if direction == "right" and site < self.num_assets - 1:
            # QR decomposition and absorb R into next tensor
            matrix = new_tensor.reshape(chi_left * d, chi_right)
            Q, R = np.linalg.qr(matrix)
            new_chi = Q.shape[1]
            self.tensors[site] = Q.reshape(chi_left, d, new_chi)
            self.tensors[site + 1] = np.einsum("ij,jkl->ikl", R, self.tensors[site + 1])

        elif direction == "left" and site > 0:
            # RQ decomposition and absorb R into previous tensor
            matrix = new_tensor.reshape(chi_left, d * chi_right)
            Q, R = np.linalg.qr(matrix.T)
            Q = Q.T
            R = R.T
            new_chi = Q.shape[0]
            self.tensors[site] = Q.reshape(new_chi, d, chi_right)
            self.tensors[site - 1] = np.einsum("ijk,kl->ijl", self.tensors[site - 1], R)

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
        """
        Compute the norm of the MPS using transfer matrix contraction.

        The norm is computed by contracting the MPS with its conjugate,
        summing over all physical indices.
        """
        # Start with identity for leftmost bond (chi_left = 1)
        # Result has shape (chi_left, chi_left) representing <left|
        result = np.array([[1.0]], dtype=self.dtype)

        for i in range(self.num_assets):
            tensor = self.tensors[i]
            chi_left, d, chi_right = tensor.shape

            # Transfer matrix: contract over physical index
            # T[a,a',b,b'] = sum_s A[a,s,b] * A[a',s,b']
            # For efficiency, compute result' = result @ T by:
            # result'[b, b'] = sum_{a,a'} result[a,a'] * sum_s A[a,s,b] * A[a',s,b']

            # Reshape result to match tensor dimensions
            if result.shape != (chi_left, chi_left):
                # Handle dimension mismatch by padding or truncating
                new_result = np.zeros((chi_left, chi_left), dtype=self.dtype)
                min_dim = min(result.shape[0], chi_left)
                new_result[:min_dim, :min_dim] = result[:min_dim, :min_dim]
                result = new_result

            # Contract: new_result[b,b'] = sum_{a,a',s} result[a,a'] * A[a,s,b] * A[a',s,b']
            # = sum_s (sum_a result[a,:] @ A[a,s,:])^T @ (sum_a' A[a',s,:])
            new_result = np.zeros((chi_right, chi_right), dtype=self.dtype)
            for s in range(d):
                # A_s has shape (chi_left, chi_right)
                A_s = tensor[:, s, :]
                # result @ A_s has shape (chi_left, chi_right)
                result @ A_s
                # (left_contracted)^T @ A_s = A_s^T @ result^T @ A_s
                # But we want sum_a,a' result[a,a'] * A[a,s,b] * A[a',s,b']
                # = (A_s^T @ result @ A_s)[b, b']... no that's wrong
                # Let's do it explicitly:
                # new_result[b,b'] += sum_{a,a'} result[a,a'] * A[a,s,b] * A[a',s,b']
                #                  = sum_a (result @ A_s)[a, b'] * A[a,s,b]
                #                  = (A_s.T @ (result @ A_s))[b, b']... still not right
                # Actually: = A_s.T @ result @ A_s
                new_result += A_s.T @ result @ A_s

            result = new_result

        # Result should be (1, 1) for a properly formed MPS
        return np.sqrt(np.abs(result.sum()))

    def left_canonicalize(self, to_site: int | None = None) -> None:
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

    def right_canonicalize(self, to_site: int | None = None) -> None:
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

        Uses direct sampling with proper conditional probabilities.

        Args:
            num_samples: Number of samples to generate

        Returns:
            Array of shape (num_samples, num_assets) with sampled returns
        """
        samples = np.zeros((num_samples, self.num_assets), dtype=self.dtype)

        # Precompute right environments for efficient sampling
        # right_envs[i] represents the contraction of tensors i+1 to end
        right_envs = [None] * (self.num_assets + 1)
        right_envs[self.num_assets] = np.array([[1.0]], dtype=self.dtype)

        for i in range(self.num_assets - 1, -1, -1):
            tensor = self.tensors[i]
            # Contract: R_new[a,b] = sum_{s,c,d} A[a,s,c] * A[b,s,d] * R[c,d]
            right_envs[i] = np.einsum(
                "asc, bsd, cd -> ab", tensor, tensor, right_envs[i + 1], optimize=True
            )

        for s in range(num_samples):
            # Left environment starts as identity for the dummy left bond
            left_env = np.array([[1.0]], dtype=self.dtype)

            for i in range(self.num_assets):
                tensor = self.tensors[i]
                right_env = right_envs[i + 1]

                # Compute probability for each physical state
                probs = np.zeros(self.physical_dim, dtype=self.dtype)
                for d in range(self.physical_dim):
                    slice_d = tensor[:, d, :]  # shape (chi_left, chi_right)
                    # P(d) = Tr(L * |d><d| * R)
                    prob = np.einsum(
                        "ab, ac, bd, cd ->", left_env, slice_d, slice_d, right_env, optimize=True
                    )
                    probs[d] = np.abs(prob)

                # Normalize to get valid probability distribution
                probs = np.maximum(probs, 0)
                total = probs.sum()
                if total < 1e-10:
                    # Fallback to uniform if all probs are zero
                    probs = np.ones(self.physical_dim, dtype=self.dtype) / self.physical_dim
                else:
                    probs = probs / total

                # Sample from the distribution
                idx = np.random.choice(self.physical_dim, p=probs)
                samples[s, i] = self.discretizer.bin_centers[idx]

                # Update left environment for the sampled state
                slice_idx = tensor[:, idx, :]  # shape (chi_left, chi_right)
                # new_L[c,d] = sum_{a,b} L[a,b] * A[a,idx,c] * A[b,idx,d]
                left_env = np.einsum(
                    "ab, ac, bd -> cd", left_env, slice_idx, slice_idx, optimize=True
                )
                # Normalize to prevent numerical overflow
                norm = np.sqrt(np.abs(np.trace(left_env)) + 1e-10)
                if norm > 1e-10:
                    left_env = left_env / norm

        return samples

    def marginal(self, asset_idx: int) -> np.ndarray:
        """
        Compute marginal distribution for a single asset.

        Args:
            asset_idx: Index of the asset

        Returns:
            Probability distribution of shape (physical_dim,)
        """
        # Build left environment: contract tensors 0 to asset_idx-1
        # L[α, α'] represents the contraction of |ψ><ψ| from the left
        chi_left = self.tensors[0].shape[0]  # Should be 1 for first tensor
        left = np.eye(chi_left, dtype=self.dtype)

        for i in range(asset_idx):
            tensor = self.tensors[i]
            # Transfer matrix: new_L[α_R, α'_R] = Σ_{α_L, α'_L, s} L[α_L, α'_L] * A[α_L, s, α_R] * A[α'_L, s, α'_R]
            # Indices: L[a,b], A1[a,s,c], A2[b,s,d] -> contract a,b,s -> result [c,d]
            left = np.einsum("ab, asc, bsd -> cd", left, tensor, tensor, optimize=True)

        # Build right environment: contract tensors from num_assets-1 down to asset_idx+1
        chi_right = self.tensors[-1].shape[2]  # Should be 1 for last tensor
        right = np.eye(chi_right, dtype=self.dtype)

        for i in range(self.num_assets - 1, asset_idx, -1):
            tensor = self.tensors[i]
            # Transfer matrix: new_R[α_L, α'_L] = Σ_{α_R, α'_R, s} A[α_L, s, α_R] * A[α'_L, s, α'_R] * R[α_R, α'_R]
            # Indices: A1[a,s,c], A2[b,s,d], R[c,d] -> contract c,d,s -> result [a,b]
            right = np.einsum("asc, bsd, cd -> ab", tensor, tensor, right, optimize=True)

        # Compute marginal for each physical state
        target_tensor = self.tensors[asset_idx]
        marginal = np.zeros(self.physical_dim, dtype=self.dtype)

        for d in range(self.physical_dim):
            # Slice for physical state d: shape (chi_left, chi_right)
            slice_d = target_tensor[:, d, :]
            # Probability: Tr(L * |d><d| * R) = Σ_{α,α',β,β'} L[α,α'] * A[α,d,β] * A[α',d,β'] * R[β,β']
            prob = np.einsum("ab, ac, bd, cd ->", left, slice_d, slice_d, right, optimize=True)
            marginal[d] = np.abs(prob)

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

    def two_site_marginal(self, asset_i: int, asset_j: int) -> np.ndarray:
        """
        Compute two-site marginal distribution P(r_i, r_j).

        Args:
            asset_i: First asset index
            asset_j: Second asset index (must be >= asset_i)

        Returns:
            Joint probability distribution of shape (physical_dim, physical_dim)
        """
        if asset_i > asset_j:
            # Swap and transpose result
            return self.two_site_marginal(asset_j, asset_i).T

        if asset_i == asset_j:
            # Diagonal case - just return marginal as diagonal
            marginal = self.marginal(asset_i)
            return np.diag(marginal)

        # Build left environment up to asset_i
        chi_left = self.tensors[0].shape[0]
        left = np.eye(chi_left, dtype=self.dtype)
        for k in range(asset_i):
            tensor = self.tensors[k]
            left = np.einsum("ab, asc, bsd -> cd", left, tensor, tensor, optimize=True)

        # Build right environment from asset_j+1 to end
        chi_right = self.tensors[-1].shape[2]
        right = np.eye(chi_right, dtype=self.dtype)
        for k in range(self.num_assets - 1, asset_j, -1):
            tensor = self.tensors[k]
            right = np.einsum("asc, bsd, cd -> ab", tensor, tensor, right, optimize=True)

        # Contract intermediate tensors between i and j (exclusive)
        # These tensors should be traced over all physical indices
        middle = np.eye(self.tensors[asset_i].shape[2], dtype=self.dtype)
        for k in range(asset_i + 1, asset_j):
            tensor = self.tensors[k]
            middle = np.einsum("ab, asc, bsd -> cd", middle, tensor, tensor, optimize=True)

        # Compute joint distribution for all pairs (d_i, d_j)
        joint = np.zeros((self.physical_dim, self.physical_dim), dtype=self.dtype)
        tensor_i = self.tensors[asset_i]
        tensor_j = self.tensors[asset_j]

        for d_i in range(self.physical_dim):
            slice_i = tensor_i[:, d_i, :]  # (chi_left_i, chi_right_i)
            for d_j in range(self.physical_dim):
                slice_j = tensor_j[:, d_j, :]  # (chi_left_j, chi_right_j)
                # P(d_i, d_j) = Tr(left * slice_i * middle * slice_j * right)
                prob = np.einsum(
                    "ab, ac, bd, ce, df, ef ->",
                    left,
                    slice_i,
                    slice_i,
                    middle,
                    slice_j,
                    slice_j,
                    optimize=True,
                )
                # Simpler: contract sequentially
                # Actually the above einsum is complex. Let's do it step by step.
                pass

        # Simpler approach: compute the full contraction for each (d_i, d_j)
        for d_i in range(self.physical_dim):
            slice_i = tensor_i[:, d_i, :]
            # Left contribution after seeing d_i
            left_i = np.einsum("ab, ac, bd -> cd", left, slice_i, slice_i, optimize=True)
            # Apply middle transfer matrices
            curr = np.einsum("ab, bc -> ac", left_i, middle, optimize=True)

            for d_j in range(self.physical_dim):
                slice_j = tensor_j[:, d_j, :]
                # Right contribution for d_j
                prob = np.einsum("ab, ac, bd, cd ->", curr, slice_j, slice_j, right, optimize=True)
                joint[d_i, d_j] = np.abs(prob)

        # Normalize
        joint = joint / (joint.sum() + 1e-10)
        return joint

    def covariance_matrix(self) -> np.ndarray:
        """
        Compute and cache the covariance matrix of returns.

        Returns:
            Covariance matrix of shape (num_assets, num_assets)
        """
        # Check if we have a cached covariance matrix
        if hasattr(self, "_cached_covariance") and self._cached_covariance is not None:
            return self._cached_covariance

        bin_centers = self.discretizer.bin_centers

        # Compute marginal means E[r_i]
        means = np.zeros(self.num_assets, dtype=self.dtype)
        for i in range(self.num_assets):
            marginal = self.marginal(i)
            means[i] = np.sum(marginal * bin_centers)

        # Compute covariance matrix Cov[r_i, r_j] = E[r_i * r_j] - E[r_i] * E[r_j]
        cov = np.zeros((self.num_assets, self.num_assets), dtype=self.dtype)

        for i in range(self.num_assets):
            for j in range(i, self.num_assets):
                if i == j:
                    # Variance: E[r_i^2] - E[r_i]^2
                    marginal = self.marginal(i)
                    E_r2 = np.sum(marginal * (bin_centers**2))
                    cov[i, i] = E_r2 - means[i] ** 2
                else:
                    # Covariance: E[r_i * r_j] - E[r_i] * E[r_j]
                    joint = self.two_site_marginal(i, j)
                    E_rirj = np.sum(joint * np.outer(bin_centers, bin_centers))
                    cov[i, j] = E_rirj - means[i] * means[j]
                    cov[j, i] = cov[i, j]

        # Cache the result
        self._cached_covariance = cov
        logger.debug("covariance_matrix_computed", num_assets=self.num_assets)
        return cov

    def variance(self, weights: np.ndarray) -> float:
        """
        Compute portfolio variance using cached covariance matrix.

        Computes Var(w^T r) = w^T Cov(r) w using cached covariance matrix.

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

        # Get cached covariance matrix (computed once, reused many times)
        cov = self.covariance_matrix()

        # Portfolio variance: w^T Cov w
        variance = float(weights @ cov @ weights)

        # Ensure non-negative
        if variance < 0:
            logger.warning(
                "Variance computation returned negative value, clamping to 0", raw_variance=variance
            )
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
