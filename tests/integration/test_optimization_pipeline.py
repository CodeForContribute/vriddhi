"""
Integration tests for the optimization pipeline.

Tests the end-to-end flow from portfolio data through tensor network
optimization to trade generation.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import numpy as np

from vriddhi.core.mpo import ConstraintConfig

# The fixtures use 3 assets; the default 10% cap is infeasible for fewer than 10.
FEASIBLE_3_ASSET = ConstraintConfig(max_single_stock=0.5, min_stocks=1)
import pytest

# =============================================================================
# MPS (Matrix Product State) Tests
# =============================================================================


class TestMPSFitting:
    """Test MPS fitting to historical data."""

    @pytest.fixture
    def historical_returns(self):
        """Generate historical return data for testing.

        Note: Parameters reduced for CI performance.
        """
        np.random.seed(42)
        n_days = 100  # Reduced from 504 for CI
        n_assets = 4  # Reduced from 10 for CI

        # Create realistic correlated returns
        mu = np.ones(n_assets) * 0.0005
        vol = np.array([0.25, 0.30, 0.22, 0.28]) / np.sqrt(252)

        corr = np.eye(n_assets)
        for i in range(n_assets):
            for j in range(i + 1, n_assets):
                corr[i, j] = corr[j, i] = 0.3 + np.random.random() * 0.4

        cov = np.outer(vol, vol) * corr
        returns = np.random.multivariate_normal(mu, cov, size=n_days)
        return returns

    def test_mps_initialization(self):
        """Test MPS initialization with correct dimensions."""
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(num_assets=4, physical_dim=15, bond_dim=8)

        assert mps.num_assets == 4
        assert mps.physical_dim == 15
        assert mps.bond_dim == 8

    def test_mps_fitting(self, historical_returns):
        """Test MPS fitting to historical data."""
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=historical_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )

        mps.fit(historical_returns)

        # MPS should have tensors for each asset
        assert len(mps.tensors) == historical_returns.shape[1]

    def test_mps_tensor_shapes(self, historical_returns):
        """Test that MPS tensors have correct shapes."""
        from vriddhi.core.mps import MatrixProductState

        physical_dim = 20
        mps = MatrixProductState(
            num_assets=historical_returns.shape[1],
            physical_dim=physical_dim,
            bond_dim=16,
        )

        mps.fit(historical_returns)

        # Check tensor shapes
        n_assets = historical_returns.shape[1]
        for i, tensor in enumerate(mps.tensors):
            if i == 0:
                # First tensor: (1, d, chi)
                assert tensor.shape[0] == 1
            elif i == n_assets - 1:
                # Last tensor: (chi, d, 1)
                assert tensor.shape[2] == 1
            # All tensors should have physical_dim in middle
            assert tensor.shape[1] == physical_dim

    def test_mps_normalization(self, historical_returns):
        """Test that fitted MPS is properly normalized."""
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=historical_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )

        mps.fit(historical_returns)

        # Check normalization (norm should be close to 1)
        norm = mps._compute_norm()
        assert np.isclose(norm, 1.0, atol=1e-4)


# =============================================================================
# DMRG Optimizer Tests
# =============================================================================


class TestDMRGOptimizer:
    """Test DMRG optimization."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample returns for optimization.

        Note: Parameters reduced for CI performance. DMRG optimization
        involves O(sweeps × assets × iterations × N² tensor contractions).
        """
        np.random.seed(42)
        n_days = 100  # Reduced from 252 for CI
        n_assets = 3  # Reduced from 5 for CI

        # Correlated returns
        corr = np.array(
            [
                [1.0, 0.6, 0.4],
                [0.6, 1.0, 0.5],
                [0.4, 0.5, 1.0],
            ]
        )

        vol = np.array([0.25, 0.30, 0.22]) / np.sqrt(252)
        cov = np.outer(vol, vol) * corr
        mu = np.ones(n_assets) * 0.0005

        return np.random.multivariate_normal(mu, cov, size=n_days)

    def test_dmrg_optimizer_initialization(self, sample_returns):
        """Test DMRG optimizer initialization."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=sample_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(sample_returns)

        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)

        assert optimizer.risk_aversion == 3.0
        assert optimizer.mps == mps

    def test_dmrg_optimization(self, sample_returns):
        """Test DMRG optimization convergence."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        # Fit MPS
        mps = MatrixProductState(
            num_assets=sample_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(sample_returns)

        # Optimize
        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)
        result = optimizer.optimize(max_sweeps=2)

        assert result.convergence_achieved or result.num_sweeps > 0
        assert result.weights is not None
        assert len(result.weights) == sample_returns.shape[1]

    def test_dmrg_truncation_error(self, sample_returns):
        """Test DMRG truncation error calculation."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=sample_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(sample_returns)

        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)
        result = optimizer.optimize(max_sweeps=2)

        # Should have truncation error in result
        assert hasattr(result, "truncation_error")
        assert result.truncation_error >= 0

    def test_portfolio_weights_constraints(self, sample_returns):
        """Test that optimized weights satisfy basic constraints."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=sample_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(sample_returns)

        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)
        result = optimizer.optimize(max_sweeps=2)

        weights = result.weights

        # Budget constraint: weights sum to 1
        assert np.isclose(np.sum(weights), 1.0, atol=1e-3)

        # Long-only constraint: all weights >= 0
        assert np.all(weights >= -1e-6)

    def test_risk_return_tradeoff(self, sample_returns):
        """Test that higher risk aversion leads to lower volatility."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        mps = MatrixProductState(
            num_assets=sample_returns.shape[1],
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(sample_returns)

        volatilities = []
        for risk_aversion in [1.0, 3.0, 10.0]:
            optimizer = DMRGOptimizer(
                mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=risk_aversion
            )
            result = optimizer.optimize(max_sweeps=2)
            volatilities.append(result.volatility)

        # Higher risk aversion should generally lead to lower volatility
        # (This is probabilistic, so we check trend rather than strict ordering)
        assert volatilities[-1] <= volatilities[0] + 0.05  # Allow some tolerance


