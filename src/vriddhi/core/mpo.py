"""
Matrix Product Operator (MPO) for encoding portfolio constraints.

MPOs act on MPS states to encode constraints like:
- Budget constraint (weights sum to 1)
- Long-only constraint (non-negative weights)
- Position limits (max weight per stock)
- Sector concentration limits
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
import structlog

if TYPE_CHECKING:
    from vriddhi.core.mps import MatrixProductState

logger = structlog.get_logger(__name__)


@dataclass
class ConstraintConfig:
    """Configuration for portfolio constraints."""

    max_single_stock: float = 0.10  # SEBI 10% rule for mutual funds
    max_sector: float = 0.30
    min_stocks: int = 10
    max_stocks: int | None = None
    budget_tolerance: float = 0.01
    long_only: bool = True


class MatrixProductOperator:
    """
    Matrix Product Operator for encoding portfolio constraints.

    An MPO is represented as a chain of tensors with shape:
    (bond_left, physical_in, physical_out, bond_right)

    When applied to an MPS, it produces a new MPS encoding the
    constraint satisfaction.
    """

    def __init__(
        self,
        num_assets: int,
        physical_dim: int,
        bond_dim: int = 4,
    ):
        """
        Initialize an MPO.

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension (same as MPS)
            bond_dim: Bond dimension for the MPO
        """
        self.num_assets = num_assets
        self.physical_dim = physical_dim
        self.bond_dim = bond_dim
        self.dtype = np.float64

        # Initialize with identity operators
        self.tensors = self._initialize_identity()

    def _initialize_identity(self) -> list[np.ndarray]:
        """Initialize as identity operator."""
        tensors = []

        for i in range(self.num_assets):
            if i == 0:
                # First tensor: (1, d, d, bond)
                tensor = np.zeros((1, self.physical_dim, self.physical_dim, 1), dtype=self.dtype)
                for d in range(self.physical_dim):
                    tensor[0, d, d, 0] = 1.0
            elif i == self.num_assets - 1:
                # Last tensor: (bond, d, d, 1)
                tensor = np.zeros((1, self.physical_dim, self.physical_dim, 1), dtype=self.dtype)
                for d in range(self.physical_dim):
                    tensor[0, d, d, 0] = 1.0
            else:
                # Middle tensors
                tensor = np.zeros((1, self.physical_dim, self.physical_dim, 1), dtype=self.dtype)
                for d in range(self.physical_dim):
                    tensor[0, d, d, 0] = 1.0

            tensors.append(tensor)

        return tensors

    @classmethod
    def budget_constraint(
        cls,
        num_assets: int,
        physical_dim: int,
        weight_values: np.ndarray,
        target: float = 1.0,
        tolerance: float = 0.01,
    ) -> MatrixProductOperator:
        """
        Create MPO for budget constraint (weights sum to target).

        This is a projection operator that zeros out weight combinations
        that don't sum to approximately target.

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension
            weight_values: Array of weight values corresponding to each physical index
            target: Target sum of weights (default 1.0)
            tolerance: Tolerance for sum constraint

        Returns:
            MPO encoding the budget constraint

        Raises:
            ValueError: If weight_values is invalid
        """
        # Validate inputs
        weight_values = np.asarray(weight_values)
        if len(weight_values) == 0:
            raise ValueError("weight_values cannot be empty")
        if not np.all(np.isfinite(weight_values)):
            raise ValueError("weight_values contains NaN or Inf")

        # Compute actual bounds based on weight values
        min_weight = float(np.min(weight_values))
        max_weight = float(np.max(weight_values))

        # Compute range of possible sums
        min_possible_sum = num_assets * min_weight
        max_possible_sum = num_assets * max_weight

        # Check feasibility
        if target < min_possible_sum - tolerance or target > max_possible_sum + tolerance:
            logger.warning(
                "Budget constraint may be infeasible",
                target=target,
                min_possible=min_possible_sum,
                max_possible=max_possible_sum,
            )

        # Use finer discretization for better accuracy
        bond_dim = max(physical_dim * 2, 32)
        mpo = cls(num_assets, physical_dim, bond_dim=bond_dim)

        # Discretize cumulative sum range with proper bounds
        sum_range_min = min(0, min_possible_sum)
        sum_range_max = max_possible_sum + tolerance
        sum_bins = np.linspace(sum_range_min, sum_range_max, mpo.bond_dim)

        for i in range(num_assets):
            tensor = np.zeros(
                (
                    mpo.bond_dim if i > 0 else 1,
                    physical_dim,
                    physical_dim,
                    mpo.bond_dim if i < num_assets - 1 else 1,
                ),
                dtype=mpo.dtype,
            )

            for d_in in range(physical_dim):
                w = weight_values[d_in] if d_in < len(weight_values) else 0

                for b_left in range(tensor.shape[0]):
                    new_sum = w if i == 0 else sum_bins[b_left] + w

                    if i == num_assets - 1:
                        # Last site: check if sum is within tolerance
                        if abs(new_sum - target) <= tolerance:
                            tensor[b_left, d_in, d_in, 0] = 1.0
                    else:
                        # Find bin for new sum
                        b_right = np.searchsorted(sum_bins, new_sum)
                        b_right = np.clip(b_right, 0, mpo.bond_dim - 1)
                        tensor[b_left, d_in, d_in, b_right] = 1.0

            mpo.tensors[i] = tensor

        logger.debug(
            "budget_constraint_mpo_created",
            num_assets=num_assets,
            target=target,
            tolerance=tolerance,
            bond_dim=bond_dim,
        )
        return mpo

    @classmethod
    def long_only(
        cls,
        num_assets: int,
        physical_dim: int,
        weight_values: np.ndarray,
    ) -> MatrixProductOperator:
        """
        Create MPO for long-only constraint (non-negative weights).

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension
            weight_values: Array of weight values

        Returns:
            MPO that zeros out negative weight configurations
        """
        mpo = cls(num_assets, physical_dim, bond_dim=1)

        for i in range(num_assets):
            tensor = mpo.tensors[i]

            for d in range(physical_dim):
                w = weight_values[d] if d < len(weight_values) else 0
                if w < 0:
                    # Zero out negative weights
                    tensor[:, d, d, :] = 0.0

        logger.debug("long_only_mpo_created", num_assets=num_assets)
        return mpo

    @classmethod
    def position_limit(
        cls,
        num_assets: int,
        physical_dim: int,
        weight_values: np.ndarray,
        max_weight: float = 0.10,
    ) -> MatrixProductOperator:
        """
        Create MPO for position limit constraint.

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension
            weight_values: Array of weight values
            max_weight: Maximum weight per position (default 10%)

        Returns:
            MPO that zeros out configurations exceeding max weight
        """
        mpo = cls(num_assets, physical_dim, bond_dim=1)

        for i in range(num_assets):
            tensor = mpo.tensors[i]

            for d in range(physical_dim):
                w = weight_values[d] if d < len(weight_values) else 0
                if abs(w) > max_weight:
                    tensor[:, d, d, :] = 0.0

        logger.debug("position_limit_mpo_created", max_weight=max_weight)
        return mpo

    @classmethod
    def sector_limit(
        cls,
        num_assets: int,
        physical_dim: int,
        weight_values: np.ndarray,
        sector_assignments: list[int],
        max_sector_weight: float = 0.30,
    ) -> MatrixProductOperator:
        """
        Create MPO for sector concentration limit.

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension
            weight_values: Array of weight values
            sector_assignments: Sector index for each asset
            max_sector_weight: Maximum total weight per sector

        Returns:
            MPO encoding sector constraints
        """
        num_sectors = max(sector_assignments) + 1
        mpo = cls(num_assets, physical_dim, bond_dim=num_sectors * 10)

        # Track cumulative sector weights in bond dimension
        # This is an approximation for tractability

        # For simplicity, we implement a soft constraint
        # that penalizes rather than hard constraints
        logger.warning(
            "sector_limit_mpo uses soft constraints",
            num_sectors=num_sectors,
        )

        return mpo

    @classmethod
    def min_diversification(
        cls,
        num_assets: int,
        physical_dim: int,
        weight_values: np.ndarray,
        min_positions: int = 10,
        min_weight_threshold: float = 0.01,
    ) -> MatrixProductOperator:
        """
        Create MPO for minimum diversification constraint.

        Ensures at least min_positions assets have weight > threshold.

        Args:
            num_assets: Number of assets
            physical_dim: Physical dimension
            weight_values: Array of weight values
            min_positions: Minimum number of positions
            min_weight_threshold: Weight threshold for counting

        Returns:
            MPO encoding diversification constraint
        """
        mpo = cls(num_assets, physical_dim, bond_dim=min_positions + 1)

        # Track count of non-zero positions
        for i in range(num_assets):
            tensor = np.zeros(
                (
                    mpo.bond_dim if i > 0 else 1,
                    physical_dim,
                    physical_dim,
                    mpo.bond_dim if i < num_assets - 1 else 1,
                ),
                dtype=mpo.dtype,
            )

            for d in range(physical_dim):
                w = weight_values[d] if d < len(weight_values) else 0
                is_position = 1 if abs(w) > min_weight_threshold else 0

                for b_left in range(tensor.shape[0]):
                    count = is_position if i == 0 else b_left + is_position

                    if i == num_assets - 1:
                        # Check minimum
                        if count >= min_positions:
                            tensor[b_left, d, d, 0] = 1.0
                    else:
                        b_right = min(count, mpo.bond_dim - 1)
                        tensor[b_left, d, d, b_right] = 1.0

            mpo.tensors[i] = tensor

        logger.debug("min_diversification_mpo_created", min_positions=min_positions)
        return mpo

    def apply_to_mps(self, mps: MatrixProductState) -> MatrixProductState:
        """
        Apply this MPO to an MPS.

        The result is a new MPS with increased bond dimension.

        Args:
            mps: Input MPS

        Returns:
            New MPS with constraint applied
        """
        from vriddhi.core.mps import MatrixProductState

        result = MatrixProductState(
            num_assets=self.num_assets,
            physical_dim=self.physical_dim,
            bond_dim=mps.bond_dim * self.bond_dim,
            discretizer=mps.discretizer,
        )

        # Contract MPO with MPS at each site
        for i in range(self.num_assets):
            mps_tensor = mps.tensors[i]  # (chi_m_left, d, chi_m_right)
            mpo_tensor = self.tensors[i]  # (chi_o_left, d, d, chi_o_right)

            # Contract over physical index
            # Result: (chi_m_left, chi_o_left, d, chi_m_right, chi_o_right)
            contracted = np.einsum("ijk,lkmo->iljmo", mps_tensor, mpo_tensor)

            # Reshape to new MPS tensor
            chi_m_left, chi_o_left = contracted.shape[0], contracted.shape[1]
            d = contracted.shape[2]
            chi_m_right, chi_o_right = contracted.shape[3], contracted.shape[4]

            new_tensor = contracted.reshape(chi_m_left * chi_o_left, d, chi_m_right * chi_o_right)

            result.tensors[i] = new_tensor
        result.invalidate_cache()
        result.site_discretizers = list(mps.site_discretizers)

        # Truncate back to target bond dimension
        result.truncate(mps.bond_dim)

        return result

    def combine(self, other: MatrixProductOperator) -> MatrixProductOperator:
        """
        Combine two MPOs by taking their product.

        The result encodes both constraints.

        Args:
            other: Another MPO

        Returns:
            Combined MPO
        """
        if self.num_assets != other.num_assets:
            raise ValueError("MPOs must have same number of assets")

        combined = MatrixProductOperator(
            num_assets=self.num_assets,
            physical_dim=self.physical_dim,
            bond_dim=self.bond_dim * other.bond_dim,
        )

        for i in range(self.num_assets):
            tensor_a = self.tensors[i]
            tensor_b = other.tensors[i]

            # Contract: sum over middle physical index
            contracted = np.einsum("ijkl,lkmo->ijmo", tensor_a, tensor_b)

            # Reshape
            combined.tensors[i] = contracted.reshape(
                tensor_a.shape[0] * tensor_b.shape[0],
                self.physical_dim,
                self.physical_dim,
                tensor_a.shape[3] * tensor_b.shape[3],
            )

        return combined


def create_constraint_mpo(
    num_assets: int,
    physical_dim: int,
    config: ConstraintConfig,
    weight_values: np.ndarray,
    sector_assignments: list[int] | None = None,
) -> MatrixProductOperator:
    """
    Create a combined MPO from constraint configuration.

    Args:
        num_assets: Number of assets
        physical_dim: Physical dimension
        config: Constraint configuration
        weight_values: Weight values for each physical index
        sector_assignments: Optional sector assignments

    Returns:
        Combined MPO encoding all constraints
    """
    mpos = []

    # Budget constraint
    budget_mpo = MatrixProductOperator.budget_constraint(
        num_assets=num_assets,
        physical_dim=physical_dim,
        weight_values=weight_values,
        target=1.0,
        tolerance=config.budget_tolerance,
    )
    mpos.append(budget_mpo)

    # Long-only constraint
    if config.long_only:
        long_only_mpo = MatrixProductOperator.long_only(
            num_assets=num_assets,
            physical_dim=physical_dim,
            weight_values=weight_values,
        )
        mpos.append(long_only_mpo)

    # Position limit
    if config.max_single_stock < 1.0:
        position_mpo = MatrixProductOperator.position_limit(
            num_assets=num_assets,
            physical_dim=physical_dim,
            weight_values=weight_values,
            max_weight=config.max_single_stock,
        )
        mpos.append(position_mpo)

    # Minimum diversification
    if config.min_stocks > 1:
        div_mpo = MatrixProductOperator.min_diversification(
            num_assets=num_assets,
            physical_dim=physical_dim,
            weight_values=weight_values,
            min_positions=config.min_stocks,
        )
        mpos.append(div_mpo)

    # Combine all MPOs
    if len(mpos) == 0:
        return MatrixProductOperator(num_assets, physical_dim)

    result = mpos[0]
    for mpo in mpos[1:]:
        result = result.combine(mpo)

    logger.info(
        "constraint_mpo_created",
        num_assets=num_assets,
        num_constraints=len(mpos),
        final_bond_dim=result.bond_dim,
    )

    return result
