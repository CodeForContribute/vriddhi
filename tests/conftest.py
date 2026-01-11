"""
Pytest configuration and fixtures for Tensor Portfolio tests.
"""

import asyncio
from datetime import date, timedelta
from decimal import Decimal
from typing import AsyncGenerator, Generator
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from tensor_portfolio.api.main import app
from tensor_portfolio.config import Settings, settings
from tensor_portfolio.data.models import Base


# Event loop fixture for async tests
@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Test settings
@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Get test settings with overrides."""
    return Settings(
        environment="development",
        debug=True,
        log_level="DEBUG",
    )


# Synchronous test client
@pytest.fixture(scope="module")
def client() -> Generator[TestClient, None, None]:
    """Create a test client for the FastAPI app."""
    with TestClient(app) as c:
        yield c


# Async test client
@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Create an async test client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


# Sample price data
@pytest.fixture
def sample_prices() -> pd.DataFrame:
    """Generate sample price data for testing."""
    dates = pd.date_range(start="2023-01-01", end="2023-12-31", freq="B")

    np.random.seed(42)

    # Generate random walk prices
    n = len(dates)
    returns = np.random.normal(0.0005, 0.02, n)
    prices = 100 * np.exp(np.cumsum(returns))

    # Add some volatility clustering
    volatility = 0.02 + 0.01 * np.abs(np.sin(np.arange(n) / 20))
    prices = prices * (1 + np.random.normal(0, volatility))

    df = pd.DataFrame({
        "date": dates,
        "open": prices * (1 + np.random.uniform(-0.01, 0.01, n)),
        "high": prices * (1 + np.random.uniform(0, 0.02, n)),
        "low": prices * (1 + np.random.uniform(-0.02, 0, n)),
        "close": prices,
        "volume": np.random.randint(100000, 10000000, n),
        "adj_close": prices,
    })

    # Ensure OHLC integrity
    df["high"] = df[["open", "high", "low", "close"]].max(axis=1)
    df["low"] = df[["open", "high", "low", "close"]].min(axis=1)

    df = df.set_index("date")
    return df


@pytest.fixture
def sample_returns() -> np.ndarray:
    """Generate sample return data for testing."""
    np.random.seed(42)
    return np.random.normal(0.0005, 0.02, 252)


@pytest.fixture
def sample_multi_asset_returns() -> dict[str, np.ndarray]:
    """Generate correlated multi-asset returns for testing."""
    np.random.seed(42)
    n_days = 252
    n_assets = 5

    # Correlation matrix
    corr = np.array([
        [1.0, 0.6, 0.4, 0.3, 0.2],
        [0.6, 1.0, 0.5, 0.4, 0.3],
        [0.4, 0.5, 1.0, 0.6, 0.4],
        [0.3, 0.4, 0.6, 1.0, 0.5],
        [0.2, 0.3, 0.4, 0.5, 1.0],
    ])

    # Cholesky decomposition for correlated samples
    L = np.linalg.cholesky(corr)

    # Generate uncorrelated returns
    uncorr = np.random.normal(0.0005, 0.02, (n_days, n_assets))

    # Apply correlation structure
    corr_returns = uncorr @ L.T

    symbols = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"]
    return {sym: corr_returns[:, i] for i, sym in enumerate(symbols)}


# Tax lot fixtures
@pytest.fixture
def sample_tax_lots() -> list[dict]:
    """Generate sample tax lots for testing."""
    return [
        {
            "id": str(uuid4()),
            "security_id": str(uuid4()),
            "symbol": "RELIANCE",
            "purchase_date": date(2022, 6, 15),
            "quantity": Decimal("100"),
            "cost_per_unit": Decimal("2500.00"),
            "cost_basis": Decimal("250025.00"),  # Including charges
        },
        {
            "id": str(uuid4()),
            "security_id": str(uuid4()),
            "symbol": "RELIANCE",
            "purchase_date": date(2023, 3, 20),
            "quantity": Decimal("50"),
            "cost_per_unit": Decimal("2400.00"),
            "cost_basis": Decimal("120015.00"),
        },
        {
            "id": str(uuid4()),
            "security_id": str(uuid4()),
            "symbol": "TCS",
            "purchase_date": date(2017, 12, 10),  # Before grandfathering
            "quantity": Decimal("25"),
            "cost_per_unit": Decimal("2800.00"),
            "cost_basis": Decimal("70010.00"),
            "fmv_grandfathering": Decimal("3100.00"),
        },
        {
            "id": str(uuid4()),
            "security_id": str(uuid4()),
            "symbol": "INFY",
            "purchase_date": date.today() - timedelta(days=300),  # 10 months ago
            "quantity": Decimal("75"),
            "cost_per_unit": Decimal("1600.00"),
            "cost_basis": Decimal("120012.00"),
        },
    ]


# Portfolio fixtures
@pytest.fixture
def sample_portfolio() -> dict:
    """Generate sample portfolio for testing."""
    return {
        "id": str(uuid4()),
        "name": "Test Portfolio",
        "risk_tolerance": "moderate",
        "constraints": {
            "max_single_stock": 0.10,
            "max_sector": 0.30,
            "min_stocks": 10,
        },
    }


@pytest.fixture
def sample_holdings() -> list[dict]:
    """Generate sample holdings for testing."""
    return [
        {
            "symbol": "RELIANCE",
            "quantity": Decimal("150"),
            "average_cost": Decimal("2466.67"),
            "current_weight": Decimal("0.15"),
        },
        {
            "symbol": "TCS",
            "quantity": Decimal("25"),
            "average_cost": Decimal("2800.00"),
            "current_weight": Decimal("0.08"),
        },
        {
            "symbol": "HDFCBANK",
            "quantity": Decimal("100"),
            "average_cost": Decimal("1600.00"),
            "current_weight": Decimal("0.12"),
        },
        {
            "symbol": "INFY",
            "quantity": Decimal("75"),
            "average_cost": Decimal("1600.00"),
            "current_weight": Decimal("0.10"),
        },
        {
            "symbol": "ICICIBANK",
            "quantity": Decimal("200"),
            "average_cost": Decimal("950.00"),
            "current_weight": Decimal("0.15"),
        },
    ]


# Tensor network fixtures
@pytest.fixture
def sample_mps_tensors() -> list[np.ndarray]:
    """Generate sample MPS tensors for testing."""
    np.random.seed(42)

    num_assets = 5
    physical_dim = 20
    bond_dim = 8

    tensors = []
    for i in range(num_assets):
        if i == 0:
            # First tensor: (1, d, chi)
            tensor = np.random.randn(1, physical_dim, bond_dim)
        elif i == num_assets - 1:
            # Last tensor: (chi, d, 1)
            tensor = np.random.randn(bond_dim, physical_dim, 1)
        else:
            # Middle tensors: (chi, d, chi)
            tensor = np.random.randn(bond_dim, physical_dim, bond_dim)

        # Normalize
        tensor = tensor / np.linalg.norm(tensor)
        tensors.append(tensor)

    return tensors


# Regime detection fixtures
@pytest.fixture
def sample_regime_features() -> pd.DataFrame:
    """Generate sample regime features for testing."""
    dates = pd.date_range(start="2023-01-01", end="2023-12-31", freq="B")
    n = len(dates)

    np.random.seed(42)

    return pd.DataFrame({
        "date": dates,
        "nifty_volatility_20d": np.abs(np.random.normal(0.15, 0.05, n)),
        "india_vix": np.abs(np.random.normal(15, 5, n)),
        "fii_flow_5d_normalized": np.random.normal(0, 1, n),
        "dii_flow_5d_normalized": np.random.normal(0, 1, n),
        "advance_decline_ratio": np.abs(np.random.normal(1.2, 0.3, n)),
        "sector_dispersion": np.abs(np.random.normal(0.02, 0.01, n)),
        "nifty_sp500_correlation_20d": np.random.uniform(0.3, 0.8, n),
        "inr_usd_volatility": np.abs(np.random.normal(0.005, 0.002, n)),
        "crude_change_5d": np.random.normal(0, 0.05, n),
    }).set_index("date")


# Authenticated user fixture
@pytest.fixture
def auth_headers() -> dict[str, str]:
    """Get authentication headers for protected endpoints."""
    # In real tests, this would generate a valid JWT
    return {
        "Authorization": "Bearer test-token",
    }


# Helper functions
def assert_prices_valid(prices: pd.DataFrame) -> None:
    """Assert that price data is valid."""
    assert not prices.empty
    assert "close" in prices.columns
    assert prices["close"].notna().all()
    assert (prices["high"] >= prices["low"]).all()
    assert (prices["high"] >= prices["close"]).all()
    assert (prices["low"] <= prices["close"]).all()


def assert_returns_valid(returns: np.ndarray) -> None:
    """Assert that return data is valid."""
    assert len(returns) > 0
    assert np.all(np.isfinite(returns))
    assert np.abs(returns).max() < 1.0  # No daily returns > 100%
