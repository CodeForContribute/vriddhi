"""
Data Synchronization Worker.

Celery tasks for:
- Price data sync (Yahoo, NSE)
- Mutual fund NAV sync (AMFI)
- FII/DII flow data sync
- Data cleanup
"""

import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal

import structlog
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from vriddhi.config import get_settings
from vriddhi.data.models import (
    FIIDIIFlow,
    MutualFundNAV,
    OptimizationJob,
    Price,
    Security,
    SecurityType,
)
from vriddhi.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)
settings = get_settings()


def get_db_session():
    """Create a database session for worker tasks."""
    engine = create_async_engine(settings.database_url)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_prices",
    max_retries=3,
    default_retry_delay=60,
)
def sync_prices(symbols: list[str] = None):
    """
    Sync stock prices from Yahoo Finance.

    Args:
        symbols: List of symbols to sync. If None, syncs all tracked securities.
    """
    return asyncio.run(_sync_prices_async(symbols))


async def _sync_prices_async(symbols: list[str] = None):
    """Async implementation of price sync."""
    from vriddhi.data.ingestion.yahoo_client import YahooFinanceClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            # Get symbols to sync
            if symbols is None:
                result = await db.execute(select(Security.symbol).where(Security.is_active))
                symbols = [row[0] for row in result.fetchall()]

            if not symbols:
                logger.warning("no_symbols_to_sync")
                return {"synced": 0, "errors": 0}

            logger.info("price_sync_started", count=len(symbols))

            client = YahooFinanceClient()
            synced = 0
            errors = 0

            # Batch symbols for efficiency
            batch_size = 50
            for i in range(0, len(symbols), batch_size):
                batch = symbols[i : i + batch_size]

                try:
                    prices = await client.get_prices(batch, period="1d")

                    for symbol, price_data in prices.items():
                        if price_data and await _upsert_price(db, symbol, price_data):
                            synced += 1
                        else:
                            errors += 1

                except Exception as e:
                    logger.error("batch_sync_failed", batch=batch, error=str(e))
                    errors += len(batch)

            await db.commit()

            logger.info(
                "price_sync_completed",
                synced=synced,
                errors=errors,
            )

            return {"synced": synced, "errors": errors}

        except Exception as e:
            logger.error("price_sync_failed", error=str(e))
            raise


async def _upsert_price(db: AsyncSession, symbol: str, price_data: dict) -> bool:
    """
    Insert or update one daily price row.

    Prices are keyed by (security_id, date), so the symbol has to be resolved
    first. Returns False when the symbol is not a security we track.
    """
    price_date = price_data.get("date", date.today())

    result = await db.execute(select(Security.id).where(Security.symbol == symbol))
    security_id = result.scalar_one_or_none()
    if security_id is None:
        logger.warning("price_sync_unknown_symbol", symbol=symbol)
        return False

    close = Decimal(str(price_data.get("close", 0)))
    values = {
        "open": Decimal(str(price_data.get("open", 0))),
        "high": Decimal(str(price_data.get("high", 0))),
        "low": Decimal(str(price_data.get("low", 0))),
        "close": close,
        "volume": int(price_data.get("volume", 0) or 0),
        # adj_close is NOT NULL; fall back to the close when the feed omits it.
        "adj_close": Decimal(str(price_data.get("adj_close", price_data.get("close", 0)))),
    }

    result = await db.execute(
        select(Price).where(
            Price.security_id == security_id,
            Price.date == price_date,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        for field, value in values.items():
            setattr(existing, field, value)
    else:
        db.add(Price(security_id=security_id, date=price_date, **values))

    return True


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_prices_eod",
    max_retries=3,
)
def sync_prices_eod():
    """
    Sync end-of-day prices for all securities.

    Called after market close to get final prices.
    """
    return asyncio.run(_sync_prices_eod_async())


async def _sync_prices_eod_async():
    """Async implementation of EOD price sync."""
    from vriddhi.data.ingestion.nse_client import NSEClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = NSEClient()

            # Get bhavcopy data
            bhavcopy = await client.get_bhavcopy(date.today())

            if not bhavcopy:
                logger.warning("bhavcopy_not_available")
                return {"synced": 0}

            synced = 0
            for record in bhavcopy:
                if await _upsert_price(db, record["symbol"], record):
                    synced += 1

            await db.commit()

            logger.info("eod_sync_completed", synced=synced)
            return {"synced": synced}

        except Exception as e:
            logger.error("eod_sync_failed", error=str(e))
            raise


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_nav",
    max_retries=3,
)
def sync_nav():
    """
    Sync mutual fund NAVs from AMFI.

    Called daily after NAV publication (~10 PM IST).
    """
    return asyncio.run(_sync_nav_async())


