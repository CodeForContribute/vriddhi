"""
DMRG-style optimizer for portfolio weights.

Uses variational sweeps through the asset chain to find optimal weights
that minimize a risk-adjusted objective function.
"""

from dataclasses import dataclass

import numpy as np
import structlog
from scipy.optimize import minimize_scalar

from vriddhi.config import get_settings
from vriddhi.core.mpo import ConstraintConfig
from vriddhi.core.mps import MatrixProductState

logger = structlog.get_logger(__name__)
settings = get_settings()

# Every Sharpe ratio in the app is computed against the same rate, configured
# once as MARKET_RISK_FREE_RATE. See vriddhi.config.IndianMarketSettings.
RISK_FREE_RATE = settings.market.risk_free_rate
TRADING_DAYS = settings.market.trading_days_per_year


@dataclass
class OptimizationResult:
    """Result of portfolio optimization."""

    weights: np.ndarray
    expected_return: float
    volatility: float
    sharpe_ratio: float
    cvar_95: float | None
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
        constraints: ConstraintConfig | None = None,
        expected_returns: np.ndarray | None = None,
        risk_free_rate: float = RISK_FREE_RATE,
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
            self.expected_returns = mps.mean_vector().copy()
        else:
            self.expected_returns = np.asarray(expected_returns)

        # Fail early if the box and budget constraints are jointly infeasible.
        lo, hi = self._bounds()
        n = mps.num_assets
        if n * hi < 1.0 - 1e-12 or n * lo > 1.0 + 1e-12:
            raise ValueError(
                f"Infeasible constraints: {n} assets with max_single_stock={hi} "
                f"cannot sum to 1 (needs max_single_stock >= {1.0 / n:.4f})"
            )

        # Initialize weights
        self.weights = np.ones(mps.num_assets, dtype=self.dtype) / mps.num_assets

        # Tracking
        self._objective_history: list[float] = []
        self._cumulative_truncation_error: float = 0.0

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

    def compute_truncation_error(self) -> float:
        """
        Compute the truncation error of the MPS.

        The truncation error measures how much information was lost
        when truncating the MPS bond dimensions. It's computed by
        performing SVD on each bond and summing the squares of
        singular values that would be truncated at the current bond dimension.

        Returns:
            Total truncation error across all bonds
        """
        from scipy.linalg import svd

        total_error = 0.0

        for i in range(self.mps.num_assets - 1):
            tensor = self.mps.tensors[i]
            chi_left, d, chi_right = tensor.shape

            # Reshape to matrix form (chi_left * d, chi_right)
            matrix = tensor.reshape(chi_left * d, chi_right)

            # Compute singular values
            try:
                _, s, _ = svd(matrix, full_matrices=False)

                # Normalize singular values
                s_normalized = s / (np.sum(s) + 1e-10)

                # The truncation error is the sum of squares of singular values
                # beyond the bond dimension that would be kept
                if len(s) > self.mps.bond_dim:
                    truncation_error = np.sum(s_normalized[self.mps.bond_dim :] ** 2)
                    total_error += truncation_error

                # Also add contribution from small singular values
                # (indicates potential truncation loss)
                threshold = 1e-10
                small_sv_error = np.sum(s_normalized[s_normalized < threshold] ** 2)
                total_error += small_sv_error

            except np.linalg.LinAlgError:
                logger.warning(
                    "SVD failed for truncation error computation",
                    site=i,
                )
                continue

        return float(total_error)

    def estimate_bond_saturation_error(self) -> float:
        """
        Estimate truncation error from bond dimension saturation.

        If bond dimensions are at their maximum, there may be
        unrepresented correlations. This estimates that error.

        Returns:
            Estimated error from bond saturation
        """
        bond_dims = self.mps.get_bond_dimensions()
        max_bond = self.mps.bond_dim

        # Count saturated bonds
        saturated = sum(1 for bd in bond_dims if bd >= max_bond)

        if saturated == 0:
            return 0.0

        # Estimate error based on fraction of saturated bonds
        # and the complexity of the distribution
        saturation_fraction = saturated / len(bond_dims)

        # Higher physical dimension means more potential information loss
        physical_complexity = np.log(self.mps.physical_dim) / np.log(40)

        # Estimate error (heuristic based on typical MPS behavior)
        estimated_error = saturation_fraction * physical_complexity * 0.01

        return float(estimated_error)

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
                f"Position limit: max={max_weight:.4f}, limit={self.constraints.max_single_stock}"
            )

        # Minimum diversification
        num_positions = np.sum(np.abs(weights) > 0.01)
        if num_positions < self.constraints.min_stocks:
            violations.append(
                f"Diversification: positions={num_positions}, min={self.constraints.min_stocks}"
            )

        return len(violations) == 0, violations

    def _bounds(self) -> tuple[float, float]:
        """Per-asset (lower, upper) weight bounds implied by the constraints."""
        hi = min(self.constraints.max_single_stock, 1.0)
        lo = 0.0 if self.constraints.long_only else -hi
        return lo, hi

    def _project_constraints(self, weights: np.ndarray) -> np.ndarray:
        """
        Euclidean projection onto {w : sum(w) = 1, lo <= w_i <= hi}.

        The projection is w_i = clip(v_i - tau, lo, hi) for the unique tau at
        which the weights sum to one; tau is found by bisection since the sum
        is monotone in tau. This replaces a clip-and-renormalise loop that
        cycled whenever fewer than 1/hi assets carried weight.

        Raises:
            ValueError: If the box and budget constraints are jointly infeasible.
        """
        v = np.asarray(weights, dtype=self.dtype).copy()
        n = len(v)
        lo, hi = self._bounds()

        if not np.all(np.isfinite(v)):
            logger.warning("Non-finite weights detected, resetting to equal weight")
            v = np.full(n, 1.0 / n)

        if n * hi < 1.0 - 1e-12 or n * lo > 1.0 + 1e-12:
            raise ValueError(
                f"Infeasible constraints: {n} assets with weights in [{lo}, {hi}] cannot sum to 1"
            )

        tau_lo, tau_hi = v.min() - hi, v.max() - lo
        for _ in range(200):
            tau = 0.5 * (tau_lo + tau_hi)
            excess = np.clip(v - tau, lo, hi).sum() - 1.0
            if abs(excess) < 1e-14:
                break
            if excess > 0:
                tau_lo = tau
            else:
                tau_hi = tau
        w = np.clip(v - tau, lo, hi)

        # Absorb the last bit of rounding into an interior coordinate.
        residual = 1.0 - w.sum()
        interior = np.flatnonzero((w > lo + 1e-12) & (w < hi - 1e-12))
        if len(interior) and abs(residual) < 1e-9:
            w[interior[0]] += residual
        return w

    def optimize(
        self,
        initial_weights: np.ndarray | None = None,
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

        # The sweeps are a monotone but direction-limited descent; for the
        # smooth mean-variance objective finish with projected gradient descent,
        # which converges to the global optimum of this convex QP.
        if not include_cvar:
            self._projected_gradient_polish()
            current_objective = self.objective(self.weights, include_cvar)
            self._objective_history.append(current_objective)

        self.weights = self._project_constraints(self.weights)
        satisfied, violations = self.check_constraints(self.weights)
        if not satisfied:
            # Only the (non-convex) minimum-position count can remain violated.
            logger.warning("constraints_violated_after_optimization", violations=violations)

        # Compute final metrics
        exp_return = float(np.dot(self.weights, self.expected_returns))
        variance = self.mps.variance(self.weights)
        volatility = float(np.sqrt(variance))

        # Annualize for Sharpe ratio
        annual_return = exp_return * TRADING_DAYS
        annual_vol = volatility * np.sqrt(TRADING_DAYS)
        sharpe = (annual_return - self.risk_free_rate) / (annual_vol + 1e-10)

        cvar = self.mps.cvar(self.weights, confidence=0.95) if include_cvar else None

        # Compute truncation error from MPS
        truncation_error = self.compute_truncation_error()
        saturation_error = self.estimate_bond_saturation_error()
        total_truncation_error = (
            truncation_error + saturation_error + self._cumulative_truncation_error
        )

        result = OptimizationResult(
            weights=self.weights.copy(),
            expected_return=exp_return,
            volatility=volatility,
            sharpe_ratio=float(sharpe),
            cvar_95=cvar,
            objective_value=self.objective(self.weights, include_cvar),
            num_sweeps=sweep + 1,
            convergence_achieved=converged,
            truncation_error=total_truncation_error,
            bond_dimension_used=max(self.mps.get_bond_dimensions(), default=1),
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
        Optimise the weight at one site with all other weights held in
        proportion, then projected onto the constraint set.

        Every candidate evaluated is feasible, and the update is accepted only
        if it lowers the objective, so a sweep never increases the objective.
        """
        n_assets = self.mps.num_assets
        if n_assets == 1:
            self.weights = np.ones(1, dtype=self.dtype)
            return

        lo, hi = self._bounds()
        base = self.weights.copy()
        others = np.arange(n_assets) != site
        other_sum = float(base[others].sum())

        def candidate(w_site: float) -> np.ndarray:
            w = base.copy()
            w[site] = w_site
            if other_sum > 1e-12:
                w[others] = base[others] * (1.0 - w_site) / other_sum
            else:
                w[others] = (1.0 - w_site) / (n_assets - 1)
            return self._project_constraints(w)

        current = self.objective(base, include_cvar)
        result = minimize_scalar(
            lambda x: self.objective(candidate(float(x)), include_cvar),
            bounds=(lo, hi),
            method="bounded",
            options={"xatol": 1e-9, "maxiter": 100},
        )
        if result.success and result.fun < current:
            self.weights = candidate(float(result.x))

    def _projected_gradient_polish(self, max_iters: int = 500, tol: float = 1e-12) -> int:
        """
        Projected gradient descent on the mean-variance objective.

        The objective -mu.w + lambda w'Cw is a convex quadratic and the
        feasible set is convex, so this converges to the global optimum; the
        site sweeps alone can stall because they only move along a few
        directions. Uses Armijo backtracking. Returns iterations used.
        """
        cov = self.mps.covariance_matrix()
        mu = self.expected_returns
        lam = self.risk_aversion
        w = self.weights.copy()
        f = -mu @ w + lam * (w @ cov @ w)
        lipschitz = 2.0 * lam * max(float(np.linalg.eigvalsh(cov).max()), 1e-16)
        step = 1.0 / lipschitz
        for it in range(max_iters):
            grad = -mu + 2.0 * lam * (cov @ w)
            w_new = self._project_constraints(w - step * grad)
            f_new = -mu @ w_new + lam * (w_new @ cov @ w_new)
            if f - f_new < tol * max(abs(f), 1e-16):
                w = w_new if f_new < f else w
                break
            w, f = w_new, f_new
        self.weights = w
        return it + 1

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
            weight_sensitivity[i] = (self.objective(weights_up) - base_obj) / perturbation

        # Sensitivity to expected return estimates
        return_sensitivity = np.zeros(n_assets)
        for i in range(n_assets):
            old_return = self.expected_returns[i]
            self.expected_returns[i] += perturbation
            return_sensitivity[i] = (self.objective(self.weights) - base_obj) / perturbation
            self.expected_returns[i] = old_return

        return {
            "weight_sensitivity": weight_sensitivity,
            "return_sensitivity": return_sensitivity,
        }


def optimize_portfolio(
    returns: np.ndarray,
    risk_aversion: float = 2.0,
    constraints: ConstraintConfig | None = None,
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
