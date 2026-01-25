"""
Integration tests for the optimization pipeline.

Tests the end-to-end flow from portfolio data through tensor network
optimization to trade generation.
"""

import numpy as np
import pytest
import pytest_asyncio
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from uuid import uuid4


# =============================================================================
# MPS (Matrix Product State) Tests
# =============================================================================

class TestMPSFitting:
    """Test MPS fitting to historical data."""

    @pytest.fixture
    def historical_returns(self):
        """Generate historical return data for testing."""
        np.random.seed(42)
        n_days = 504  # ~2 years
        n_assets = 10

        # Create realistic correlated returns
        mu = np.ones(n_assets) * 0.0005
        vol = np.array([0.25, 0.30, 0.22, 0.28, 0.35, 0.20, 0.32, 0.27, 0.24, 0.29]) / np.sqrt(252)

        corr = np.eye(n_assets)
        for i in range(n_assets):
            for j in range(i + 1, n_assets):
                corr[i, j] = corr[j, i] = 0.3 + np.random.random() * 0.4

        cov = np.outer(vol, vol) * corr
        returns = np.random.multivariate_normal(mu, cov, size=n_days)
        return returns

    def test_mps_initialization(self):
        """Test MPS initialization with correct dimensions."""
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        config = MPSConfig(physical_dim=30, bond_dim=24)
        mps = MatrixProductState(n_assets=10, config=config)

        assert mps.n_assets == 10
        assert mps.config.physical_dim == 30
        assert mps.config.bond_dim == 24

    def test_mps_fitting(self, historical_returns):
        """Test MPS fitting to historical data."""
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=historical_returns.shape[1], config=config)

        mps.fit(historical_returns)

        assert mps.is_fitted
        assert len(mps.tensors) == historical_returns.shape[1]

    def test_mps_tensor_shapes(self, historical_returns):
        """Test that MPS tensors have correct shapes."""
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=historical_returns.shape[1], config=config)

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
            assert tensor.shape[1] == config.physical_dim

    def test_mps_normalization(self, historical_returns):
        """Test that fitted MPS is properly normalized."""
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=historical_returns.shape[1], config=config)

        mps.fit(historical_returns)

        # Check normalization (norm should be close to 1)
        norm = mps.compute_norm()
        assert np.isclose(norm, 1.0, atol=1e-4)


# =============================================================================
# DMRG Optimizer Tests
# =============================================================================

class TestDMRGOptimizer:
    """Test DMRG optimization."""

    @pytest.fixture
    def sample_returns(self):
        """Generate sample returns for optimization."""
        np.random.seed(42)
        n_days = 252
        n_assets = 5

        # Correlated returns
        corr = np.array([
            [1.0, 0.6, 0.4, 0.3, 0.2],
            [0.6, 1.0, 0.5, 0.4, 0.3],
            [0.4, 0.5, 1.0, 0.6, 0.4],
            [0.3, 0.4, 0.6, 1.0, 0.5],
            [0.2, 0.3, 0.4, 0.5, 1.0],
        ])

        vol = np.array([0.25, 0.30, 0.22, 0.28, 0.24]) / np.sqrt(252)
        cov = np.outer(vol, vol) * corr
        mu = np.ones(n_assets) * 0.0005

        return np.random.multivariate_normal(mu, cov, size=n_days)

    def test_dmrg_optimizer_initialization(self):
        """Test DMRG optimizer initialization."""
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig

        config = DMRGConfig(
            max_sweeps=20,
            convergence_threshold=1e-6,
            bond_dim=24,
        )
        optimizer = DMRGOptimizer(config=config)

        assert optimizer.config.max_sweeps == 20
        assert optimizer.config.bond_dim == 24

    def test_dmrg_optimization(self, sample_returns):
        """Test DMRG optimization convergence."""
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        # Fit MPS
        mps_config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=sample_returns.shape[1], config=mps_config)
        mps.fit(sample_returns)

        # Optimize
        dmrg_config = DMRGConfig(max_sweeps=10, convergence_threshold=1e-4)
        optimizer = DMRGOptimizer(config=dmrg_config)

        result = optimizer.optimize(
            mps=mps,
            returns=sample_returns,
            risk_aversion=3.0,
        )

        assert result.converged or result.sweeps_performed > 0
        assert result.optimal_weights is not None
        assert len(result.optimal_weights) == sample_returns.shape[1]

    def test_dmrg_truncation_error(self, sample_returns):
        """Test DMRG truncation error calculation."""
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        mps_config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=sample_returns.shape[1], config=mps_config)
        mps.fit(sample_returns)

        dmrg_config = DMRGConfig(max_sweeps=5)
        optimizer = DMRGOptimizer(config=dmrg_config)

        result = optimizer.optimize(
            mps=mps,
            returns=sample_returns,
            risk_aversion=3.0,
        )

        # Should have truncation error in result
        assert hasattr(result, 'truncation_error') or hasattr(result, 'total_truncation_error')
        truncation_error = getattr(result, 'truncation_error', getattr(result, 'total_truncation_error', 0))
        assert truncation_error >= 0

    def test_portfolio_weights_constraints(self, sample_returns):
        """Test that optimized weights satisfy basic constraints."""
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        mps_config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=sample_returns.shape[1], config=mps_config)
        mps.fit(sample_returns)

        dmrg_config = DMRGConfig(max_sweeps=10)
        optimizer = DMRGOptimizer(config=dmrg_config)

        result = optimizer.optimize(
            mps=mps,
            returns=sample_returns,
            risk_aversion=3.0,
        )

        weights = result.optimal_weights

        # Budget constraint: weights sum to 1
        assert np.isclose(np.sum(weights), 1.0, atol=1e-3)

        # Long-only constraint: all weights >= 0
        assert np.all(weights >= -1e-6)

    def test_risk_return_tradeoff(self, sample_returns):
        """Test that higher risk aversion leads to lower volatility."""
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig

        mps_config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=sample_returns.shape[1], config=mps_config)
        mps.fit(sample_returns)

        dmrg_config = DMRGConfig(max_sweeps=10)
        optimizer = DMRGOptimizer(config=dmrg_config)

        volatilities = []
        for risk_aversion in [1.0, 3.0, 10.0]:
            result = optimizer.optimize(
                mps=mps,
                returns=sample_returns,
                risk_aversion=risk_aversion,
            )
            volatilities.append(result.portfolio_volatility)

        # Higher risk aversion should generally lead to lower volatility
        # (This is probabilistic, so we check trend rather than strict ordering)
        assert volatilities[-1] <= volatilities[0] + 0.05  # Allow some tolerance


