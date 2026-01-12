"""
Unit tests for Matrix Product State (MPS) implementation.

Tests the core MPS tensor operations used for representing
joint probability distributions of multi-asset returns.
"""

import numpy as np
import pytest
from unittest.mock import Mock, patch

# Import the module being tested
from tensor_portfolio.core.mps import MatrixProductState, MPSConfig


class TestMPSConfig:
    """Test MPSConfig dataclass."""

    def test_default_config(self):
        """Test default configuration values."""
        config = MPSConfig()
        assert config.physical_dim == 40
        assert config.bond_dim == 32
        assert config.max_bond_dim == 64
        assert config.return_min == -0.15
        assert config.return_max == 0.15
        assert config.convergence_tol == 1e-6

    def test_custom_config(self):
        """Test custom configuration values."""
        config = MPSConfig(
            physical_dim=50,
            bond_dim=64,
            max_bond_dim=128,
            return_min=-0.20,
            return_max=0.20,
        )
        assert config.physical_dim == 50
        assert config.bond_dim == 64
        assert config.max_bond_dim == 128

    def test_config_validation(self):
        """Test configuration validation."""
        with pytest.raises(ValueError):
            MPSConfig(physical_dim=0)

        with pytest.raises(ValueError):
            MPSConfig(bond_dim=-1)


class TestMatrixProductStateInit:
    """Test MPS initialization."""

    def test_init_random(self):
        """Test random MPS initialization."""
        n_assets = 5
        physical_dim = 20
        bond_dim = 16

        mps = MatrixProductState(
            n_assets=n_assets,
            config=MPSConfig(physical_dim=physical_dim, bond_dim=bond_dim),
        )

        assert mps.n_assets == n_assets
        assert len(mps.tensors) == n_assets
        # Check boundary tensors have correct shape
        assert mps.tensors[0].shape[0] == 1  # Left boundary
        assert mps.tensors[-1].shape[2] == 1  # Right boundary

    def test_init_from_tensors(self):
        """Test MPS initialization from existing tensors."""
        n_assets = 3
        physical_dim = 10
        bond_dim = 8

        # Create tensors with correct shapes
        tensors = [
            np.random.randn(1, physical_dim, bond_dim),  # Left boundary
            np.random.randn(bond_dim, physical_dim, bond_dim),  # Middle
            np.random.randn(bond_dim, physical_dim, 1),  # Right boundary
        ]

        mps = MatrixProductState.from_tensors(tensors)
        assert mps.n_assets == n_assets
        assert len(mps.tensors) == n_assets


class TestMPSOperations:
    """Test MPS tensor operations."""

    @pytest.fixture
    def sample_mps(self):
        """Create a sample MPS for testing."""
        return MatrixProductState(
            n_assets=4,
            config=MPSConfig(physical_dim=20, bond_dim=16),
        )

    def test_normalize(self, sample_mps):
        """Test MPS normalization."""
        sample_mps.normalize()
        norm = sample_mps.compute_norm()
        assert np.isclose(norm, 1.0, atol=1e-6)

    def test_left_canonicalize(self, sample_mps):
        """Test left canonicalization."""
        sample_mps.left_canonicalize()

        # Check that left tensors are left-orthogonal
        for i in range(sample_mps.n_assets - 1):
            A = sample_mps.tensors[i]
            # Reshape to (left*physical, right)
            A_mat = A.reshape(-1, A.shape[2])
            # Should be orthogonal: A^T A = I
            product = A_mat.T @ A_mat
            assert np.allclose(product, np.eye(product.shape[0]), atol=1e-5)

    def test_right_canonicalize(self, sample_mps):
        """Test right canonicalization."""
        sample_mps.right_canonicalize()

        # Check that right tensors are right-orthogonal
        for i in range(1, sample_mps.n_assets):
            B = sample_mps.tensors[i]
            # Reshape to (left, physical*right)
            B_mat = B.reshape(B.shape[0], -1)
            # Should be orthogonal: B B^T = I
            product = B_mat @ B_mat.T
            assert np.allclose(product, np.eye(product.shape[0]), atol=1e-5)

    def test_truncate(self, sample_mps):
        """Test bond dimension truncation."""
        original_bond_dim = sample_mps.config.bond_dim
        new_bond_dim = original_bond_dim // 2

        sample_mps.truncate(max_bond_dim=new_bond_dim)

        # Check all bond dimensions are at most new_bond_dim
        for i, tensor in enumerate(sample_mps.tensors):
            if i < len(sample_mps.tensors) - 1:
                assert tensor.shape[2] <= new_bond_dim

    def test_compute_norm(self, sample_mps):
        """Test norm computation."""
        norm = sample_mps.compute_norm()
        assert isinstance(norm, float)
        assert norm > 0