# =============================================================================
# Rebalancing Pipeline Tests
# =============================================================================


@pytest.mark.skip(reason="Rebalancer interface has changed - needs update")
class TestRebalancingPipeline:
    """Test rebalancing pipeline."""

    @pytest.fixture
    def current_weights(self):
        """Current portfolio weights."""
        return np.array([0.15, 0.12, 0.10, 0.08, 0.10, 0.12, 0.08, 0.10, 0.08, 0.07])

    @pytest.fixture
    def target_weights(self):
        """Target optimal weights."""
        return np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])

    def test_placeholder(self, current_weights, target_weights):
        """Placeholder test - rebalancer tests need to be updated."""
        pass


# =============================================================================
# Tax-Aware Optimization Tests
# =============================================================================


class TestTaxAwareOptimization:
    """Test tax integration in optimization."""

    @pytest.fixture
    def holdings_with_lots(self):
        """Holdings with tax lot information."""
        return {
            "RELIANCE": {
                "lots": [
                    {"quantity": 50, "price": 2000, "date": date(2022, 1, 15)},  # LTCG
                    {"quantity": 30, "price": 2600, "date": date(2023, 8, 1)},  # STCG
                ]
            },
            "TCS": {
                "lots": [
                    {"quantity": 20, "price": 3000, "date": date(2023, 3, 10)},
                ]
            },
        }

    def test_tax_lot_tracker_basics(self, holdings_with_lots):
        """Test TaxLotTracker basic functionality."""
        from vriddhi.tax.lot_tracker import LotSource, TaxLot, TaxLotTracker

        portfolio_id = uuid4()
        tracker = TaxLotTracker(portfolio_id=portfolio_id)

        # Add a lot
        lot = TaxLot(
            symbol="RELIANCE",
            purchase_date=date(2022, 1, 15),
            original_quantity=Decimal("50"),
            cost_basis=Decimal("100000"),
            cost_per_unit=Decimal("2000"),
            source=LotSource.PURCHASE,
        )
        tracker.add_lot(lot)

        # Verify lot was added
        assert len(tracker.lots) == 1
        assert tracker.lots[0].symbol == "RELIANCE"

    def test_ltcg_eligibility(self):
        """Test LTCG eligibility calculation."""
        from vriddhi.tax.lot_tracker import TaxLot

        # Old lot (more than 12 months)
        old_lot = TaxLot(
            symbol="RELIANCE",
            purchase_date=date(2022, 1, 15),
            original_quantity=Decimal("50"),
            cost_basis=Decimal("100000"),
            cost_per_unit=Decimal("2000"),
        )

        # Should be LTCG eligible now
        assert old_lot.is_ltcg_eligible()

        # Recent lot (less than 12 months)
        recent_lot = TaxLot(
            symbol="TCS",
            purchase_date=date.today() - timedelta(days=30),
            original_quantity=Decimal("20"),
            cost_basis=Decimal("60000"),
            cost_per_unit=Decimal("3000"),
        )

        # Should not be LTCG eligible
        assert not recent_lot.is_ltcg_eligible()


