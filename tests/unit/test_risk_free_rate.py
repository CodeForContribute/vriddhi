"""
One risk-free rate, used everywhere a Sharpe ratio is computed.

Before this, the app carried two rates in six places and none at all in a
seventh: the DMRG solver optimised excess return over 6%, the optimizer then
*reported* a Sharpe on raw return, the factor and tail-risk models used 6.5%,
and the two API routes used 6%. Two runs of the same portfolio could therefore
disagree about its Sharpe ratio by a whole point.
"""

from decimal import Decimal
from types import SimpleNamespace

import numpy as np
import pytest

from vriddhi.config import get_settings
from vriddhi.core.dmrg_optimizer import DMRGOptimizer
from vriddhi.risk.factor_model import IndianFactorModel
from vriddhi.risk.regime_detector import RISK_FREE_RATE as REGIME_RATE
from vriddhi.risk.tail_risk import TailRiskCalculator
from vriddhi.workers.optimization import RISK_FREE_RATE as WORKER_RATE
from vriddhi.workers.optimization import _calculate_metrics

CONFIGURED = get_settings().market.risk_free_rate


def test_every_module_uses_the_configured_rate():
    """Each module below used to hardcode its own 0.06 or 0.065."""
    import inspect

    rates = {
        "workers.optimization": WORKER_RATE,
        "risk.regime_detector": REGIME_RATE,
        "risk.factor_model": IndianFactorModel.RISK_FREE_RATE,
        "risk.tail_risk": inspect.signature(
            TailRiskCalculator.calculate_risk_metrics
        ).parameters["risk_free_rate"].default,
        "core.dmrg_optimizer": inspect.signature(DMRGOptimizer.__init__)
        .parameters["risk_free_rate"]
        .default,
    }

    disagreeing = {name: rate for name, rate in rates.items() if rate != CONFIGURED}
    assert not disagreeing, f"these do not use MARKET_RISK_FREE_RATE={CONFIGURED}: {disagreeing}"


def test_the_configured_rate_is_plausible_for_india():
    """A sanity band around the RBI repo rate; a typo here skews every Sharpe."""
    assert 0.03 <= CONFIGURED <= 0.10
    assert get_settings().market.trading_days_per_year == 252


def holding(price: float, qty: float):
    return SimpleNamespace(current_price=Decimal(str(price)), quantity=Decimal(str(qty)))


def test_reported_sharpe_is_on_excess_return():
    """
    The optimizer reported `port_return / port_vol`, so a portfolio returning
    exactly the risk-free rate scored a positive Sharpe instead of zero.
    """
    rng = np.random.default_rng(11)
    n = 2000
    daily = CONFIGURED / 252
    # Two assets whose mean daily return is exactly the risk-free rate.
    returns = rng.standard_normal((n, 2)) * 0.01
    returns -= returns.mean(axis=0)
    returns += daily

    weights = np.array([0.5, 0.5])
    metrics = _calculate_metrics(returns, weights, ["A", "B"], [holding(100, 1), holding(100, 1)])

    assert metrics["optimized"]["sharpe_ratio"] == pytest.approx(0.0, abs=0.02), (
        "earning exactly the risk-free rate is a Sharpe of zero, not a positive number"
    )


def test_sharpe_matches_the_returned_return_and_volatility():
    """The three numbers shown to the user must be consistent with each other."""
    rng = np.random.default_rng(3)
    returns = rng.standard_normal((1000, 3)) * 0.012 + 0.0006

    weights = np.array([0.5, 0.3, 0.2])
    metrics = _calculate_metrics(
        returns, weights, ["A", "B", "C"], [holding(100, 1), holding(100, 1), holding(100, 1)]
    )["optimized"]

    expected = (metrics["expected_return"] - CONFIGURED) / metrics["volatility"]
    assert metrics["sharpe_ratio"] == pytest.approx(expected, abs=0.01)
