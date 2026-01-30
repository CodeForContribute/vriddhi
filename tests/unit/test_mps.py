"""
Unit tests for Matrix Product State (MPS) implementation.

Tests the core MPS tensor operations used for representing
joint probability distributions of multi-asset returns.
"""

import numpy as np
import pytest

# Import the module being tested
from tensor_portfolio.core.mps import MatrixProductState, MPSConfig


class TestMPSConfig:
    """Test MPSConfig dataclass."""

    def test_default_config(self):
        """Test default configuration values."""
        config = MPSConfig(num_assets=5)
        assert config.num_assets == 5
        assert config.physical_dim == 40
        assert config.bond_dim == 32
        assert config.max_bond_dim == 64

    def test_custom_config(self):
        """Test custom configuration values."""
        config = MPSConfig(
            num_assets=10,
            physical_dim=50,
            bond_dim=64,
            max_bond_dim=128,
        )
        assert config.num_assets == 10
        assert config.physical_dim == 50
        assert config.bond_dim == 64
        assert config.max_bond_dim == 128

    def test_config_requires_num_assets(self):
        """Test that num_assets is required."""
        with pytest.raises(TypeError):
            MPSConfig()  # Missing required argument


class TestMatrixProductStateInit:
    """Test MPS initialization."""

    def test_init_basic(self):
        """Test basic MPS initialization."""
        num_assets = 5
        physical_dim = 20
        bond_dim = 16

        mps = MatrixProductState(
            num_assets=num_assets,
            physical_dim=physical_dim,
            bond_dim=bond_dim,
        )

        assert mps.num_assets == num_assets
        assert mps.physical_dim == physical_dim
        assert mps.bond_dim == bond_dim
        assert len(mps.tensors) == num_assets
        # Check boundary tensors have correct shape
        assert mps.tensors[0].shape[0] == 1  # Left boundary
        assert mps.tensors[-1].shape[2] == 1  # Right boundary

    def test_init_tensor_shapes(self):
        """Test that tensors have correct shapes."""
        num_assets = 3
        physical_dim = 10
        bond_dim = 8

        mps = MatrixProductState(
            num_assets=num_assets,
            physical_dim=physical_dim,
            bond_dim=bond_dim,
        )

        # First tensor: (1, d, chi)
        assert mps.tensors[0].shape[0] == 1
        assert mps.tensors[0].shape[1] == physical_dim

        # Last tensor: (chi, d, 1)
        assert mps.tensors[-1].shape[1] == physical_dim
        assert mps.tensors[-1].shape[2] == 1


class TestMPSOperations:
    """Test MPS tensor operations."""

    @pytest.fixture
    def sample_mps(self):
        """Create a sample MPS for testing."""
        return MatrixProductState(
            num_assets=4,
            physical_dim=20,
            bond_dim=16,
        )

    def test_normalize(self, sample_mps):
        """Test MPS normalization."""
        sample_mps.normalize()
        norm = sample_mps._compute_norm()
        assert np.isclose(norm, 1.0, atol=1e-5)

    def test_left_canonicalize(self, sample_mps):
        """Test left canonicalization."""
        sample_mps.left_canonicalize()
        # Just verify it runs without error
        assert sample_mps._canonical_center is not None

    def test_right_canonicalize(self, sample_mps):
        """Test right canonicalization."""
        sample_mps.right_canonicalize()
        # Just verify it runs without error
        assert sample_mps._canonical_center is not None

    def test_truncate(self, sample_mps):
        """Test bond dimension truncation."""
        new_bond_dim = 8
        truncation_error = sample_mps.truncate(new_bond_dim)

        # Check all bond dimensions are at most new_bond_dim
        bond_dims = sample_mps.get_bond_dimensions()
        assert all(bd <= new_bond_dim for bd in bond_dims)
        assert truncation_error >= 0

    def test_compute_norm(self, sample_mps):
        """Test norm computation."""
        norm = sample_mps._compute_norm()
        assert isinstance(norm, float)
        assert norm > 0

    def test_copy(self, sample_mps):
        """Test MPS copy."""
        mps_copy = sample_mps.copy()
        assert mps_copy.num_assets == sample_mps.num_assets
        assert len(mps_copy.tensors) == len(sample_mps.tensors)
        # Verify it's a deep copy
        mps_copy.tensors[0][0, 0, 0] = 999.0
        assert sample_mps.tensors[0][0, 0, 0] != 999.0

    def test_get_bond_dimensions(self, sample_mps):
        """Test getting bond dimensions."""
        bond_dims = sample_mps.get_bond_dimensions()
        assert len(bond_dims) == sample_mps.num_assets - 1
        assert all(isinstance(bd, int) for bd in bond_dims)

    def test_total_parameters(self, sample_mps):
        """Test total parameter count."""
        total = sample_mps.total_parameters()
        assert total > 0
        assert total == sum(t.size for t in sample_mps.tensors)


class TestMPSFitting:
    """Test MPS fitting to historical data."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample return data.

        Note: Parameters reduced for CI performance.
        """
        np.random.seed(42)
        n_samples = 100  # Reduced from 252 for CI
        n_assets = 3  # Reduced from 5 for CI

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
            num_assets=sample_returns.shape[1],
            physical_dim=15,  # Reduced from 30 for CI
            bond_dim=8,  # Reduced from 16 for CI
        )

        error = mps.fit(sample_returns, method="svd")
        assert isinstance(error, float)
        assert mps._compute_norm() > 0

    def test_fit_dmrg(self):
        """Test MPS fitting using DMRG method."""
        # Use minimal parameters to avoid timeout in CI
        # DMRG has O(n²) numerical gradient computation
        np.random.seed(42)
        small_returns = np.random.randn(50, 3) * 0.02  # Fewer samples and assets

        mps = MatrixProductState(
            num_assets=3,
            physical_dim=10,  # Reduced from 30
            bond_dim=4,  # Reduced from 16
        )

        error = mps.fit(small_returns, method="dmrg", max_sweeps=1)
        assert isinstance(error, float)


