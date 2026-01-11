"""
DMRG-style optimizer for portfolio weights.

Uses variational sweeps through the asset chain to find optimal weights
that minimize a risk-adjusted objective function.
"""

from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from scipy.optimize import minimize
import structlog

from tensor_portfolio.config import settings
from tensor_portfolio.core.mps import MatrixProductState
from tensor_portfolio.core.mpo import MatrixProductOperator, ConstraintConfig

logger = structlog.get_logger(__name__)


@dataclass
class OptimizationResult:
    """Result of portfolio optimization."""

    weights: np.ndarray
    expected_return: float
    volatility: float
    sharpe_ratio: float
    cvar_95: Optional[float]
    objective_value: float
    num_sweeps: int
    convergence_achieved: bool
    truncation_error: float
    bond_dimension_used: int


class DMRGOptimizer:
    """
    DMRG-style variational optimizer for portfolio weights.

    Uses alternating optimization sweeps through assets, solving
    local optimization problems at each site while holding
    other weights fixed.
    """

    def __init__(
        self,
        mps: MatrixProductState,
        risk_aversion: float = 2.0,
        constraints: Optional[ConstraintConfig] = None,
        expected_returns: Optional[np.ndarray] = None,
        risk_free_rate: float = 0.06,
    ):
        """
        Initialize the optimizer.

        Args:
            mps: MPS representing joint return distribution
            risk_aversion: Risk aversion parameter (higher = more conservative)
            constraints: Portfolio constraints
            expected_returns: Expected return for each asset (computed from MPS if None)
            risk_free_rate: Annual risk-free rate for Sharpe ratio
        """
        self.mps = mps
        self.risk_aversion = risk_aversion
        self.constraints = constraints or ConstraintConfig()
        self.risk_free_rate = risk_free_rate
        self.dtype = np.float64

        # Compute expected returns from MPS marginals if not provided
        if expected_returns is None:
            self.expected_returns = np.array([
                np.sum(mps.marginal(i) * mps.discretizer.bin_centers)
                for i in range(mps.num_assets)
            ])
        else:
            self.expected_returns = np.asarray(expected_returns)

        # Initialize weights
        self.weights = np.ones(mps.num_assets, dtype=self.dtype) / mps.num_assets

        # Tracking
        self._objective_history: list[float] = []

    def objective(
        self,
        weights: np.ndarray,
        include_cvar: bool = False,
    ) -> float:
        """
        Compute the optimization objective.

        Objective = -expected_return + risk_aversion * variance + tax_penalty

        Args:
            weights: Portfolio weights
            include_cvar: Include CVaR in objective

        Returns:
            Objective value (lower is better)
        """
        weights = np.asarray(weights, dtype=self.dtype)

        # Expected return
        exp_return = np.dot(weights, self.expected_returns)

        # Variance from MPS
        variance = self.mps.variance(weights)

        # Base objective: mean-variance
        obj = -exp_return + self.risk_aversion * variance

        # Optional CVaR penalty
        if include_cvar:
            cvar = self.mps.cvar(weights, confidence=0.95)
            obj += 0.5 * self.risk_aversion * cvar

        return float(obj)

    def check_constraints(self, weights: np.ndarray) -> tuple[bool, list[str]]:
        """
        Check if weights satisfy all constraints.

        Returns:
            Tuple of (all_satisfied, list of violations)
        """
        violations = []

        # Budget constraint
        total = np.sum(weights)
        if abs(total - 1.0) > self.constraints.budget_tolerance:
            violations.append(f"Budget: sum={total:.4f}, expected=1.0")

        # Long-only
        if self.constraints.long_only and np.any(weights < -1e-6):
            min_weight = np.min(weights)
            violations.append(f"Long-only: min weight={min_weight:.4f}")

        # Position limits
        max_weight = np.max(np.abs(weights))
        if max_weight > self.constraints.max_single_stock + 1e-6:
            violations.append(
                f"Position limit: max={max_weight:.4f}, "
                f"limit={self.constraints.max_single_stock}"
            )

        # Minimum diversification
        num_positions = np.sum(np.abs(weights) > 0.01)
        if num_positions < self.constraints.min_stocks:
            violations.append(
                f"Diversification: positions={num_positions}, "
                f"min={self.constraints.min_stocks}"
            )

        return len(violations) == 0, violations

    def _project_constraints(self, weights: np.ndarray) -> np.ndarray:
        """
        Project weights onto constraint set.

        Uses iterative projection for feasibility.
        """
        weights = weights.copy()

        # Long-only projection
        if self.constraints.long_only:
            weights = np.maximum(weights, 0)

        # Position limit projection
        max_weight = self.constraints.max_single_stock
        weights = np.clip(weights, -max_weight, max_weight)

        # Budget projection (normalize)
        total = np.sum(weights)
        if total > 0:
            weights = weights / total
        else:
            weights = np.ones_like(weights) / len(weights)

        return weights

    def optimize(
        self,
        initial_weights: Optional[np.ndarray] = None,
        max_sweeps: int = 10,
        convergence_tol: float = 1e-6,
        include_cvar: bool = False,
    ) -> OptimizationResult:
        """
        Run DMRG sweeps to find optimal weights.

        Args:
            initial_weights: Starting weights (equal weight if None)
            max_sweeps: Maximum number of optimization sweeps
            convergence_tol: Tolerance for convergence
            include_cvar: Include CVaR in objective

        Returns:
            OptimizationResult with optimal weights and metrics
        """
        n_assets = self.mps.num_assets

        # Initialize
        if initial_weights is not None:
            self.weights = np.asarray(initial_weights, dtype=self.dtype).copy()
        else:
            self.weights = np.ones(n_assets, dtype=self.dtype) / n_assets

        # Ensure initial feasibility
        self.weights = self._project_constraints(self.weights)

        prev_objective = float("inf")
        converged = False

        logger.info(
            "dmrg_optimization_starting",
            num_assets=n_assets,
            risk_aversion=self.risk_aversion,
            max_sweeps=max_sweeps,
        )

        for sweep in range(max_sweeps):
            # Left to right sweep
            for i in range(n_assets):
                self._optimize_site(i, include_cvar)

            # Right to left sweep
            for i in range(n_assets - 2, 0, -1):
                self._optimize_site(i, include_cvar)

            # Check convergence
            current_objective = self.objective(self.weights, include_cvar)
            self._objective_history.append(current_objective)

            if abs(prev_objective - current_objective) < convergence_tol:
                converged = True
                logger.info(
                    "dmrg_converged",
                    sweep=sweep + 1,
                    objective=current_objective,
                )
                break

            prev_objective = current_objective

            if sweep % 2 == 0:
                logger.debug(
                    "dmrg_sweep_complete",
                    sweep=sweep + 1,
                    objective=current_objective,
                )

        # Final projection to ensure feasibility
        self.weights = self._project_constraints(self.weights)

        # Compute final metrics
        exp_return = float(np.dot(self.weights, self.expected_returns))
        variance = self.mps.variance(self.weights)
        volatility = float(np.sqrt(variance))

        # Annualize for Sharpe ratio
        annual_return = exp_return * 252
        annual_vol = volatility * np.sqrt(252)
        sharpe = (annual_return - self.risk_free_rate) / (annual_vol + 1e-10)

        cvar = self.mps.cvar(self.weights, confidence=0.95) if include_cvar else None

        result = OptimizationResult(
            weights=self.weights.copy(),
            expected_return=exp_return,
            volatility=volatility,
            sharpe_ratio=float(sharpe),
            cvar_95=cvar,
            objective_value=self.objective(self.weights, include_cvar),
            num_sweeps=sweep + 1,
            convergence_achieved=converged,
            truncation_error=0.0,  # TODO: compute from MPS
            bond_dimension_used=max(self.mps.get_bond_dimensions()),
        )

        logger.info(
            "dmrg_optimization_complete",
            sharpe_ratio=result.sharpe_ratio,
            expected_return=result.expected_return,
            volatility=result.volatility,
            converged=converged,
        )

        return result

    def _optimize_site(self, site: int, include_cvar: bool) -> None:
        """
        Optimize weight at a single site using local optimization.

        Holds all other weights fixed and optimizes the weight at
        this site using gradient-based optimization.
        """
        n_assets = self.mps.num_assets

        # Define local objective
        def local_objective(w_site: np.ndarray) -> float:
            """Objective as function of single site weight."""
            weights = self.weights.copy()
            weights[site] = w_site[0]

            # Renormalize other weights to maintain budget
            other_sum = np.sum(weights) - w_site[0]
            if other_sum > 0:
                scale = (1 - w_site[0]) / other_sum
                for i in range(n_assets):
                    if i != site:
                        weights[i] *= scale
            else:
                # All weight on this site
                weights = np.zeros(n_assets)
                weights[site] = 1.0

            return self.objective(weights, include_cvar)

        # Bounds for this site
        bounds = [(0, self.constraints.max_single_stock)]

        # Current value
        x0 = np.array([self.weights[site]])

        # Optimize
        result = minimize(
            local_objective,
            x0,
            method="L-BFGS-B",
            bounds=bounds,
            options={"maxiter": 50, "ftol": 1e-8},
        )

        if result.success:
            new_weight = result.x[0]

            # Update weights
            old_weight = self.weights[site]
            self.weights[site] = new_weight

            # Renormalize
            other_sum = np.sum(self.weights) - new_weight
            if other_sum > 0:
                scale = (1 - new_weight) / other_sum
                for i in range(n_assets):
                    if i != site:
                        self.weights[i] *= scale

    def sensitivity_analysis(
        self,
        perturbation: float = 0.01,
    ) -> dict[str, np.ndarray]:
        """
        Analyze sensitivity of optimal weights to parameters.

        Args:
            perturbation: Size of perturbation for numerical derivatives

        Returns:
            Dictionary with sensitivity metrics
        """
        n_assets = self.mps.num_assets
        base_obj = self.objective(self.weights)

        # Sensitivity to weight changes
        weight_sensitivity = np.zeros(n_assets)
        for i in range(n_assets):
            weights_up = self.weights.copy()
            weights_up[i] += perturbation
            weights_up = self._project_constraints(weights_up)
            weight_sensitivity[i] = (
                self.objective(weights_up) - base_obj
            ) / perturbation

        # Sensitivity to expected return estimates
        return_sensitivity = np.zeros(n_assets)
        for i in range(n_assets):
            old_return = self.expected_returns[i]
            self.expected_returns[i] += perturbation
            return_sensitivity[i] = (
                self.objective(self.weights) - base_obj
            ) / perturbation
            self.expected_returns[i] = old_return

        return {
            "weight_sensitivity": weight_sensitivity,
            "return_sensitivity": return_sensitivity,
        }


