"""
Broker holdings sync: equities and mutual funds into a portfolio.

Uses a stub adapter rather than a live broker, so the mapping rules are pinned
without needing Kite credentials: ISIN-first matching, correct security types,
fractional mutual fund units, idempotent re-runs, and no invented tax lots.
"""

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from vriddhi.data.models import Holding, Security, SecurityType
from vriddhi.execution.brokers.base import Exchange
from vriddhi.execution.brokers.base import Holding as BrokerHolding
from vriddhi.execution.brokers.base import MutualFundHolding
from vriddhi.services.broker_sync import sync_broker_portfolio


def equity(symbol: str, isin: str, quantity: int, average_price: str) -> BrokerHolding:
    avg = Decimal(average_price)
    last = avg * Decimal("1.1")
    return BrokerHolding(
        symbol=symbol,
        isin=isin,
        exchange=Exchange.NSE,
        quantity=quantity,
        average_price=avg,
        last_price=last,
        pnl=(last - avg) * quantity,
        pnl_percent=Decimal("10"),
        day_change=Decimal("0"),
        day_change_percent=Decimal("0"),
        invested_value=avg * quantity,
        current_value=last * quantity,
    )


def fund(isin: str, name: str, units: str, nav: str) -> MutualFundHolding:
    return MutualFundHolding(
        isin=isin,
        scheme_name=name,
        quantity=Decimal(units),
        average_price=Decimal(nav),
        last_price=Decimal(nav) * Decimal("1.2"),
        pnl=Decimal("100"),
        folio="12345/67",
    )


class StubAdapter:
    """Stands in for a broker adapter; returns whatever it was handed."""

    def __init__(self, equities=None, funds=None):
        self._equities = equities or []
        self._funds = funds or []

    async def get_holdings(self):
        return self._equities

    async def get_mutual_fund_holdings(self):
        return self._funds


