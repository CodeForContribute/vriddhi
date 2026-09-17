"""
Pytest configuration and fixtures for Vriddhi tests.

Provides fixtures for:
- Test database setup (async SQLite in-memory)
- Authenticated test clients
- Sample data for portfolios, holdings, tax lots
- Mock broker adapters
"""

import asyncio
from collections.abc import AsyncGenerator, Generator
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
from jose import jwt
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import StaticPool

from vriddhi.api.main import app
from vriddhi.config import Settings
from vriddhi.data.models import (
    Base,
    Exchange,
    Holding,
    Portfolio,
    Price,
    Security,
    SecurityType,
    TaxLot,
    User,
)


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

    df = pd.DataFrame(
        {
            "date": dates,
            "open": prices * (1 + np.random.uniform(-0.01, 0.01, n)),
            "high": prices * (1 + np.random.uniform(0, 0.02, n)),
            "low": prices * (1 + np.random.uniform(-0.02, 0, n)),
            "close": prices,
            "volume": np.random.randint(100000, 10000000, n),
            "adj_close": prices,
        }
    )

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
    corr = np.array(
        [
            [1.0, 0.6, 0.4, 0.3, 0.2],
            [0.6, 1.0, 0.5, 0.4, 0.3],
            [0.4, 0.5, 1.0, 0.6, 0.4],
            [0.3, 0.4, 0.6, 1.0, 0.5],
            [0.2, 0.3, 0.4, 0.5, 1.0],
        ]
    )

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

    return pd.DataFrame(
        {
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
        }
    ).set_index("date")


# =============================================================================
# Integration Test Database Fixtures
# =============================================================================

# Test database URL - uses aiosqlite for async SQLite in-memory
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


# The models use Postgres JSONB columns; let SQLite create them as plain JSON
# so Base.metadata.create_all works for the in-memory test database.
@compiles(JSONB, "sqlite")
def _compile_jsonb_for_sqlite(type_, compiler, **kw):
    return "JSON"


# JWT settings for test tokens
TEST_JWT_SECRET = "test-secret-key-for-testing-only-do-not-use-in-production"
TEST_JWT_ALGORITHM = "HS256"