class TestMPSStatistics:
    """Test statistical computations from MPS."""

    @pytest.fixture
    def fitted_mps(self):
        """Create a fitted MPS for testing."""
        np.random.seed(42)
        n_assets = 3  # Reduced from 4 for CI
        returns = np.random.randn(80, n_assets) * 0.02  # Reduced from 200

        mps = MatrixProductState(
            num_assets=n_assets,
            physical_dim=12,  # Reduced from 25 for CI
            bond_dim=6,  # Reduced from 12 for CI
        )
        mps.fit(returns, method="svd")
        return mps

    def test_expected_return(self, fitted_mps):
        """Test expected return calculation."""
        weights = np.array([0.34, 0.33, 0.33])  # 3 assets
        expected_return = fitted_mps.expected_return(weights)

        assert isinstance(expected_return, float)
        assert np.isfinite(expected_return)

    def test_variance(self, fitted_mps):
        """Test variance calculation."""
        weights = np.array([0.34, 0.33, 0.33])  # 3 assets
        variance = fitted_mps.variance(weights)

        assert isinstance(variance, float)
        assert variance >= 0  # Variance must be non-negative

    def test_cvar(self, fitted_mps):
        """Test Conditional Value at Risk calculation."""
        weights = np.array([0.34, 0.33, 0.33])  # 3 assets
        cvar = fitted_mps.cvar(weights, confidence=0.95)

        assert isinstance(cvar, float)
        assert np.isfinite(cvar)

    def test_marginal(self, fitted_mps):
        """Test marginal distribution extraction."""
        marginal = fitted_mps.marginal(asset_idx=0)

        assert len(marginal) == fitted_mps.physical_dim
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
            num_assets=n_assets,
            physical_dim=20,
            bond_dim=10,
        )
        mps.fit(returns, method="svd")
        return mps

    def test_sample_shape(self, fitted_mps):
        """Test that samples have correct shape."""
        n_samples = 200  # Reduced from 1000 for CI
        samples = fitted_mps.sample(num_samples=n_samples)

        assert samples.shape == (n_samples, fitted_mps.num_assets)

    def test_sample_finite(self, fitted_mps):
        """Test that samples are finite values."""
        samples = fitted_mps.sample(num_samples=500)
        assert np.all(np.isfinite(samples))

    def test_sample_statistics(self, fitted_mps):
        """Test that sampled statistics are reasonable."""
        n_samples = 500  # Reduced from 5000 for CI
        samples = fitted_mps.sample(num_samples=n_samples)

        # Sample mean should be reasonable (not extreme)
        sample_mean = np.mean(samples, axis=0)
        assert np.all(np.abs(sample_mean) < 0.5)  # Reasonable mean


class TestMPSEdgeCases:
    """Test edge cases and error handling."""

    def test_single_asset(self):
        """Test MPS with single asset."""
        mps = MatrixProductState(
            num_assets=1,
            physical_dim=20,
            bond_dim=8,
        )
        assert mps.num_assets == 1
        assert len(mps.tensors) == 1

    def test_empty_returns_raises(self):
        """Test that empty returns raise an error."""
        mps = MatrixProductState(
            num_assets=3,
            physical_dim=20,
            bond_dim=8,
        )

        with pytest.raises(ValueError):
            mps.fit(np.array([]).reshape(0, 3))

    def test_mismatched_assets_raises(self):
        """Test that mismatched number of assets raises error."""
        mps = MatrixProductState(
            num_assets=3,
            physical_dim=20,
            bond_dim=8,
        )

        with pytest.raises(ValueError):
            # Try to fit with 5 assets instead of 3
            mps.fit(np.random.randn(100, 5))

    def test_variance_with_invalid_weights(self):
        """Test that invalid weights raise error in variance."""
        np.random.seed(42)
        mps = MatrixProductState(
            num_assets=3,
            physical_dim=20,
            bond_dim=8,
        )
        mps.fit(np.random.randn(100, 3) * 0.02)

        # Wrong number of weights
        with pytest.raises(ValueError):
            mps.variance(np.array([0.5, 0.5]))  # Only 2 weights for 3 assets

    def test_cvar_with_invalid_confidence(self):
        """Test that invalid confidence level raises error."""
        np.random.seed(42)
        mps = MatrixProductState(
            num_assets=3,
            physical_dim=20,
            bond_dim=8,
        )
        mps.fit(np.random.randn(100, 3) * 0.02)

        with pytest.raises(ValueError):
            mps.cvar(np.array([0.33, 0.33, 0.34]), confidence=1.5)  # Invalid confidence


class TestMPSGetProbability:
    """Test probability computation."""

    @pytest.fixture
    def fitted_mps(self):
        """Create a fitted MPS for testing."""
        np.random.seed(42)
        n_assets = 3
        returns = np.random.randn(150, n_assets) * 0.02

        mps = MatrixProductState(
            num_assets=n_assets,
            physical_dim=20,
            bond_dim=10,
        )
        mps.fit(returns, method="svd")
        return mps

    def test_get_probability(self, fitted_mps):
        """Test getting probability of specific returns."""
        returns = np.array([0.01, -0.005, 0.002])
        prob = fitted_mps.get_probability(returns)

        assert isinstance(prob, float)
        assert prob >= 0  # Probability must be non-negative
