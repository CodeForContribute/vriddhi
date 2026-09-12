"""Unit tests for the DMRG-style portfolio weight optimiser."""

import numpy as np
import pytest
from scipy.optimize import minimize

from vriddhi.core.dmrg_optimizer import DMRGOptimizer
from vriddhi.core.mpo import ConstraintConfig
from vriddhi.core.mps import MatrixProductState


def _fitted(n_assets: int, seed: int = 0) -> MatrixProductState:
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0005, 0.015, (252, n_assets))
    returns[:, :3] += 0.002
    mps = MatrixProductState(num_assets=n_assets, physical_dim=20, bond_dim=16)
    mps.fit(returns)
    return mps


class TestProjection:
    def test_projection_matches_exact_euclidean_projection(self):
        rng = np.random.default_rng(1)
        opt = DMRGOptimizer(_fitted(10), constraints=ConstraintConfig(max_single_stock=0.3))
        for _ in range(5):
            v = rng.normal(size=10)
            p = opt._project_constraints(v)
            ref = minimize(
                lambda w, v=v: np.sum((w - v) ** 2),
                np.full(10, 0.1),
                method="SLSQP",
                bounds=[(0, 0.3)] * 10,
                constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
                options={"ftol": 1e-15, "maxiter": 500},
            )
            assert np.allclose(p, ref.x, atol=1e-7)
            assert np.isclose(p.sum(), 1.0, atol=1e-12)
            assert p.min() >= -1e-15 and p.max() <= 0.3 + 1e-15

    def test_projection_redistributes_instead_of_cycling(self):
        """The old clip-and-renormalise loop returned [0.5, 0.5, 0, ...] here."""
        opt = DMRGOptimizer(_fitted(20), constraints=ConstraintConfig(max_single_stock=0.10))
        w = np.zeros(20)
        w[:2] = 0.5
        p = opt._project_constraints(w)
        assert np.isclose(p.sum(), 1.0)
        assert p.max() <= 0.10 + 1e-12
        assert np.sum(p > 1e-9) >= 10

    def test_infeasible_constraints_raise_early(self):
        with pytest.raises(ValueError, match="Infeasible"):
            DMRGOptimizer(_fitted(5), constraints=ConstraintConfig(max_single_stock=0.10))

    def test_short_allowed_bounds(self):
        opt = DMRGOptimizer(
            _fitted(6), constraints=ConstraintConfig(max_single_stock=0.5, long_only=False)
        )
        p = opt._project_constraints(np.array([2.0, -2.0, 0.3, 0.3, 0.3, 0.3]))
        assert np.isclose(p.sum(), 1.0)
        assert p.min() >= -0.5 - 1e-12 and p.max() <= 0.5 + 1e-12


class TestOptimize:
    @pytest.mark.parametrize("n_assets,cap", [(20, 0.10), (50, 0.10), (80, 0.05)])
    def test_reaches_global_optimum_of_the_qp(self, n_assets, cap):
        mps = _fitted(n_assets)
        opt = DMRGOptimizer(
            mps, risk_aversion=2.0, constraints=ConstraintConfig(max_single_stock=cap, min_stocks=5)
        )
        result = opt.optimize(max_sweeps=3)
        mu, cov = opt.expected_returns, mps.covariance_matrix()

        def f(w):
            return -w @ mu + 2.0 * (w @ cov @ w)

        ref = minimize(
            f,
            np.full(n_assets, 1.0 / n_assets),
            method="SLSQP",
            bounds=[(0, cap)] * n_assets,
            constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}],
            options={"ftol": 1e-14, "maxiter": 500},
        )
        assert opt.check_constraints(result.weights)[0]
        assert result.objective_value <= ref.fun + 1e-9 * abs(ref.fun)
        assert np.abs(result.weights - ref.x).sum() < 1e-3

    def test_objective_never_increases_across_sweeps(self):
        opt = DMRGOptimizer(_fitted(15), constraints=ConstraintConfig(max_single_stock=0.2))
        opt.optimize(max_sweeps=5)
        hist = np.array(opt._objective_history)
        assert np.all(np.diff(hist) <= 1e-12)

    def test_single_asset(self):
        opt = DMRGOptimizer(_fitted(1), constraints=ConstraintConfig(max_single_stock=1.0))
        result = opt.optimize(max_sweeps=2)
        assert np.allclose(result.weights, [1.0])