def optimize_portfolio(
    returns: np.ndarray,
    risk_aversion: float = 2.0,
    constraints: Optional[ConstraintConfig] = None,
    bond_dim: int = 32,
    max_sweeps: int = 10,
    include_cvar: bool = False,
) -> OptimizationResult:
    """
    Convenience function to optimize a portfolio.

    Args:
        returns: Historical returns of shape (num_samples, num_assets)
        risk_aversion: Risk aversion parameter
        constraints: Portfolio constraints
        bond_dim: Bond dimension for MPS
        max_sweeps: Maximum optimization sweeps
        include_cvar: Include CVaR in objective

    Returns:
        OptimizationResult
    """
    returns = np.asarray(returns)
    if returns.ndim == 1:
        returns = returns.reshape(-1, 1)

    num_assets = returns.shape[1]

    # Create and fit MPS
    mps = MatrixProductState(
        num_assets=num_assets,
        physical_dim=40,
        bond_dim=bond_dim,
    )
    mps.fit(returns, method="svd")

    # Create optimizer
    optimizer = DMRGOptimizer(
        mps=mps,
        risk_aversion=risk_aversion,
        constraints=constraints,
    )

    # Run optimization
    result = optimizer.optimize(
        max_sweeps=max_sweeps,
        include_cvar=include_cvar,
    )

    return result