@pytest_asyncio.fixture(scope="function")
async def test_db_engine():
    """Create an async test database engine with in-memory SQLite."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Drop all tables after test
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_db_session(test_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session_factory = async_sessionmaker(
        test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with async_session_factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture(scope="function")
async def test_user(test_db_session: AsyncSession) -> User:
    """Create a test user in the database."""
    user = User(
        id=uuid4(),
        email="testuser@example.com",
        hashed_password="$2b$12$hashedpasswordfortestingonly",
        full_name="Test User",
        is_active=True,
        is_verified=True,
        tax_slab="30%",
    )
    test_db_session.add(user)
    await test_db_session.commit()
    await test_db_session.refresh(user)
    return user


@pytest_asyncio.fixture(scope="function")
async def test_securities(test_db_session: AsyncSession) -> list[Security]:
    """Create test securities in the database."""
    securities = [
        Security(
            id=uuid4(),
            symbol="RELIANCE",
            name="Reliance Industries Ltd",
            isin="INE002A01018",
            exchange=Exchange.NSE,
            security_type=SecurityType.EQUITY,
            sector="Energy",
            industry="Oil & Gas - Refining & Marketing",
            market_cap=Decimal("18000000000000"),
            is_nifty50=True,
            is_active=True,
        ),
        Security(
            id=uuid4(),
            symbol="TCS",
            name="Tata Consultancy Services Ltd",
            isin="INE467B01029",
            exchange=Exchange.NSE,
            security_type=SecurityType.EQUITY,
            sector="Information Technology",
            industry="IT Services & Consulting",
            market_cap=Decimal("14000000000000"),
            is_nifty50=True,
            is_active=True,
        ),
        Security(
            id=uuid4(),
            symbol="HDFCBANK",
            name="HDFC Bank Ltd",
            isin="INE040A01034",
            exchange=Exchange.NSE,
            security_type=SecurityType.EQUITY,
            sector="Financials",
            industry="Private Sector Bank",
            market_cap=Decimal("12000000000000"),
            is_nifty50=True,
            is_active=True,
        ),
        Security(
            id=uuid4(),
            symbol="INFY",
            name="Infosys Ltd",
            isin="INE009A01021",
            exchange=Exchange.NSE,
            security_type=SecurityType.EQUITY,
            sector="Information Technology",
            industry="IT Services & Consulting",
            market_cap=Decimal("6000000000000"),
            is_nifty50=True,
            is_active=True,
        ),
        Security(
            id=uuid4(),
            symbol="ICICIBANK",
            name="ICICI Bank Ltd",
            isin="INE090A01021",
            exchange=Exchange.NSE,
            security_type=SecurityType.EQUITY,
            sector="Financials",
            industry="Private Sector Bank",
            market_cap=Decimal("7000000000000"),
            is_nifty50=True,
            is_active=True,
        ),
    ]

    for security in securities:
        test_db_session.add(security)

    await test_db_session.commit()

    for security in securities:
        await test_db_session.refresh(security)

    return securities


@pytest_asyncio.fixture(scope="function")
async def test_portfolio(test_db_session: AsyncSession, test_user: User) -> Portfolio:
    """Create a test portfolio in the database."""
    portfolio = Portfolio(
        id=uuid4(),
        user_id=test_user.id,
        name="Test Investment Portfolio",
        description="Portfolio for integration testing",
        is_active=True,
    )
    test_db_session.add(portfolio)
    await test_db_session.commit()
    await test_db_session.refresh(portfolio)
    return portfolio


@pytest_asyncio.fixture(scope="function")
async def test_holdings(
    test_db_session: AsyncSession,
    test_portfolio: Portfolio,
    test_securities: list[Security],
) -> list[Holding]:
    """Create test holdings in the database."""
    holdings_data = [
        {"quantity": Decimal("100"), "average_cost": Decimal("2500.00")},
        {"quantity": Decimal("50"), "average_cost": Decimal("3500.00")},
        {"quantity": Decimal("150"), "average_cost": Decimal("1600.00")},
        {"quantity": Decimal("75"), "average_cost": Decimal("1550.00")},
        {"quantity": Decimal("200"), "average_cost": Decimal("950.00")},
    ]

    holdings = []
    for security, data in zip(test_securities, holdings_data, strict=False):
        holding = Holding(
            id=uuid4(),
            portfolio_id=test_portfolio.id,
            security_id=security.id,
            quantity=data["quantity"],
            average_cost=data["average_cost"],
        )
        test_db_session.add(holding)
        holdings.append(holding)

    await test_db_session.commit()

    for holding in holdings:
        await test_db_session.refresh(holding)

    return holdings


@pytest_asyncio.fixture(scope="function")
async def test_prices(
    test_db_session: AsyncSession,
    test_securities: list[Security],
) -> list[Price]:
    """Create test price records in the database."""
    prices = []
    today = date.today()

    price_data = {
        "RELIANCE": Decimal("2850.50"),
        "TCS": Decimal("3950.25"),
        "HDFCBANK": Decimal("1725.00"),
        "INFY": Decimal("1620.75"),
        "ICICIBANK": Decimal("1050.50"),
    }

    for security in test_securities:
        price = Price(
            id=uuid4(),
            security_id=security.id,
            date=today,
            open=price_data[security.symbol] * Decimal("0.99"),
            high=price_data[security.symbol] * Decimal("1.02"),
            low=price_data[security.symbol] * Decimal("0.98"),
            close=price_data[security.symbol],
            adj_close=price_data[security.symbol],
            volume=1000000,
        )
        test_db_session.add(price)
        prices.append(price)

    await test_db_session.commit()

    for price in prices:
        await test_db_session.refresh(price)

    return prices


@pytest_asyncio.fixture(scope="function")
async def test_tax_lots_db(
    test_db_session: AsyncSession,
    test_holdings: list[Holding],
    test_securities: list[Security],
) -> list[TaxLot]:
    """Create test tax lots in the database."""
    tax_lots = []
    today = date.today()

    # RELIANCE - two lots (LTCG and STCG)
    reliance = next(s for s in test_securities if s.symbol == "RELIANCE")
    reliance_holding = next(h for h in test_holdings if h.security_id == reliance.id)

    tax_lots.append(
        TaxLot(
            id=uuid4(),
            portfolio_id=reliance_holding.portfolio_id,
            security_id=reliance.id,
            purchase_date=today - timedelta(days=400),  # LTCG eligible
            purchase_price=Decimal("2400.00"),
            quantity=Decimal("70"),
            cost_per_unit=Decimal("2400.00"),
            cost_basis=Decimal("168000.00"),
            remaining_quantity=Decimal("70"),
        )
    )

    tax_lots.append(
        TaxLot(
            id=uuid4(),
            portfolio_id=reliance_holding.portfolio_id,
            security_id=reliance.id,
            purchase_date=today - timedelta(days=180),  # STCG
            purchase_price=Decimal("2700.00"),
            quantity=Decimal("30"),
            cost_per_unit=Decimal("2700.00"),
            cost_basis=Decimal("81000.00"),
            remaining_quantity=Decimal("30"),
        )
    )

    # TCS - grandfathering lot
    tcs = next(s for s in test_securities if s.symbol == "TCS")
    tcs_holding = next(h for h in test_holdings if h.security_id == tcs.id)

    tax_lots.append(
        TaxLot(
            id=uuid4(),
            portfolio_id=tcs_holding.portfolio_id,
            security_id=tcs.id,
            purchase_date=date(2017, 12, 1),  # Before grandfathering cutoff
            purchase_price=Decimal("2800.00"),
            quantity=Decimal("50"),
            cost_per_unit=Decimal("2800.00"),
            cost_basis=Decimal("140000.00"),
            remaining_quantity=Decimal("50"),
            fmv_grandfathering=Decimal("3100.00"),  # Grandfathering FMV
        )
    )

    for lot in tax_lots:
        test_db_session.add(lot)

    await test_db_session.commit()

    for lot in tax_lots:
        await test_db_session.refresh(lot)

    return tax_lots


def create_test_token(user_id: str, email: str, expires_delta: timedelta = None) -> str:
    """Create a test JWT token."""
    if expires_delta is None:
        expires_delta = timedelta(hours=1)

    expire = datetime.utcnow() + expires_delta
    to_encode = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(to_encode, TEST_JWT_SECRET, algorithm=TEST_JWT_ALGORITHM)


# Authenticated user fixture (updated)
@pytest.fixture
def auth_headers() -> dict[str, str]:
    """Get authentication headers for protected endpoints."""
    # Generate a valid test JWT
    token = create_test_token(
        user_id=str(uuid4()),
        email="testuser@example.com",
    )
    return {
        "Authorization": f"Bearer {token}",
    }


@pytest_asyncio.fixture(scope="function")
async def authenticated_headers(test_user: User) -> dict[str, str]:
    """Get authentication headers for a specific test user."""
    token = create_test_token(
        user_id=str(test_user.id),
        email=test_user.email,
    )
    return {
        "Authorization": f"Bearer {token}",
    }


# =============================================================================
# Mock Fixtures for External Services
# =============================================================================


@pytest.fixture
def mock_redis():
    """Create a mock Redis client."""
    redis_mock = AsyncMock()
    redis_mock.ping = AsyncMock(return_value=True)
    redis_mock.get = AsyncMock(return_value=None)
    redis_mock.set = AsyncMock(return_value=True)
    redis_mock.delete = AsyncMock(return_value=1)
    redis_mock.zadd = AsyncMock(return_value=1)
    redis_mock.zcard = AsyncMock(return_value=0)
    redis_mock.zremrangebyscore = AsyncMock(return_value=0)
    redis_mock.zrange = AsyncMock(return_value=[])
    redis_mock.expire = AsyncMock(return_value=True)
    redis_mock.pipeline = MagicMock(
        return_value=AsyncMock(execute=AsyncMock(return_value=[0, 0, 1, True]))
    )
    return redis_mock


@pytest.fixture
def mock_broker_adapter():
    """Create a mock broker adapter."""
    from vriddhi.execution.brokers.base import Holding as BrokerHolding
    from vriddhi.execution.brokers.base import MarketQuote, OrderResponse, OrderStatus

    adapter = MagicMock()
    adapter.get_holdings = AsyncMock(
        return_value=[
            BrokerHolding(
                symbol="RELIANCE",
                exchange="NSE",
                isin="INE002A01018",
                quantity=100,
                average_price=2500.0,
                last_price=2850.0,
                pnl=35000.0,
                pnl_percentage=14.0,
                product="CNC",
            ),
        ]
    )
    adapter.get_quote = AsyncMock(
        return_value=MarketQuote(
            symbol="RELIANCE",
            exchange="NSE",
            last_price=2850.0,
            bid_price=2849.0,
            ask_price=2851.0,
            open=2800.0,
            high=2860.0,
            low=2790.0,
            close=2830.0,
            volume=1000000,
            timestamp=datetime.now(),
        )
    )
    adapter.place_order = AsyncMock(
        return_value=OrderResponse(
            order_id="TEST123",
            status=OrderStatus.COMPLETE,
            message="Order executed successfully",
            filled_quantity=100,
            average_price=2850.0,
        )
    )
    return adapter


# =============================================================================
# Sample CSV/Import Data Fixtures
# =============================================================================


@pytest.fixture
def sample_zerodha_csv() -> str:
    """Sample Zerodha holdings CSV content."""
    return """Instrument,Qty.,Avg. cost,LTP,Cur. val,P&L,Net chg.,Day chg.