async def _sync_nav_async():
    """Async implementation of NAV sync."""
    from vriddhi.data.ingestion.amfi_client import AMFIClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = AMFIClient()

            # Get all NAVs
            navs = await client.get_all_navs()

            if not navs:
                logger.warning("nav_data_not_available")
                return {"synced": 0}

            # NAVs are keyed by security_id, so only schemes we already track are
            # updated. AMFI publishes ~10,000 schemes nightly and creating a
            # Security row for each would be noise; a fund enters the table when
            # a user actually holds it (broker sync or CSV import).
            result = await db.execute(
                select(Security).where(Security.security_type == SecurityType.MUTUAL_FUND)
            )
            tracked = result.scalars().all()
            by_amfi_code = {s.amfi_code: s for s in tracked if s.amfi_code}
            by_isin = {s.isin: s for s in tracked if s.isin}

            synced = 0
            skipped = 0

            for nav_data in navs:
                scheme_code = str(nav_data.get("scheme_code") or "")
                nav_value = nav_data.get("nav")
                if not scheme_code or nav_value in (None, ""):
                    continue

                security = by_amfi_code.get(scheme_code)
                if security is None:
                    # Funds imported by ISIN have no AMFI code yet; match once
                    # and backfill it so later runs hit the fast path.
                    for isin_field in ("isin_growth", "isin_dividend"):
                        isin = nav_data.get(isin_field)
                        if isin and isin in by_isin:
                            security = by_isin[isin]
                            security.amfi_code = scheme_code
                            by_amfi_code[scheme_code] = security
                            break

                if security is None:
                    skipped += 1
                    continue

                nav_day = nav_data.get("nav_date") or date.today()

                result = await db.execute(
                    select(MutualFundNAV).where(
                        MutualFundNAV.security_id == security.id,
                        MutualFundNAV.date == nav_day,
                    )
                )
                existing = result.scalar_one_or_none()

                if existing:
                    existing.nav = Decimal(str(nav_value))
                else:
                    db.add(
                        MutualFundNAV(
                            security_id=security.id,
                            date=nav_day,
                            nav=Decimal(str(nav_value)),
                            source="amfi",
                        )
                    )

                synced += 1

            await db.commit()

            logger.info("nav_sync_completed", synced=synced, skipped_untracked=skipped)
            return {"synced": synced, "skipped": skipped}

        except Exception as e:
            logger.error("nav_sync_failed", error=str(e))
            raise


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_fii_dii",
    max_retries=3,
)
def sync_fii_dii():
    """
    Sync FII/DII flow data from NSDL.

    Called daily after market close.
    """
    return asyncio.run(_sync_fii_dii_async())


