"""
Adding a holding has to reach the database.

The endpoint returned 201 Created and saved nothing: it took no db session,
validated the symbol against a 30-entry dict hardcoded in the route module,
and wrote the lot into a module-level `_tax_lot_trackers` dict with
`security_id=uuid4()  # Would look up from securities table`. The rows died
with the worker process and no other endpoint could ever see them.
"""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from vriddhi.api.dependencies import get_db
from vriddhi.api.main import app
from vriddhi.api.routes.auth import get_current_user
from vriddhi.data.models import Holding, Security, SecurityType, TaxLot


@pytest.fixture
async def security(test_db_session):
    row = Security(
        id=uuid4(),
        symbol="TESTCO",
        name="Test Company Ltd",
        security_type=SecurityType.EQUITY,
    )
    test_db_session.add(row)
    await test_db_session.commit()
    return row.id


@pytest.fixture
def client(test_db_session, test_user):
    async def _db():
        try:
            yield test_db_session
            await test_db_session.commit()
        except Exception:
            await test_db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": str(test_user.id),
        "email": test_user.email,
        "name": test_user.full_name,
        "is_verified": True,
    }
    transport = ASGITransport(app=app)
    yield AsyncClient(transport=transport, base_url="http://test")
    app.dependency_overrides.clear()


def body(**overrides):
    return {
        "symbol": "TESTCO",
        "quantity": 25,
        "purchase_price": 3450.50,
        "purchase_date": str(date.today() - timedelta(days=100)),
        "exchange": "NSE",
        **overrides,
    }


@pytest.mark.asyncio
async def test_holding_and_tax_lot_are_written(client, test_db_session, test_portfolio, security):
    async with client as http:
        response = await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add", json=body()
        )

    assert response.status_code == 201

    holding = (
        await test_db_session.execute(
            select(Holding).where(
                Holding.portfolio_id == test_portfolio.id, Holding.security_id == security
            )
        )
    ).scalar_one()
    assert holding.quantity == Decimal("25")

    lot = (
        await test_db_session.execute(
            select(TaxLot).where(TaxLot.portfolio_id == test_portfolio.id)
        )
    ).scalar_one()
    assert lot.security_id == security, "the lot must point at the real security row"
    assert lot.remaining_quantity == Decimal("25")
    assert lot.purchase_price == Decimal("3450.50")


@pytest.mark.asyncio
async def test_charges_are_included_in_the_cost_basis(client, test_portfolio, security):
    async with client as http:
        response = await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add", json=body()
        )

    data = response.json()
    trade_value = Decimal(data["trade_value"])
    assert trade_value == Decimal("25") * Decimal("3450.50")
    # Brokerage, STT and stamp duty are what make the cost basis exceed the
    # trade value; without them the capital gain on sale is overstated.
    assert Decimal(data["total_charges"]) > 0
    assert Decimal(data["cost_basis"]) == trade_value + Decimal(data["total_charges"])


@pytest.mark.asyncio
async def test_buying_the_same_security_twice_averages_the_holding(
    client, test_db_session, test_portfolio, security
):
    async with client as http:
        await http.post(f"/api/v1/portfolio/{test_portfolio.id}/holdings/add", json=body())
        await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add",
            json=body(quantity=25, purchase_price=4000.00),
        )

    holdings = (
        (
            await test_db_session.execute(
                select(Holding).where(Holding.portfolio_id == test_portfolio.id)
            )
        )
        .scalars()
        .all()
    )
    assert len(holdings) == 1, "a second purchase must not create a second holding row"
    assert holdings[0].quantity == Decimal("50")

    lots = (
        (
            await test_db_session.execute(
                select(TaxLot).where(TaxLot.portfolio_id == test_portfolio.id)
            )
        )
        .scalars()
        .all()
    )
    assert len(lots) == 2, "each purchase is its own tax lot, for FIFO"
    assert Decimal("3450") < holdings[0].average_cost < Decimal("4010")


@pytest.mark.asyncio
async def test_unknown_symbol_is_rejected(client, test_portfolio):
    async with client as http:
        response = await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add",
            json=body(symbol="NOTLISTED"),
        )

    assert response.status_code == 400
    assert "NOTLISTED" in response.json()["detail"]


@pytest.mark.asyncio
async def test_another_users_portfolio_is_refused(client, test_db_session, security):
    from vriddhi.data.models import Portfolio, User

    stranger = User(
        id=uuid4(), email="stranger@example.com", hashed_password="x", full_name="Stranger"
    )
    theirs = Portfolio(id=uuid4(), user_id=stranger.id, name="Theirs", is_active=True)
    test_db_session.add_all([stranger, theirs])
    await test_db_session.commit()

    async with client as http:
        response = await http.post(f"/api/v1/portfolio/{theirs.id}/holdings/add", json=body())

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_a_future_purchase_date_is_refused(client, test_portfolio, security):
    async with client as http:
        response = await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add",
            json=body(purchase_date=str(date.today() + timedelta(days=1))),
        )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_search_offers_only_symbols_that_can_be_added(
    client, test_db_session, test_portfolio, security
):
    """Search and add read one source: anything search offers, add accepts."""
    test_db_session.add(
        Security(id=uuid4(), symbol="NIFTYIDX", name="Test Index", security_type=SecurityType.INDEX)
    )
    await test_db_session.commit()

    async with client as http:
        found = await http.get("/api/v1/portfolio/securities/search", params={"query": "test"})
        assert found.status_code == 200
        symbols = [s["symbol"] for s in found.json()]
        # The index is not holdable, so it is not offered.
        assert symbols == ["TESTCO"]
        assert found.json()[0]["name"] == "Test Company Ltd"

        added = await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add", json=body(symbol=symbols[0])
        )
        assert added.status_code == 201


@pytest.mark.asyncio
async def test_search_does_not_offer_symbols_missing_from_the_securities_table(client):
    # INFY used to come from a hardcoded dict, then fail on add with "Unknown symbol".
    async with client as http:
        found = await http.get("/api/v1/portfolio/securities/search", params={"query": "INFY"})
    assert found.status_code == 200
    assert found.json() == []


@pytest.mark.asyncio
async def test_security_lookup_reads_the_securities_table(client, security):
    async with client as http:
        known = await http.get("/api/v1/portfolio/securities/testco")
        unknown = await http.get("/api/v1/portfolio/securities/INFY")
    assert known.status_code == 200
    assert known.json()["symbol"] == "TESTCO"
    assert known.json()["exchange"] == "NSE"
    assert unknown.status_code == 404


@pytest.mark.asyncio
async def test_holdings_report_holding_period_and_ltcg(client, test_portfolio, security):
    """Holdings used to omit both fields, so every holding showed as STCG."""
    old = date.today() - timedelta(days=800)
    async with client as http:
        await http.post(
            f"/api/v1/portfolio/{test_portfolio.id}/holdings/add",
            json=body(purchase_date=str(old)),
        )
        long_term = (await http.get(f"/api/v1/portfolio/{test_portfolio.id}/holdings")).json()
        assert long_term[0]["holding_days"] == 800
        assert long_term[0]["is_ltcg"] is True

        # A recent lot of the same security means part of it would be short-term.
        await http.post(f"/api/v1/portfolio/{test_portfolio.id}/holdings/add", json=body())
        mixed = (await http.get(f"/api/v1/portfolio/{test_portfolio.id}/holdings")).json()
    assert mixed[0]["holding_days"] == 800
    assert mixed[0]["is_ltcg"] is False
