"""
Pull a user's holdings from a broker into a portfolio.

Design notes:

* Securities are matched by **ISIN first**, then by symbol. ISIN is the only
  stable identifier across brokers and exchanges; matching on symbol alone
  collides NSE/BSE listings and mistypes mutual funds as equities.
* Equities and mutual funds both land in `holdings`, distinguished by the
  security's `security_type`. Mutual fund units are fractional.
* **No tax lots are invented.** Broker holdings APIs return an average cost but
  no acquisition dates, so a lot dated "today" would report a four-year-old
  position as short-term. Holdings sync gives correct valuations; accurate tax
  needs a tradebook or CAS import, which carries real purchase dates. The
  result reports how many holdings still lack lots so the UI can say so.
* Re-running is safe: holdings are upserted on (portfolio, security).
  Positions that disappeared at the broker are only removed when the caller
  asks for it, because a portfolio may also contain manually imported holdings.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from uuid import uuid4

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.data.models import Exchange as ExchangeEnum
from vriddhi.data.models import Holding, Portfolio, Security, SecurityType, TaxLot
from vriddhi.execution.brokers.base import BrokerAdapter

logger = structlog.get_logger(__name__)


@dataclass
class BrokerSyncResult:
    """What a sync actually did, in terms the UI can show a user."""

    equities_synced: int = 0
    mutual_funds_synced: int = 0
    securities_created: int = 0
    holdings_removed: int = 0
    holdings_without_cost_basis: int = 0
    unmatched_local_holdings: list[str] = field(default_factory=list)

    @property
    def total_synced(self) -> int:
        return self.equities_synced + self.mutual_funds_synced

    def to_dict(self) -> dict:
        return {
            "equities_synced": self.equities_synced,
            "mutual_funds_synced": self.mutual_funds_synced,
            "total_synced": self.total_synced,
            "securities_created": self.securities_created,
            "holdings_removed": self.holdings_removed,
            "holdings_without_cost_basis": self.holdings_without_cost_basis,
            "unmatched_local_holdings": self.unmatched_local_holdings,
        }


async def _resolve_security(
    db: AsyncSession,
    *,
    isin: str | None,
    symbol: str,
    name: str,
    security_type: SecurityType,
    exchange: ExchangeEnum | None,
    result: BrokerSyncResult,
) -> Security:
    """Find the security by ISIN, then by symbol, and create it if new."""
    security = None

    if isin:
        found = await db.execute(select(Security).where(Security.isin == isin))
        security = found.scalar_one_or_none()

    if security is None:
        found = await db.execute(
            select(Security).where(
                Security.symbol == symbol,
                Security.security_type == security_type,
            )
        )
        security = found.scalar_one_or_none()
        if security is not None and isin and not security.isin:
            security.isin = isin  # backfill so the next sync matches on ISIN

    if security is None:
        security = Security(
            id=uuid4(),
            symbol=symbol,
            isin=isin or None,
            name=name or symbol,
            security_type=security_type,
            exchange=exchange,
        )
        db.add(security)
        await db.flush()
        result.securities_created += 1

    return security


async def _upsert_holding(
    db: AsyncSession,
    portfolio_id,
    security: Security,
    quantity: Decimal,
    average_cost: Decimal,
) -> Holding:
    """Insert or update the holding for this portfolio and security."""
    found = await db.execute(
        select(Holding).where(
            Holding.portfolio_id == portfolio_id,
            Holding.security_id == security.id,
        )
    )
    holding = found.scalar_one_or_none()
    total_cost = quantity * average_cost

    if holding is None:
        holding = Holding(
            id=uuid4(),
            portfolio_id=portfolio_id,
            security_id=security.id,
            quantity=quantity,
            average_cost=average_cost,
            total_cost_basis=total_cost,
        )
        db.add(holding)
        await db.flush()
    else:
        holding.quantity = quantity
        holding.average_cost = average_cost
        holding.total_cost_basis = total_cost

    return holding


async def sync_broker_portfolio(
    db: AsyncSession,
    portfolio: Portfolio,
    adapter: BrokerAdapter,
    *,
    remove_missing: bool = False,
) -> BrokerSyncResult:
    """
    Sync equity and mutual fund holdings from a broker into a portfolio.

    Args:
        db: database session; the caller commits
        portfolio: the portfolio to sync into
        adapter: an authenticated broker adapter
        remove_missing: delete holdings the broker no longer reports. Off by
            default because a portfolio may also hold manually imported rows.
    """
    result = BrokerSyncResult()
    seen_security_ids: set = set()

    equities = await adapter.get_holdings()
    mutual_funds = await adapter.get_mutual_fund_holdings()

    for item in equities:
        exchange = None
        if item.exchange is not None:
            raw = item.exchange.value if hasattr(item.exchange, "value") else str(item.exchange)
            try:
                exchange = ExchangeEnum(raw.lower())
            except ValueError:
                exchange = ExchangeEnum.NSE

        security = await _resolve_security(
            db,
            isin=item.isin,
            symbol=item.symbol,
            name=item.symbol,
            security_type=SecurityType.EQUITY,
            exchange=exchange,
            result=result,
        )
        await _upsert_holding(
            db,
            portfolio.id,
            security,
            Decimal(str(item.quantity)),
            Decimal(str(item.average_price)),
        )
        seen_security_ids.add(security.id)
        result.equities_synced += 1

    for fund in mutual_funds:
        # Kite reports the scheme ISIN as the mutual fund's trading symbol.
        security = await _resolve_security(
            db,
            isin=fund.isin,
            symbol=fund.isin,
            name=fund.scheme_name,
            security_type=SecurityType.MUTUAL_FUND,
            exchange=None,
            result=result,
        )
        if not security.fund_house and fund.scheme_name:
            security.fund_house = fund.scheme_name.split("-")[0].strip()[:255]

        await _upsert_holding(
            db,
            portfolio.id,
            security,
            fund.quantity,
            fund.average_price,
        )
        seen_security_ids.add(security.id)
        result.mutual_funds_synced += 1

    # Anything in the portfolio the broker did not report
    existing = await db.execute(
        select(Holding, Security)
        .join(Security, Security.id == Holding.security_id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    for holding, security in existing.all():
        if security.id in seen_security_ids:
            continue
        if remove_missing:
            await db.delete(holding)
            result.holdings_removed += 1
        else:
            result.unmatched_local_holdings.append(security.symbol)

    # Holdings with no cost basis history: the broker gives an average price but
    # no acquisition dates, so tax treatment cannot be derived from this sync.
    lots = await db.execute(
        select(TaxLot.security_id).where(
            TaxLot.portfolio_id == portfolio.id,
            TaxLot.remaining_quantity > 0,
        )
    )
    with_lots = {row[0] for row in lots.all()}
    result.holdings_without_cost_basis = len(seen_security_ids - with_lots)

    logger.info(
        "broker_holdings_synced",
        portfolio_id=str(portfolio.id),
        **{k: v for k, v in result.to_dict().items() if k != "unmatched_local_holdings"},
    )

    return result