async def _sync_fii_dii_async():
    """Async implementation of FII/DII sync."""
    from vriddhi.data.ingestion.nsdl_client import NSDLClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = NSDLClient()

            # Get today's data
            flow_data = await client.get_daily_flows(date.today())

            if not flow_data:
                logger.warning("fii_dii_data_not_available")
                return {"synced": False}

            flow_date = date.today()

            # Check if exists
            result = await db.execute(select(FIIDIIFlow).where(FIIDIIFlow.date == flow_date))
            existing = result.scalar_one_or_none()

            if existing:
                existing.fii_buy = Decimal(str(flow_data.get("fii_buy", 0)))
                existing.fii_sell = Decimal(str(flow_data.get("fii_sell", 0)))
                existing.fii_net = Decimal(str(flow_data.get("fii_net", 0)))
                existing.dii_buy = Decimal(str(flow_data.get("dii_buy", 0)))
                existing.dii_sell = Decimal(str(flow_data.get("dii_sell", 0)))
                existing.dii_net = Decimal(str(flow_data.get("dii_net", 0)))
                existing.updated_at = datetime.now()
            else:
                flow = FIIDIIFlow(
                    date=flow_date,
                    fii_buy=Decimal(str(flow_data.get("fii_buy", 0))),
                    fii_sell=Decimal(str(flow_data.get("fii_sell", 0))),
                    fii_net=Decimal(str(flow_data.get("fii_net", 0))),
                    dii_buy=Decimal(str(flow_data.get("dii_buy", 0))),
                    dii_sell=Decimal(str(flow_data.get("dii_sell", 0))),
                    dii_net=Decimal(str(flow_data.get("dii_net", 0))),
                )
                db.add(flow)

            await db.commit()

            logger.info(
                "fii_dii_sync_completed",
                fii_net=flow_data.get("fii_net"),
                dii_net=flow_data.get("dii_net"),
            )
            return {"synced": True, "data": flow_data}

        except Exception as e:
            logger.error("fii_dii_sync_failed", error=str(e))
            raise


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_index_data",
    max_retries=3,
)
def sync_index_data():
    """
    Sync index data (Nifty 50, Sensex, VIX, etc.).
    """
    return asyncio.run(_sync_index_data_async())


async def _sync_index_data_async():
    """Async implementation of index data sync."""
    from vriddhi.data.ingestion.nse_client import NSEClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = NSEClient()

            indices = ["NIFTY 50", "NIFTY BANK", "INDIA VIX", "NIFTY IT", "NIFTY PHARMA"]
            synced = 0

            for index in indices:
                data = await client.get_index_data(index)
                if data:
                    await _upsert_price(db, index.replace(" ", ""), data)
                    synced += 1

            await db.commit()

            logger.info("index_sync_completed", synced=synced)
            return {"synced": synced}

        except Exception as e:
            logger.error("index_sync_failed", error=str(e))
            raise


@celery_app.task(name="vriddhi.workers.data_sync.cleanup_old_results")
def cleanup_old_results(days_to_keep: int = 30):
    """
    Cleanup old optimization job results.

    Args:
        days_to_keep: Number of days to keep results
    """
    return asyncio.run(_cleanup_old_results_async(days_to_keep))


async def _cleanup_old_results_async(days_to_keep: int):
    """Async implementation of cleanup."""
    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)

            # Delete old optimization jobs
            result = await db.execute(
                delete(OptimizationJob).where(
                    OptimizationJob.created_at < cutoff_date,
                    OptimizationJob.status.in_(["completed", "failed", "cancelled"]),
                )
            )
            deleted_jobs = result.rowcount

            await db.commit()

            logger.info(
                "cleanup_completed",
                deleted_jobs=deleted_jobs,
                cutoff_date=cutoff_date.isoformat(),
            )

            return {"deleted_jobs": deleted_jobs}

        except Exception as e:
            logger.error("cleanup_failed", error=str(e))
            raise


@celery_app.task(name="vriddhi.workers.data_sync.backfill_prices")
def backfill_prices(symbols: list[str], start_date: str, end_date: str = None):
    """
    Backfill historical prices for symbols.

    Args:
        symbols: List of symbols to backfill
        start_date: Start date (ISO format)
        end_date: End date (ISO format, defaults to today)
    """
    return asyncio.run(_backfill_prices_async(symbols, start_date, end_date))


async def _backfill_prices_async(
    symbols: list[str],
    start_date: str,
    end_date: str = None,
):
    """Async implementation of price backfill."""
    from vriddhi.data.ingestion.yahoo_client import YahooFinanceClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = YahooFinanceClient()

            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date() if end_date else date.today()

            logger.info(
                "backfill_started",
                symbols=len(symbols),
                start=start.isoformat(),
                end=end.isoformat(),
            )

            synced = 0

            for symbol in symbols:
                try:
                    prices = await client.get_historical_prices(
                        symbol,
                        start=start,
                        end=end,
                    )

                    for price_data in prices:
                        await _upsert_price(db, symbol, price_data)
                        synced += 1

                except Exception as e:
                    logger.warning(
                        "symbol_backfill_failed",
                        symbol=symbol,
                        error=str(e),
                    )

            await db.commit()

            logger.info("backfill_completed", synced=synced)
            return {"synced": synced}

        except Exception as e:
            logger.error("backfill_failed", error=str(e))
            raise