class TestMPSFitting:
    """Test MPS fitting to historical data."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample return data."""
        np.random.seed(42)
        n_samples = 252  # 1 year of daily data
        n_assets = 5

        # Generate correlated returns
        cov = np.eye(n_assets) * 0.04
        for i in range(n_assets):
            for j in range(i + 1, n_assets):
                cov[i, j] = cov[j, i] = 0.02

        returns = np.random.multivariate_normal(
            mean=np.zeros(n_assets) + 0.0004,  # ~10% annual return
            cov=cov / 252,
            size=n_samples,
        )
        return returns

    def test_fit_svd(self, sample_returns):
        """Test MPS fitting using SVD method."""
        mps = MatrixProductState(
            n_assets=sample_returns.shape[1],
            config=MPSConfig(physical_dim=30, bond_dim=16),
        )

        mps.fit(sample_returns, method="svd")
        assert mps.is_fitted
        assert mps.compute_norm() > 0

    def test_fit_dmrg(self, sample_returns):
        """Test MPS fitting using DMRG method."""
        mps = MatrixProductState(
            n_assets=sample_returns.shape[1],
            config=MPSConfig(physical_dim=30, bond_dim=16),
        )

        mps.fit(sample_returns, method="dmrg", max_sweeps=3)
        assert mps.is_fitted


class TestMPSStatistics:
    """Test statistical computations from MPS."""

    @pytest.fixture
    def fitted_mps(self):
        """Create a fitted MPS for testing."""
        np.random.seed(42)
        n_assets = 4
        returns = np.random.randn(200, n_assets) * 0.02

        mps = MatrixProductState(
            n_assets=n_assets,
            config=MPSConfig(physical_dim=25, bond_dim=12),
        )
        mps.fit(returns, method="svd")
        return mps

    def test_expected_return(self, fitted_mps):
        """Test expected return calculation."""
        weights = np.array([0.25, 0.25, 0.25, 0.25])
        expected_return = fitted_mps.expected_return(weights)

        assert isinstance(expected_return, float)
        assert np.isfinite(expected_return)

    def test_variance(self, fitted_mps):
        """Test variance calculation."""
        weights = np.array([0.25, 0.25, 0.25, 0.25])
        variance = fitted_mps.variance(weights)

        assert isinstance(variance, float)
        assert variance >= 0  # Variance must be non-negative

    def test_cvar(self, fitted_mps):
        """Test Conditional Value at Risk calculation."""
        weights = np.array([0.25, 0.25, 0.25, 0.25])
        cvar = fitted_mps.cvar(weights, alpha=0.05)

        assert isinstance(cvar, float)
        assert cvar <= 0  # CVaR should typically be negative (loss)

    def test_marginal(self, fitted_mps):
        """Test marginal distribution extraction."""
        marginal = fitted_mps.marginal(asset_idx=0)

        assert len(marginal) == fitted_mps.config.physical_dim
        assert np.isclose(np.sum(marginal), 1.0, atol=1e-5)
        assert all(m >= 0 for m in marginal)  # Probabilities are non-negative


class TestMPSSampling:
    """Test Monte Carlo sampling from MPS."""

    @pytest.fixture
    def fitted_mps(self):
        """Create a fitted MPS for sampling tests."""
        np.random.seed(42)
        n_assets = 3
        returns = np.random.randn(150, n_assets) * 0.02

        mps = MatrixProductState(
            n_assets=n_assets,
            config=MPSConfig(physical_dim=20, bond_dim=10),
        )
        mps.fit(returns, method="svd")
        return mps

    def test_sample_shape(self, fitted_mps):
        """Test that samples have correct shape."""
        n_samples = 1000
        samples = fitted_mps.sample(n_samples=n_samples)

        assert samples.shape == (n_samples, fitted_mps.n_assets)

    def test_sample_range(self, fitted_mps):
        """Test that samples are within valid return range."""
        samples = fitted_mps.sample(n_samples=500)
        config = fitted_mps.config

        assert np.all(samples >= config.return_min)
        assert np.all(samples <= config.return_max)

    def test_sample_statistics(self, fitted_mps):
        """Test that sampled statistics match fitted distribution."""
        n_samples = 5000
        samples = fitted_mps.sample(n_samples=n_samples)

        # Sample mean should be close to expected return
        sample_mean = np.mean(samples, axis=0)
        assert np.all(np.abs(sample_mean) < 0.1)  # Reasonable mean


class TestMPSEdgeCases:
    """Test edge cases and error handling."""

    def test_single_asset(self):
        """Test MPS with single asset."""
        mps = MatrixProductState(
            n_assets=1,
            config=MPSConfig(physical_dim=20, bond_dim=8),
        )
        assert mps.n_assets == 1
        assert len(mps.tensors) == 1

    def test_empty_returns_raises(self):
        """Test that empty returns raise an error."""
        mps = MatrixProductState(
            n_assets=3,
            config=MPSConfig(physical_dim=20, bond_dim=8),
        )

        with pytest.raises(ValueError):
            mps.fit(np.array([]).reshape(0, 3))

    def test_mismatched_assets_raises(self):
        """Test that mismatched number of assets raises error."""
        mps = MatrixProductState(
            n_assets=3,
            config=MPSConfig(physical_dim=20, bond_dim=8),
        )

        with pytest.raises(ValueError):
            # Try to fit with 5 assets instead of 3
            mps.fit(np.random.randn(100, 5))

    def test_invalid_weights_raises(self):
        """Test that invalid weights raise error."""
        np.random.seed(42)
        mps = MatrixProductState(
            n_assets=3,
            config=MPSConfig(physical_dim=20, bond_dim=8),
        )
        mps.fit(np.random.randn(100, 3) * 0.02)

        # Wrong number of weights
        with pytest.raises(ValueError):
            mps.expected_return(np.array([0.5, 0.5]))  # Only 2 weights for 3 assets
