"""
Minimum variance and risk parity must actually solve, not return their guess.

Both ran SLSQP on a daily covariance, where the objective is around 1e-8 -
smaller than the solver's default tolerance - so the solver stopped at its
starting point and every method returned equal weight whatever the data said.
Risk parity also ignored the bounds it was handed.

The fixtures below build returns whose sample covariance is exactly diagonal
with the requested volatilities, so the right answer is known in closed form.
"""

import numpy as np
import pytest

from vriddhi.workers.optimization import (
    TRADING_DAYS,
    _run_min_variance_optimization,
    _run_risk_parity_optimization,
)


def returns_with_vols(vols: list[float], n_obs: int = 1000, seed: int = 7) -> np.ndarray:
    """Daily returns whose sample covariance is exactly diag(vols**2) annualised."""
    rng = np.random.default_rng(seed)
    raw = rng.standard_normal((n_obs, len(vols)))
    raw -= raw.mean(axis=0)
    # Whiten so the sample covariance is the identity, then impose the vols.
    whitening = np.linalg.inv(np.linalg.cholesky(np.cov(raw.T)))
    return (raw @ whitening.T) * (np.asarray(vols) / np.sqrt(TRADING_DAYS))


def test_minimum_variance_prefers_the_calm_asset():
    """
    With uncorrelated assets the minimum variance portfolio is proportional to
    1/variance: for vols of 10%, 20% and 40% that is 76.2% / 19.0% / 4.8%.
    """
    returns = returns_with_vols([0.10, 0.20, 0.40])

    weights = _run_min_variance_optimization(
        returns, ["CALM", "MIDDLING", "WILD"], {"min_weight": 0.0, "max_weight": 1.0}
    )["weights"]

    expected = np.array([0.7619, 0.1905, 0.0476])
    assert np.allclose(weights, expected, atol=0.01), f"got {np.round(weights, 4)}"
    assert not np.allclose(weights, 1 / 3, atol=0.05), "equal weight means the solver never moved"


def test_minimum_variance_respects_the_cap():
    returns = returns_with_vols([0.10, 0.20, 0.40])

    weights = _run_min_variance_optimization(
        returns, ["CALM", "MIDDLING", "WILD"], {"min_weight": 0.0, "max_weight": 0.50}
    )["weights"]

    assert weights.max() <= 0.5 + 1e-6
    assert weights[0] == pytest.approx(
        0.5, abs=0.01
    ), "should hold as much of the calm asset as allowed"
    assert weights.sum() == pytest.approx(1.0, abs=1e-6)


def test_risk_parity_weights_inversely_to_volatility():
    """
    For uncorrelated assets equal risk contribution means weights proportional
    to 1/volatility: 10% and 30% vol give 75% / 25%.
    """
    returns = returns_with_vols([0.10, 0.30])

    weights = _run_risk_parity_optimization(
        returns, ["CALM", "WILD"], {"min_weight": 0.0, "max_weight": 1.0}
    )["weights"]

    assert np.allclose(weights, [0.75, 0.25], atol=0.01), f"got {np.round(weights, 4)}"


def test_risk_parity_equalises_risk_contributions():
    returns = returns_with_vols([0.12, 0.22, 0.35])

    weights = _run_risk_parity_optimization(
        returns, ["A", "B", "C"], {"min_weight": 0.0, "max_weight": 1.0}
    )["weights"]

    cov = np.cov(returns.T) * TRADING_DAYS
    share = weights * (cov @ weights) / float(weights @ cov @ weights)
    assert np.allclose(share, 1 / 3, atol=0.01), f"risk shares {np.round(share, 4)}"


def test_risk_parity_honours_the_bounds_it_is_given():
    """It used to hardcode (0.01, 0.25) and ignore the caller's constraints."""
    returns = returns_with_vols([0.10, 0.30])

    weights = _run_risk_parity_optimization(
        returns, ["CALM", "WILD"], {"min_weight": 0.0, "max_weight": 0.60}
    )["weights"]

    assert weights.max() <= 0.6 + 1e-6, f"cap ignored: {np.round(weights, 4)}"
    assert weights[0] == pytest.approx(0.6, abs=0.01)
    assert weights.sum() == pytest.approx(1.0, abs=1e-6)


def test_the_two_methods_disagree_on_the_same_data():
    """They returned identical equal-weight portfolios before."""
    returns = returns_with_vols([0.10, 0.20, 0.40])
    constraints = {"min_weight": 0.0, "max_weight": 1.0}

    min_var = _run_min_variance_optimization(returns, ["A", "B", "C"], constraints)["weights"]
    parity = _run_risk_parity_optimization(returns, ["A", "B", "C"], constraints)["weights"]

    assert not np.allclose(min_var, parity, atol=0.02)
    # Minimum variance concentrates harder in the calm asset than risk parity.
    assert min_var[0] > parity[0] > 1 / 3


def test_an_infeasible_cap_is_relaxed_rather_than_returning_nonsense():
    returns = returns_with_vols([0.10, 0.20, 0.40])

    weights = _run_min_variance_optimization(
        returns, ["A", "B", "C"], {"min_weight": 0.0, "max_weight": 0.2}
    )["weights"]

    # 3 assets capped at 20% cannot sum to 1; the cap relaxes to equal weight.
    assert weights.sum() == pytest.approx(1.0, abs=1e-6)
    assert np.allclose(weights, 1 / 3, atol=0.01)