@celery_app.task(name="vriddhi.workers.data_sync.sync_corporate_actions")
def sync_corporate_actions():
    """
    Sync corporate actions (dividends, splits, bonuses).
    """
    return asyncio.run(_sync_corporate_actions_async())


async def _sync_corporate_actions_async():
    """Async implementation of corporate actions sync."""
    from vriddhi.data.ingestion.corporate_actions import CorporateActionsClient

    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            client = CorporateActionsClient()

            # Get upcoming and recent corporate actions
            actions = await client.get_recent_actions(days=30)

            synced = 0
            for _action in actions:
                # Store corporate action
                # Implementation depends on data model
                synced += 1

            await db.commit()

            logger.info("corporate_actions_sync_completed", synced=synced)
            return {"synced": synced}

        except Exception as e:
            logger.error("corporate_actions_sync_failed", error=str(e))
            raise


@celery_app.task(name="vriddhi.workers.data_sync.validate_data_quality")
def validate_data_quality(symbols: list[str] = None, date_range_days: int = 30):
    """
    Validate data quality and identify issues.

    Args:
        symbols: Symbols to validate (or all if None)
        date_range_days: Days to check
    """
    return asyncio.run(_validate_data_quality_async(symbols, date_range_days))


async def _validate_data_quality_async(
    symbols: list[str] = None,
    date_range_days: int = 30,
):
    """Async implementation of data quality validation."""
    session_factory = get_db_session()
    async with session_factory() as db:
        try:
            issues = []
            start_date = date.today() - timedelta(days=date_range_days)

            # Get symbols
            if symbols is None:
                result = await db.execute(select(Security.symbol).where(Security.is_active))
                symbols = [row[0] for row in result.fetchall()]

            for symbol in symbols:
                # Check for missing data
                result = await db.execute(
                    select(Price)
                    .where(
                        Price.symbol == symbol,
                        Price.date >= start_date,
                    )
                    .order_by(Price.date)
                )
                prices = result.scalars().all()

                if len(prices) < date_range_days * 0.6:  # Less than 60% data
                    issues.append(
                        {
                            "symbol": symbol,
                            "issue": "missing_data",
                            "expected": date_range_days,
                            "actual": len(prices),
                        }
                    )

                # Check for price anomalies
                for i in range(1, len(prices)):
                    prev_close = float(prices[i - 1].close)
                    curr_close = float(prices[i].close)

                    if prev_close > 0:
                        change = abs(curr_close - prev_close) / prev_close
                        if change > 0.20:  # More than 20% change
                            issues.append(
                                {
                                    "symbol": symbol,
                                    "issue": "price_anomaly",
                                    "date": prices[i].date.isoformat(),
                                    "change": round(change * 100, 2),
                                }
                            )

            logger.info(
                "data_quality_validation_completed",
                symbols_checked=len(symbols),
                issues_found=len(issues),
            )

            return {"issues": issues, "symbols_checked": len(symbols)}

        except Exception as e:
            logger.error("data_quality_validation_failed", error=str(e))
            raise


@celery_app.task(
    name="vriddhi.workers.data_sync.sync_broker_holdings",
    max_retries=2,
)
def sync_broker_holdings():
    """
    Pull holdings from every active broker connection.

    Runs after the close on weekdays. Connections whose token has expired are
    skipped: Zerodha tokens cannot be refreshed, so only the user signing in
    again can restore them.
    """
    return asyncio.run(_sync_broker_holdings_async())


async def _sync_broker_holdings_async():
    """Async implementation of the scheduled broker sync."""
    from vriddhi.services.broker_sync import sync_all_broker_connections

    session_factory = get_db_session()
    async with session_factory() as db:
        return await sync_all_broker_connections(db)