RELIANCE,100,2500.00,2850.50,285050.00,35050.00,14.02%,1.5%
TCS,50,3500.00,3950.25,197512.50,22512.50,12.86%,0.8%
HDFCBANK,150,1600.00,1725.00,258750.00,18750.00,7.81%,-0.3%
"""


@pytest.fixture
def sample_groww_csv() -> str:
    """Sample Groww holdings CSV content."""
    return """Stock Symbol,Company Name,Quantity,Avg Price,Current Price,Current Value,Total Gain/Loss,Gain/Loss %
RELIANCE,Reliance Industries Ltd,100,2500.00,2850.50,285050.00,35050.00,14.02%
TCS,Tata Consultancy Services,50,3500.00,3950.25,197512.50,22512.50,12.86%
INFY,Infosys Ltd,75,1550.00,1620.75,121556.25,7056.25,6.17%
"""


@pytest.fixture
def sample_hdfc_csv() -> str:
    """Sample HDFC Securities holdings CSV content."""
    return """Scrip Name,ISIN,Quantity,Avg Cost,Current Market Price,Current Value,Profit/Loss
Reliance Industries Ltd,INE002A01018,100,2500.00,2850.50,285050.00,35050.00
TCS Ltd,INE467B01029,50,3500.00,3950.25,197512.50,22512.50
HDFC Bank Ltd,INE040A01034,150,1600.00,1725.00,258750.00,18750.00
"""


@pytest.fixture
def sample_generic_csv() -> str:
    """Sample generic holdings CSV content."""
    return """symbol,quantity,average_price,current_price
RELIANCE,100,2500.00,2850.50
TCS,50,3500.00,3950.25
HDFCBANK,150,1600.00,1725.00
INFY,75,1550.00,1620.75
ICICIBANK,200,950.00,1050.50
"""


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