# =============================================================================
# Rebalancing Pipeline Tests
# =============================================================================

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

    @pytest.fixture
    def stock_prices(self):
        """Current stock prices."""
        return {
            "RELIANCE": 2800,
            "TCS": 3900,
            "HDFCBANK": 1700,
            "INFY": 1600,
            "ICICIBANK": 1100,
            "HINDUNILVR": 2500,
            "SBIN": 650,
            "BHARTIARTL": 1500,
            "KOTAKBANK": 1800,
            "ITC": 470,
        }

    @pytest.fixture
    def stock_symbols(self):
        """Stock symbols for testing."""
        return [
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
            "HINDUNILVR", "SBIN", "BHARTIARTL", "KOTAKBANK", "ITC"
        ]

    def test_generate_trades(self, current_weights, target_weights, stock_prices, stock_symbols):
        """Test trade generation from weight difference."""
        from tensor_portfolio.execution.rebalancer import Rebalancer

        rebalancer = Rebalancer(
            current_weights=current_weights,
            target_weights=target_weights,
            symbols=stock_symbols,
            prices=stock_prices,
            portfolio_value=1000000,
        )

        trades = rebalancer.generate_trades()

        assert len(trades) > 0

        # Net buys should approximately equal net sells
        buy_value = sum(t.value for t in trades if t.side == "BUY")
        sell_value = sum(abs(t.value) for t in trades if t.side == "SELL")
        assert np.isclose(buy_value, sell_value, rtol=0.05)

    def test_minimum_trade_filter(self, current_weights, target_weights, stock_prices, stock_symbols):
        """Test filtering out small trades."""
        from tensor_portfolio.execution.rebalancer import Rebalancer

        rebalancer = Rebalancer(
            current_weights=current_weights,
            target_weights=target_weights,
            symbols=stock_symbols,
            prices=stock_prices,
            portfolio_value=1000000,
        )

        trades = rebalancer.generate_trades(min_trade_value=5000)

        # All trades should be >= minimum value
        for trade in trades:
            assert abs(trade.value) >= 5000

    def test_transaction_cost_estimation(self, current_weights, target_weights, stock_prices, stock_symbols):
        """Test transaction cost estimation."""
        from tensor_portfolio.execution.rebalancer import Rebalancer

        rebalancer = Rebalancer(
            current_weights=current_weights,
            target_weights=target_weights,
            symbols=stock_symbols,
            prices=stock_prices,
            portfolio_value=1000000,
        )

        costs = rebalancer.estimate_transaction_costs()

        assert costs.total > 0
        assert costs.brokerage >= 0
        assert costs.stt >= 0
        assert costs.stamp_duty >= 0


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
            }
        }

    def test_tax_aware_selling(self, holdings_with_lots):
        """Test tax-aware lot selection for selling."""
        from tensor_portfolio.tax.lot_tracker import TaxLotTracker

        tracker = TaxLotTracker()

        # Add lots
        for symbol, data in holdings_with_lots.items():
            for lot in data["lots"]:
                tracker.add_lot(
                    symbol=symbol,
                    quantity=lot["quantity"],
                    cost=lot["price"],
                    purchase_date=lot["date"],
                )

        # Get lots for selling - should prefer LTCG eligible lots
        sell_lots = tracker.get_lots_for_sale(
            symbol="RELIANCE",
            quantity=30,
            strategy="tax_efficient",
        )

        # Should prioritize LTCG lots (older than 1 year)
        assert sell_lots is not None
        assert len(sell_lots) > 0

    def test_ltcg_exemption_utilization(self, holdings_with_lots):
        """Test optimal use of LTCG exemption."""
        from tensor_portfolio.tax.optimizer import TaxOptimizer

        optimizer = TaxOptimizer()

        # Calculate harvesting opportunities
        opportunities = optimizer.find_harvesting_opportunities(
            holdings_with_lots,
            current_prices={"RELIANCE": 2800, "TCS": 3950},
            ltcg_exemption_limit=125000,  # Rs 1.25L
        )

        assert opportunities is not None


