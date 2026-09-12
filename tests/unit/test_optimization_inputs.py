"""
What the optimizer is fed, before it optimises anything.

Four defects in the input pipeline, each of which quietly degraded every run
rather than failing it:

  * open tax lots were selected with Python's `not`, which SQLAlchemy renders
    as WHERE false, so tax-aware runs saw no lots and the tax penalty term
    never fired;
  * the 252-day lookback counted *calendar* days, giving ~173 sessions;
  * returns were computed from raw close, so a split read as a real crash;
  * the covariance was the raw sample estimate, unshrunk, over a window barely
    longer than the number of assets.
"""

from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import numpy as np
import pytest
from sqlalchemy import select

from vriddhi.data.models import TaxLot
from vriddhi.workers.optimization import (
    TRADING_DAYS,
    InsufficientDataError,
    _calculate_returns,
    _covariance,
)


def test_open_tax_lots_are_actually_filtered():
    """`not TaxLot.is_closed` collapsed the entire WHERE clause to false."""
    stmt = select(TaxLot).where(
        TaxLot.portfolio_id == uuid4(), TaxLot.is_closed.is_(False)
    )
    sql = str(stmt.compile(compile_kwargs={"literal_binds": True}))

    assert "WHERE false" not in sql.lower(), "the filter is a constant, no lot can match"
    assert "is_closed IS false" in sql or "is_closed IS 0" in sql


def test_the_worker_query_is_not_a_constant():
    """Guards the real call site, not a reconstruction of it."""
    import inspect

    from vriddhi.workers.optimization import _fetch_tax_lots

    source = inspect.getsource(_fetch_tax_lots)
    assert "not TaxLot.is_closed" not in source, "Python `not` on a column evaluates eagerly"
    assert "is_closed.is_(False)" in source


def price(day: date, symbol: str, close: float, adj: float | None = None):
    return SimpleNamespace(
        date=day, symbol=symbol, close=close, adj_close=close if adj is None else adj
    )


def series(n: int, symbol: str, start: float = 100.0, step: float = 0.4):
    """n sessions of a gently rising price."""
    day = date(2025, 1, 1)
    return [price(day + timedelta(days=i), symbol, start + i * step) for i in range(n)]


def test_a_split_does_not_read_as_a_crash():
    """
    A 1:5 split halves nothing economically, but the raw close drops 80%.
    adj_close carries the adjustment; close does not.
    """
    prices = []
    for i, p in enumerate(series(120, "A")):
        if i >= 60:
            # Post-split: quoted price is a fifth, adjusted history is continuous.
            p = price(p.date, "A", p.close / 5, adj=p.close)
        prices.append(p)
    prices += series(120, "B")

    returns = _calculate_returns(prices, ["A", "B"])

    worst = float(returns[:, 0].min())
    assert worst > -0.5, f"the split still reads as a {worst:.0%} day"


def test_returns_are_trimmed_to_the_requested_number_of_sessions():
    """
    _fetch_prices over-fetches calendar days to land enough sessions; the
    caller asked for a window in trading days and must get one.
    """
    prices = series(400, "A") + series(400, "B")

    returns = _calculate_returns(prices, ["A", "B"], lookback_days=TRADING_DAYS)

    assert len(returns) == TRADING_DAYS


def test_a_short_history_is_refused_rather_than_padded():
    prices = series(40, "A") + series(40, "B")

    with pytest.raises(InsufficientDataError, match="Insufficient price data"):
        _calculate_returns(prices, ["A", "B"])


def noisy_returns(n_obs: int, n_assets: int, seed: int = 5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.standard_normal((n_obs, n_assets)) * 0.012


def test_shrinkage_improves_conditioning_on_a_realistic_window():
    """
    ~250 sessions over 20 holdings: the sample covariance is near-singular and
    a minimum-variance solver will chase whatever the noise made look hedged.
    """
    returns = noisy_returns(TRADING_DAYS, 20)

    sample = _covariance(returns, shrink=False)
    shrunk = _covariance(returns, shrink=True)

    assert np.linalg.cond(shrunk) < np.linalg.cond(sample)
    assert np.all(np.linalg.eigvalsh(shrunk) > 0), "must stay positive definite"


def test_covariance_is_annualised_either_way():
    """Both paths return annual units; mixing the two misstates volatility by 16x."""
    returns = noisy_returns(500, 4)
    daily_var = float(np.cov(returns.T)[0, 0])

    for shrink in (False, True):
        cov = _covariance(returns, shrink=shrink)
        assert cov[0, 0] == pytest.approx(daily_var * TRADING_DAYS, rel=0.25)


def test_shrinkage_falls_back_when_there_are_more_assets_than_days():
    """Degenerate shapes must not raise; they just get the sample estimate."""
    returns = noisy_returns(10, 30)

    cov = _covariance(returns, shrink=True)

    assert cov.shape == (30, 30)
    assert np.all(np.isfinite(cov))
