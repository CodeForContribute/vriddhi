"""
Efficient tensor contraction utilities for MPS operations.

Provides optimized routines for computing portfolio statistics
via tensor network contractions.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import structlog

if TYPE_CHECKING:
    from tensor_portfolio.core.discretization import ReturnDiscretizer

logger = structlog.get_logger(__name__)


def contract_mps_mps(
    mps1_tensors: list[np.ndarray],
    mps2_tensors: list[np.ndarray],
) -> float:
    """
    Compute overlap <mps1|mps2> between two MPS.

    This is useful for computing norms and inner products.

    Args:
        mps1_tensors: List of tensors for first MPS
        mps2_tensors: List of tensors for second MPS

    Returns:
        Overlap value
    """
    if len(mps1_tensors) != len(mps2_tensors):
        raise ValueError("MPS must have same number of sites")

    n_sites = len(mps1_tensors)

    # Initialize transfer matrix
    transfer = np.ones((1, 1), dtype=np.float64)

    for i in range(n_sites):
        t1 = mps1_tensors[i]  # (chi1_left, d, chi1_right)
        t2 = mps2_tensors[i]  # (chi2_left, d, chi2_right)

        # Contract over physical dimension
        # Result: (chi1_left, chi1_right, chi2_left, chi2_right)
        local_transfer = np.einsum("ijk,lmk->ijlm", t1, np.conj(t2))

        # Contract with previous transfer
        # transfer has shape (chi1_left, chi2_left)
        # We want (chi1_right, chi2_right)
        new_transfer = np.einsum("ij,ijkl->kl", transfer, local_transfer)
        transfer = new_transfer

    return float(np.abs(transfer[0, 0]))


def compute_expectation_value(
    mps_tensors: list[np.ndarray],
    operator_tensors: list[np.ndarray],
) -> float:
    """
    Compute expectation value <mps|O|mps> for an MPO.

    Args:
        mps_tensors: MPS tensors
        operator_tensors: MPO tensors (shape: chi_o_left, d_in, d_out, chi_o_right)

    Returns:
        Expectation value
    """
    n_sites = len(mps_tensors)

    # Transfer matrix has shape (chi_mps_left, chi_mpo, chi_mps_left)
    # Using (bra, mpo, ket) ordering
    transfer = np.ones((1, 1, 1), dtype=np.float64)

    for i in range(n_sites):
        mps = mps_tensors[i]  # (chi_left, d, chi_right)
        mpo = operator_tensors[i]  # (chi_o_left, d_in, d_out, chi_o_right)

        # Contract: sum over d_in, d_out matching mps physical indices
        # <bra|O|ket> at site i
        # new_transfer[a', b', c'] = sum_{a,b,c,d,d'}
        #   transfer[a,b,c] * mps[a,d,a'] * mpo[b,d,d',b'] * conj(mps[c,d',c'])

        new_transfer = np.einsum(
            "abc,adk,bdel,cek->lfl",
            transfer,
            mps,
            mpo,
            np.conj(mps),
            optimize=True,
        )

        transfer = new_transfer

    return float(np.abs(transfer[0, 0, 0]))


def compute_portfolio_distribution(
    mps_tensors: list[np.ndarray],
    weights: np.ndarray,
    discretizer: ReturnDiscretizer,
    num_samples: int = 10000,
) -> tuple[float, float, float]:
    """
    Compute portfolio return distribution statistics.

    Uses sampling from the MPS to estimate:
    - Expected return
    - Variance
    - CVaR at 95% confidence

    Args:
        mps_tensors: MPS tensors
        weights: Portfolio weights
        discretizer: Return discretizer
        num_samples: Number of Monte Carlo samples

    Returns:
        Tuple of (expected_return, variance, cvar_95)
    """
    from tensor_portfolio.core.mps import MatrixProductState

    # Create temporary MPS for sampling
    num_assets = len(mps_tensors)
    physical_dim = mps_tensors[0].shape[1]

    mps = MatrixProductState(
        num_assets=num_assets,
        physical_dim=physical_dim,
        bond_dim=max(t.shape[2] if len(t.shape) > 2 else 1 for t in mps_tensors),
        discretizer=discretizer,
    )
    mps.tensors = mps_tensors

    # Sample asset returns
    samples = mps.sample(num_samples)

    # Compute portfolio returns
    portfolio_returns = samples @ weights

    # Statistics
    exp_return = float(np.mean(portfolio_returns))
    variance = float(np.var(portfolio_returns))

    # CVaR at 95%
    percentile_5 = np.percentile(portfolio_returns, 5)
    tail_returns = portfolio_returns[portfolio_returns <= percentile_5]
    cvar_95 = float(-np.mean(tail_returns)) if len(tail_returns) > 0 else float(-percentile_5)

    return exp_return, variance, cvar_95


def compute_correlation_from_mps(
    mps_tensors: list[np.ndarray],
    discretizer: ReturnDiscretizer,
    num_samples: int = 10000,
) -> np.ndarray:
    """
    Compute correlation matrix from MPS joint distribution.

    Args:
        mps_tensors: MPS tensors
        discretizer: Return discretizer
        num_samples: Number of samples

    Returns:
        Correlation matrix of shape (num_assets, num_assets)
    """
    from tensor_portfolio.core.mps import MatrixProductState

    num_assets = len(mps_tensors)
    physical_dim = mps_tensors[0].shape[1]

    mps = MatrixProductState(
        num_assets=num_assets,
        physical_dim=physical_dim,
        bond_dim=max(t.shape[2] if len(t.shape) > 2 else 1 for t in mps_tensors),
        discretizer=discretizer,
    )
    mps.tensors = mps_tensors

    # Sample
    samples = mps.sample(num_samples)

    # Compute correlation
    return np.corrcoef(samples.T)


def compute_marginal_moments(
    mps_tensors: list[np.ndarray],
    discretizer: ReturnDiscretizer,
) -> list[dict]:
    """
    Compute moments of marginal distributions for each asset.

    Args:
        mps_tensors: MPS tensors
        discretizer: Return discretizer

    Returns:
        List of moment dictionaries for each asset
    """
    from tensor_portfolio.core.mps import MatrixProductState

    num_assets = len(mps_tensors)
    physical_dim = mps_tensors[0].shape[1]

    mps = MatrixProductState(
        num_assets=num_assets,
        physical_dim=physical_dim,
        bond_dim=max(t.shape[2] if len(t.shape) > 2 else 1 for t in mps_tensors),
        discretizer=discretizer,
    )
    mps.tensors = mps_tensors

    moments = []
    for i in range(num_assets):
        marginal = mps.marginal(i)
        moment_dict = discretizer.compute_moments(marginal)
        moment_dict["asset_index"] = i
        moments.append(moment_dict)

    return moments


def efficient_bond_contraction(
    left_env: np.ndarray,
    site_tensor: np.ndarray,
    right_env: np.ndarray,
) -> np.ndarray:
    """
    Efficiently contract a site tensor with left and right environments.

    Used in DMRG-style algorithms for computing effective Hamiltonians.

    Args:
        left_env: Left environment tensor
        site_tensor: Site tensor
        right_env: Right environment tensor

    Returns:
        Contracted result
    """
    # This is a placeholder for more optimized implementations
    # In production, this would use optimized BLAS or GPU kernels

    # Assume shapes:
    # left_env: (chi_left, chi_left)
    # site_tensor: (chi_left, d, chi_right)
    # right_env: (chi_right, chi_right)

    # Contract left
    temp = np.einsum("ij,jkl->ikl", left_env, site_tensor)

    # Contract right
    result = np.einsum("ikl,lm->ikm", temp, right_env)

    return result


def truncated_svd(
    matrix: np.ndarray,
    max_rank: int,
    relative_tol: float = 1e-10,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """
    Compute truncated SVD with error tracking.

    Args:
        matrix: Input matrix
        max_rank: Maximum rank to keep
        relative_tol: Relative tolerance for truncation

    Returns:
        Tuple of (U, S, Vh, truncation_error)
    """
    from scipy.linalg import svd

    U, S, Vh = svd(matrix, full_matrices=False)

    # Determine rank to keep
    if len(S) == 0:
        return U, S, Vh, 0.0

    total_weight = np.sum(S**2)

    if total_weight < 1e-15:
        return U[:, :1], S[:1], Vh[:1, :], 0.0

    # Find cutoff based on relative tolerance
    cumsum = np.cumsum(S**2) / total_weight
    tol_rank = np.searchsorted(cumsum, 1 - relative_tol**2) + 1

    # Use minimum of max_rank and tolerance-based rank
    rank = min(max_rank, tol_rank, len(S))

    # Compute truncation error
    truncation_error = np.sqrt(np.sum(S[rank:] ** 2) / total_weight) if rank < len(S) else 0.0

    return U[:, :rank], S[:rank], Vh[:rank, :], truncation_error


def contract_mpo_mps(
    mpo_tensors: list[np.ndarray],
    mps_tensors: list[np.ndarray],
    max_bond_dim: int | None = None,
) -> tuple[list[np.ndarray], float]:
    """
    Apply MPO to MPS and optionally truncate.

    Args:
        mpo_tensors: MPO tensors
        mps_tensors: MPS tensors
        max_bond_dim: Maximum bond dimension after contraction

    Returns:
        Tuple of (new MPS tensors, total truncation error)
    """
    n_sites = len(mps_tensors)
    result_tensors = []
    total_error = 0.0

    for i in range(n_sites):
        mps = mps_tensors[i]  # (chi_mps_left, d, chi_mps_right)
        mpo = mpo_tensors[i]  # (chi_mpo_left, d_in, d_out, chi_mpo_right)

        # Contract
        contracted = np.einsum("ijk,ljkm->iljm", mps, mpo)

        # Reshape
        chi_mps_left, chi_mpo_left = contracted.shape[0], contracted.shape[1]
        d = contracted.shape[2]
        chi_mps_right, chi_mpo_right = contracted.shape[3], (
            contracted.shape[4] if len(contracted.shape) > 4 else 1
        )

        new_tensor = contracted.reshape(
            chi_mps_left * chi_mpo_left,
            d,
            (
                chi_mps_right * chi_mpo_right
                if len(contracted.shape) > 4
                else chi_mps_right * chi_mpo_right
            ),
        )

        result_tensors.append(new_tensor)

    # Truncate if needed
    if max_bond_dim is not None:
        result_tensors, error = _truncate_mps(result_tensors, max_bond_dim)
        total_error += error

    return result_tensors, total_error


def _truncate_mps(
    tensors: list[np.ndarray],
    max_bond_dim: int,
) -> tuple[list[np.ndarray], float]:
    """
    Truncate MPS to target bond dimension.

    Uses sweeping SVD truncation.

    Args:
        tensors: MPS tensors
        max_bond_dim: Target bond dimension

    Returns:
        Tuple of (truncated tensors, total error)
    """
    n_sites = len(tensors)
    total_error = 0.0

    # Left-to-right sweep
    for i in range(n_sites - 1):
        tensor = tensors[i]
        chi_left, d, chi_right = tensor.shape

        if chi_right <= max_bond_dim:
            continue

        # Reshape to matrix
        matrix = tensor.reshape(chi_left * d, chi_right)

        # Truncated SVD
        U, S, Vh, error = truncated_svd(matrix, max_bond_dim)
        total_error += error**2

        # Update tensors
        tensors[i] = U.reshape(chi_left, d, len(S))

        # Absorb S*Vh into next tensor
        SVh = np.diag(S) @ Vh
        tensors[i + 1] = np.einsum("ij,jkl->ikl", SVh, tensors[i + 1])

    return tensors, np.sqrt(total_error)