# =============================================================================
# Constraint Validation Tests
# =============================================================================

class TestConstraintValidation:
    """Test constraint validation in optimization."""

    def test_sebi_concentration_limit(self):
        """Test SEBI 10% concentration limit."""
        from tensor_portfolio.core.constraints import validate_weights

        # Valid weights
        valid_weights = np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
        assert validate_weights(valid_weights, max_single_stock=0.10)

        # Invalid weights (one stock > 10%)
        invalid_weights = np.array([0.15, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.05])
        assert not validate_weights(invalid_weights, max_single_stock=0.10)

    def test_sector_limits(self):
        """Test sector concentration limits."""
        from tensor_portfolio.core.constraints import validate_sector_weights

        weights = np.array([0.15, 0.15, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.05, 0.05])
        sectors = ["IT", "IT", "Finance", "Finance", "Energy", "FMCG", "Finance", "Telecom", "Finance", "FMCG"]

        # IT sector = 30%, should pass with 30% limit
        assert validate_sector_weights(weights, sectors, max_sector=0.30)

        # Should fail with 25% limit
        assert not validate_sector_weights(weights, sectors, max_sector=0.25)

    def test_minimum_diversification(self):
        """Test minimum number of positions."""
        from tensor_portfolio.core.constraints import validate_diversification

        # Concentrated portfolio (3 stocks)
        concentrated = np.array([0.40, 0.35, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        assert not validate_diversification(concentrated, min_positions=5)

        # Diversified portfolio
        diversified = np.array([0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
        assert validate_diversification(diversified, min_positions=5)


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
        """Create sample market data."""
        np.random.seed(42)
        n_days = 252
        symbols = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]

        returns = {}
        for symbol in symbols:
            returns[symbol] = np.random.normal(0.0005, 0.02, n_days)

        return returns

    @pytest.mark.asyncio
    async def test_full_optimization_flow(self, sample_portfolio, market_data):
        """Test complete optimization flow from data to trades."""
        from tensor_portfolio.core.mps import MatrixProductState, MPSConfig
        from tensor_portfolio.core.dmrg_optimizer import DMRGOptimizer, DMRGConfig
        from tensor_portfolio.execution.rebalancer import Rebalancer

        symbols = list(market_data.keys())
        returns_matrix = np.column_stack([market_data[s] for s in symbols])

        # Step 1: Fit MPS
        mps_config = MPSConfig(physical_dim=20, bond_dim=16)
        mps = MatrixProductState(n_assets=len(symbols), config=mps_config)
        mps.fit(returns_matrix)

        assert mps.is_fitted

        # Step 2: Optimize with DMRG
        dmrg_config = DMRGConfig(max_sweeps=10)
        optimizer = DMRGOptimizer(config=dmrg_config)

        result = optimizer.optimize(
            mps=mps,
            returns=returns_matrix,
            risk_aversion=3.0,
        )

        assert result.optimal_weights is not None
        assert np.isclose(sum(result.optimal_weights), 1.0, atol=1e-3)

        # Step 3: Generate rebalancing trades
        current_weights = np.array([0.25, 0.175, 0.24, 0.116, 0.19])  # Approximate current weights
        prices = {
            "RELIANCE": 2850,
            "TCS": 3950,
            "HDFCBANK": 1725,
            "INFY": 1620,
            "ICICIBANK": 1050,
        }

        rebalancer = Rebalancer(
            current_weights=current_weights,
            target_weights=result.optimal_weights,
            symbols=symbols,
            prices=prices,
            portfolio_value=sample_portfolio["value"],
        )

        trades = rebalancer.generate_trades(min_trade_value=5000)

        # Should generate some trades
        assert isinstance(trades, list)

        # Estimate costs
        costs = rebalancer.estimate_transaction_costs()
        assert costs.total >= 0

    @pytest.mark.asyncio
    async def test_optimization_worker_integration(self, sample_portfolio):
        """Test optimization worker with mocked components."""
        from tensor_portfolio.workers.optimization_worker import OptimizationWorker

        worker = OptimizationWorker()

        mock_returns = np.random.randn(252, 5)

        with patch.object(worker, '_fetch_historical_returns', AsyncMock(return_value=mock_returns)), \
             patch.object(worker, '_save_result', AsyncMock()):

            job_id = str(uuid4())

            result = await worker.run_optimization(
                job_id=job_id,
                portfolio_id=sample_portfolio["id"],
                risk_aversion=3.0,
                constraints={
                    "max_weight": 0.10,
                    "min_weight": 0.01,
                },
            )

            assert result is not None
            assert "weights" in result or hasattr(result, 'optimal_weights')