async def holdings_of(db, portfolio):
    result = await db.execute(
        select(Holding, Security)
        .join(Security, Security.id == Holding.security_id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    return {security.symbol: (holding, security) for holding, security in result.all()}


@pytest.mark.asyncio
async def test_syncs_equities_and_mutual_funds(test_db_session, test_portfolio):
    adapter = StubAdapter(
        equities=[equity("RELIANCE", "INE002A01018", 50, "1150")],
        funds=[fund("INF846K01EW2", "Axis Bluechip Fund - Direct Growth", "104.5", "28.90")],
    )

    result = await sync_broker_portfolio(test_db_session, test_portfolio, adapter)
    await test_db_session.commit()

    assert result.equities_synced == 1
    assert result.mutual_funds_synced == 1
    assert result.securities_created == 2

    rows = await holdings_of(test_db_session, test_portfolio)
    equity_holding, equity_security = rows["RELIANCE"]
    assert equity_security.security_type == SecurityType.EQUITY
    assert equity_security.isin == "INE002A01018"
    assert equity_holding.quantity == 50
    assert equity_holding.total_cost_basis == Decimal("57500")

    fund_holding, fund_security = rows["INF846K01EW2"]
    assert fund_security.security_type == SecurityType.MUTUAL_FUND
    assert fund_security.name == "Axis Bluechip Fund - Direct Growth"
    # Mutual fund units are fractional and must survive the round trip.
    assert fund_holding.quantity == Decimal("104.5")


@pytest.mark.asyncio
async def test_second_sync_updates_instead_of_duplicating(test_db_session, test_portfolio):
    first = StubAdapter(equities=[equity("TCS", "INE467B01029", 20, "3400")])
    await sync_broker_portfolio(test_db_session, test_portfolio, first)
    await test_db_session.commit()

    # The user bought more between syncs.
    second = StubAdapter(equities=[equity("TCS", "INE467B01029", 35, "3500")])
    result = await sync_broker_portfolio(test_db_session, test_portfolio, second)
    await test_db_session.commit()

    assert result.securities_created == 0
    rows = await holdings_of(test_db_session, test_portfolio)
    assert len(rows) == 1
    holding, _ = rows["TCS"]
    assert holding.quantity == 35
    assert holding.average_cost == Decimal("3500")


@pytest.mark.asyncio
async def test_matches_existing_security_by_isin_not_symbol(test_db_session, test_portfolio):
    # Same instrument already known under its BSE symbol.
    existing = Security(
        id=uuid4(),
        symbol="500325",
        isin="INE002A01018",
        name="Reliance Industries",
        security_type=SecurityType.EQUITY,
    )
    test_db_session.add(existing)
    await test_db_session.commit()

    adapter = StubAdapter(equities=[equity("RELIANCE", "INE002A01018", 10, "1200")])
    result = await sync_broker_portfolio(test_db_session, test_portfolio, adapter)
    await test_db_session.commit()

    assert result.securities_created == 0, "ISIN match should reuse the existing security"
    rows = await holdings_of(test_db_session, test_portfolio)
    assert set(rows) == {"500325"}


@pytest.mark.asyncio
async def test_missing_holdings_are_reported_and_only_removed_on_request(
    test_db_session, test_portfolio
):
    await sync_broker_portfolio(
        test_db_session,
        test_portfolio,
        StubAdapter(equities=[equity("ITC", "INE154A01025", 300, "215")]),
    )
    await test_db_session.commit()

    # The position is gone at the broker; by default we keep and report it,
    # because the portfolio may also hold manually imported rows.
    empty = StubAdapter()
    result = await sync_broker_portfolio(test_db_session, test_portfolio, empty)
    await test_db_session.commit()

    assert result.unmatched_local_holdings == ["ITC"]
    assert result.holdings_removed == 0
    assert len(await holdings_of(test_db_session, test_portfolio)) == 1

    result = await sync_broker_portfolio(
        test_db_session, test_portfolio, empty, remove_missing=True
    )
    await test_db_session.commit()

    assert result.holdings_removed == 1
    assert await holdings_of(test_db_session, test_portfolio) == {}


@pytest.mark.asyncio
async def test_sync_creates_no_tax_lots_and_says_so(test_db_session, test_portfolio):
    """
    Broker holdings carry an average price but no acquisition dates, so lots
    dated "today" would report old holdings as short-term. We report the gap
    instead of inventing it.
    """
    from vriddhi.data.models import TaxLot

    adapter = StubAdapter(equities=[equity("INFY", "INE009A01021", 60, "1420")])
    result = await sync_broker_portfolio(test_db_session, test_portfolio, adapter)
    await test_db_session.commit()

    lots = (await test_db_session.execute(select(TaxLot))).scalars().all()
    assert lots == []
    assert result.holdings_without_cost_basis == 1


class FailingAdapter(StubAdapter):
    async def get_holdings(self):
        raise RuntimeError("broker unreachable")


async def make_connection(db, user, *, broker="zerodha", expires_in_hours=8, active=True):
    from datetime import UTC, datetime, timedelta

    from vriddhi.data.models import BrokerConnection

    connection = BrokerConnection(
        id=uuid4(),
        user_id=user.id,
        broker=broker,
        broker_user_id="AB1234",
        access_token_encrypted="",
        token_expires_at=datetime.now(UTC) + timedelta(hours=expires_in_hours),
        is_active=active,
    )
    db.add(connection)
    await db.commit()
    return connection


@pytest.mark.asyncio
async def test_scheduled_sync_pulls_holdings_for_a_live_connection(
    test_db_session, test_user, test_portfolio
):
    from vriddhi.services.broker_sync import sync_all_broker_connections

    await make_connection(test_db_session, test_user)
    adapter = StubAdapter(equities=[equity("RELIANCE", "INE002A01018", 12, "1100")])

    summary = await sync_all_broker_connections(test_db_session, adapter_factory=lambda c: adapter)

    assert summary["synced"] == 1
    rows = await holdings_of(test_db_session, test_portfolio)
    assert rows["RELIANCE"][0].quantity == 12


@pytest.mark.asyncio
async def test_expired_token_is_skipped_not_retried(test_db_session, test_user, test_portfolio):
    """Kite tokens die at 6 AM and cannot be refreshed; only the user can fix it."""
    from vriddhi.services.broker_sync import sync_all_broker_connections

    await make_connection(test_db_session, test_user, expires_in_hours=-1)
    adapter = StubAdapter(equities=[equity("RELIANCE", "INE002A01018", 12, "1100")])

    summary = await sync_all_broker_connections(test_db_session, adapter_factory=lambda c: adapter)

    assert summary == {"synced": 0, "skipped_expired": 1, "skipped_unsupported": 0, "failed": 0}
    assert await holdings_of(test_db_session, test_portfolio) == {}


@pytest.mark.asyncio
async def test_unsupported_broker_is_skipped(test_db_session, test_user, test_portfolio):
    from vriddhi.services.broker_sync import sync_all_broker_connections

    await make_connection(test_db_session, test_user, broker="some_other_broker")

    summary = await sync_all_broker_connections(test_db_session, adapter_factory=lambda c: None)

    assert summary["skipped_unsupported"] == 1
    assert summary["synced"] == 0


@pytest.mark.asyncio
async def test_one_broken_connection_does_not_stop_the_job(
    test_db_session, test_user, test_portfolio
):
    from vriddhi.services.broker_sync import sync_all_broker_connections

    await make_connection(test_db_session, test_user)

    summary = await sync_all_broker_connections(
        test_db_session, adapter_factory=lambda c: FailingAdapter()
    )

    assert summary["failed"] == 1
    assert summary["synced"] == 0
