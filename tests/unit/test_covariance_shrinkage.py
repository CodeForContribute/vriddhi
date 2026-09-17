"""
Ledoit-Wolf shrinkage intensity.

risk/covariance.py has had a shrinkage estimator since the first commit, but
nothing ever called it, so nobody noticed that its Frobenius norm omitted the
diagonal. d^2 came out far too small, the intensity ratio saturated, and the
estimator returned a scaled identity - throwing the data away - for every
shape tested. Wiring it into the optimizer made that visible immediately:
minimum variance went back to recommending equal weight.

The reference values below were taken from sklearn's implementation, which is
cross-checked directly when sklearn is installed.
"""

import numpy as np
import pytest

from vriddhi.risk.covariance import CovarianceEstimator, ShrinkageMethod

# (n_observations, n_assets) -> shrinkage intensity, seed 4, vols U(0.1, 0.4)
REFERENCE = {
    (250, 2): 0.0596,
    (250, 20): 0.1482,
    (120, 50): 0.5367,
    (60, 80): 0.7331,
}


def sample(n_obs: int, n_assets: int, seed: int = 4) -> np.ndarray:
    """Deterministic daily returns; the RNG stream is stable across numpy versions."""
    rng = np.random.default_rng(seed)
    streams = []
    for shape in REFERENCE:
        vols = rng.uniform(0.1, 0.4, shape[1])
        returns = rng.standard_normal(shape) * (vols / np.sqrt(252))
        streams.append((shape, returns))
    return dict(streams)[(n_obs, n_assets)]


def shrinkage_of(returns: np.ndarray) -> float:
    return (
        CovarianceEstimator(method=ShrinkageMethod.LEDOIT_WOLF, annualize=False)
        .estimate(returns)
        .shrinkage_intensity
    )


@pytest.mark.parametrize(("shape", "expected"), REFERENCE.items())
def test_shrinkage_matches_the_reference_implementation(shape, expected):
    assert shrinkage_of(sample(*shape)) == pytest.approx(expected, abs=1e-3)


def test_shrinkage_never_saturates_on_well_estimated_data():
    """
    250 sessions for 2 assets is an easy estimation problem: shrinkage should
    be a few percent. It was 1.0, which discards the covariance entirely and
    hands every optimizer a scaled identity - whose minimum-variance portfolio
    is equal weight no matter what the assets actually did.
    """
    assert shrinkage_of(sample(250, 2)) < 0.10


def test_shrinkage_grows_as_estimation_gets_harder():
    """More assets per observation means a noisier sample covariance."""
    intensities = [shrinkage_of(sample(*shape)) for shape in REFERENCE]
    assert intensities == sorted(intensities), f"not monotonic: {intensities}"
    assert intensities[-1] > 0.5, "80 assets from 60 days must shrink hard"


def test_agrees_with_sklearn():
    """The cross-check the reference values came from."""
    sklearn_covariance = pytest.importorskip("sklearn.covariance")

    for shape in REFERENCE:
        returns = sample(*shape)
        centered = returns - returns.mean(axis=0)
        _, expected = sklearn_covariance.ledoit_wolf(centered, assume_centered=True)
        assert shrinkage_of(returns) == pytest.approx(expected, abs=1e-6), shape


def test_the_shrunk_matrix_is_a_convex_blend_of_sample_and_target():
    returns = sample(120, 50)
    intensity = shrinkage_of(returns)

    centered = returns - returns.mean(axis=0)
    n = len(centered)
    sample_cov = centered.T @ centered / n
    target = np.trace(sample_cov) / centered.shape[1] * np.eye(centered.shape[1])
    expected = intensity * target + (1 - intensity) * sample_cov

    actual = (
        CovarianceEstimator(method=ShrinkageMethod.LEDOIT_WOLF, annualize=False)
        .estimate(returns)
        .covariance
    )

    assert np.allclose(actual, expected, atol=1e-12)