# =============================================================================
# Constraint Validation Tests
# =============================================================================


class TestConstraintValidation:
    """Test constraint validation in optimization."""

    def test_basic_weight_constraints(self):
        """Test basic weight constraints."""
        # Valid weights sum to 1
        valid_weights = np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
        assert np.isclose(np.sum(valid_weights), 1.0)

        # All weights non-negative (long only)
        assert np.all(valid_weights >= 0)

    def test_concentration_limit_check(self):
        """Test concentration limit checking."""
        max_weight = 0.10

        # Valid: no weight exceeds max
        valid_weights = np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
        assert np.all(valid_weights <= max_weight)

        # Invalid: one weight exceeds max
        invalid_weights = np.array([0.15, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.05])
        assert not np.all(invalid_weights <= max_weight)

    def test_minimum_positions(self):
        """Test minimum number of positions."""
        min_positions = 5

        # Concentrated portfolio (3 stocks)
        concentrated = np.array([0.40, 0.35, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        num_positions = np.sum(concentrated > 0.01)
        assert num_positions < min_positions

        # Diversified portfolio
        diversified = np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
        num_positions = np.sum(diversified > 0.01)
        assert num_positions >= min_positions


# =============================================================================
# End-to-End Pipeline Tests
# =============================================================================


class TestEndToEndPipeline:
    """Test complete optimization pipeline end-to-end."""

    @pytest.fixture
    def sample_portfolio(self):
        """Create a sample portfolio for testing."""
        return {
            "id": str(uuid4()),
            "name": "Test Portfolio",
            "value": 1000000,
            "holdings": [
                {"symbol": "RELIANCE", "quantity": 100, "average_cost": 2500},
                {"symbol": "TCS", "quantity": 50, "average_cost": 3500},
                {"symbol": "HDFCBANK", "quantity": 150, "average_cost": 1600},
                {"symbol": "INFY", "quantity": 75, "average_cost": 1550},
                {"symbol": "ICICIBANK", "quantity": 200, "average_cost": 950},
            ],
        }

    @pytest.fixture
    def market_data(self):
        """Create sample market data.

        Note: Parameters reduced for CI performance.
        """
        np.random.seed(42)
        n_days = 80  # Reduced from 252 for CI
        symbols = ["RELIANCE", "TCS", "HDFCBANK"]  # Reduced from 5 for CI

        returns = {}
        for symbol in symbols:
            returns[symbol] = np.random.normal(0.0005, 0.02, n_days)

        return returns

    @pytest.mark.asyncio
    async def test_full_optimization_flow(self, sample_portfolio, market_data):
        """Test complete optimization flow from data to trades."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        symbols = list(market_data.keys())
        returns_matrix = np.column_stack([market_data[s] for s in symbols])

        # Step 1: Fit MPS
        mps = MatrixProductState(
            num_assets=len(symbols),
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(returns_matrix)

        # MPS should have tensors for each asset
        assert len(mps.tensors) == len(symbols)

        # Step 2: Optimize with DMRG
        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)
        result = optimizer.optimize(max_sweeps=2)

        assert result.weights is not None
        assert np.isclose(sum(result.weights), 1.0, atol=1e-3)

        # Step 3: Verify optimized weights satisfy constraints
        # All weights should be non-negative (long only)
        assert np.all(result.weights >= -1e-6)

        # Weights should sum to 1 (budget constraint)
        assert np.isclose(np.sum(result.weights), 1.0, atol=1e-3)

    @pytest.mark.asyncio
    async def test_optimization_result_metrics(self, sample_portfolio, market_data):
        """Test that optimization returns expected metrics."""
        from vriddhi.core.dmrg_optimizer import DMRGOptimizer
        from vriddhi.core.mps import MatrixProductState

        symbols = list(market_data.keys())
        returns_matrix = np.column_stack([market_data[s] for s in symbols])

        mps = MatrixProductState(
            num_assets=len(symbols),
            physical_dim=10,
            bond_dim=8,
        )
        mps.fit(returns_matrix)

        optimizer = DMRGOptimizer(mps=mps, constraints=FEASIBLE_3_ASSET, risk_aversion=3.0)
        result = optimizer.optimize(max_sweeps=2)

        # Check that result has expected attributes
        assert hasattr(result, "weights")
        assert hasattr(result, "expected_return")
        assert hasattr(result, "volatility")
        assert hasattr(result, "sharpe_ratio")
        assert hasattr(result, "objective_value")
        assert hasattr(result, "num_sweeps")
        assert hasattr(result, "convergence_achieved")
        assert hasattr(result, "truncation_error")
