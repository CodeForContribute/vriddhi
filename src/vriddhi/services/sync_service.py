"""
Portfolio Sync Service.

Handles syncing portfolio holdings with external data sources:
- Fetching latest prices from market data sources
- Updating portfolio valuations
- Calculating unrealized gains/losses
- Syncing corporate actions (dividends, splits, bonuses)
"""

import asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.schemas.sync import (
    CorporateActionSync,
    HoldingValuation,
    PortfolioValuationSummary,
    PriceSyncResult,
    SyncHistoryItem,
    SyncProgressResponse,
    SyncResultResponse,
    SyncStatus,
    SyncStatusResponse,
    SyncType,
)
from vriddhi.config import get_settings
from vriddhi.data.ingestion.yahoo_client import YahooFinanceClient
from vriddhi.data.models import Holding, Price, Security

logger = structlog.get_logger(__name__)
settings = get_settings()


class SyncService:
    """
    Service for syncing portfolio data with external sources.

    Provides functionality to:
    - Fetch and update latest prices for holdings
    - Calculate current valuations and unrealized gains
    - Sync corporate actions from data sources
    - Track sync history and status
    """

    # Cache for current sync operations
    _active_syncs: dict[str, SyncProgressResponse] = {}
    _sync_results: dict[str, SyncResultResponse] = {}
    _last_sync_status: dict[str, SyncStatusResponse] = {}

    def __init__(self, db: AsyncSession | None = None):
        """Initialize the sync service."""
        self.db = db
        self.yahoo_client = YahooFinanceClient()

    async def trigger_sync(
        self,
        portfolio_id: str,
        sync_type: SyncType = SyncType.FULL,
        force_refresh: bool = False,
        user_id: str | None = None,
    ) -> SyncProgressResponse:
        """
        Trigger a sync operation for a portfolio.

        Args:
            portfolio_id: The portfolio to sync
            sync_type: Type of sync to perform
            force_refresh: Force refresh even if recently synced
            user_id: The user triggering the sync

        Returns:
            SyncProgressResponse with sync ID and initial status
        """
        sync_id = str(uuid4())

        # Check if sync is already in progress
        if portfolio_id in self._active_syncs:
            existing = self._active_syncs[portfolio_id]
            if existing.status == SyncStatus.IN_PROGRESS:
                logger.info(
                    "sync_already_in_progress",
                    portfolio_id=portfolio_id,
                    sync_id=existing.sync_id,
                )
                return existing

        # Check if recently synced (within 5 minutes) unless force refresh
        if not force_refresh and portfolio_id in self._last_sync_status:
            last_status = self._last_sync_status[portfolio_id]
            if last_status.last_sync_time:
                time_since_sync = datetime.utcnow() - last_status.last_sync_time
                if time_since_sync < timedelta(minutes=5):
                    logger.info(
                        "sync_skipped_recent",
                        portfolio_id=portfolio_id,
                        last_sync=last_status.last_sync_time.isoformat(),
                    )
                    # Return the last sync result
                    return SyncProgressResponse(
                        sync_id=sync_id,
                        portfolio_id=portfolio_id,
                        sync_type=sync_type,
                        status=SyncStatus.COMPLETED,
                        progress_pct=100,
                        current_step="Already synced recently",
                        started_at=last_status.last_sync_time,
                        completed_at=last_status.last_sync_time,
                    )

        # Create progress tracker
        progress = SyncProgressResponse(
            sync_id=sync_id,
            portfolio_id=portfolio_id,
            sync_type=sync_type,
            status=SyncStatus.IN_PROGRESS,
            progress_pct=0,
            current_step="Initializing sync",
            started_at=datetime.utcnow(),
        )

        self._active_syncs[portfolio_id] = progress

        logger.info(
            "sync_triggered",
            sync_id=sync_id,
            portfolio_id=portfolio_id,
            sync_type=sync_type.value,
            user_id=user_id,
        )

        # Run sync in background
        asyncio.create_task(self._run_sync(sync_id, portfolio_id, sync_type))

        return progress

    async def _run_sync(
        self,
        sync_id: str,
        portfolio_id: str,
        sync_type: SyncType,
    ) -> None:
        """
        Run the actual sync operation.

        This is executed as a background task.
        Creates its own database session since the original request session may be closed.
        """
        from vriddhi.api.dependencies import get_session_factory

        started_at = datetime.utcnow()
        result = SyncResultResponse(
            sync_id=sync_id,
            portfolio_id=portfolio_id,
            sync_type=sync_type,
            status=SyncStatus.IN_PROGRESS,
            started_at=started_at,
            completed_at=started_at,  # Will be updated
            duration_seconds=Decimal("0"),
        )

        # Create a fresh database session for background task
        session_factory = get_session_factory()
        async with session_factory() as db:
            # Use the fresh session for this background task
            original_db = self.db
            self.db = db

            try:
                # Update progress
                self._update_progress(portfolio_id, 10, "Fetching portfolio holdings")

                # Get holdings for the portfolio
                holdings = await self._get_portfolio_holdings(portfolio_id)

                if not holdings:
                    logger.warning("no_holdings_to_sync", portfolio_id=portfolio_id)
                    self._update_progress(portfolio_id, 100, "No holdings to sync")
                    result.status = SyncStatus.COMPLETED
                    result.completed_at = datetime.utcnow()
                    result.duration_seconds = Decimal(
                        str((result.completed_at - started_at).total_seconds())
                    )
                    self._sync_results[sync_id] = result
                    self._complete_sync(portfolio_id, result)
                    return

                # Extract unique symbols
                symbols = list({h["symbol"] for h in holdings})

                # Step 1: Sync prices
                if sync_type in [SyncType.PRICES, SyncType.FULL]:
                    self._update_progress(portfolio_id, 20, "Fetching latest prices")
                    price_results = await self._sync_prices(symbols)
                    result.price_results = price_results
                    result.prices_synced = sum(1 for p in price_results if p.status == "success")
                    result.prices_failed = sum(1 for p in price_results if p.status != "success")

                # Step 2: Calculate valuations
                if sync_type in [SyncType.VALUATIONS, SyncType.FULL]:
                    self._update_progress(portfolio_id, 50, "Calculating valuations")
                    valuations, summary = await self._calculate_valuations(
                        portfolio_id, holdings, result.price_results
                    )
                    result.holding_valuations = valuations
                    result.valuation_summary = summary

                # Step 3: Sync corporate actions
                if sync_type in [SyncType.CORPORATE_ACTIONS, SyncType.FULL]:
                    self._update_progress(portfolio_id, 80, "Syncing corporate actions")
                    corporate_actions = await self._sync_corporate_actions(symbols)
                    result.corporate_actions = corporate_actions
                    result.corporate_actions_found = len(corporate_actions)

                # Complete sync
                self._update_progress(portfolio_id, 100, "Sync completed")
                result.status = SyncStatus.COMPLETED
                result.completed_at = datetime.utcnow()
                result.duration_seconds = Decimal(
                    str((result.completed_at - started_at).total_seconds())
                )

                logger.info(
                    "sync_completed",
                    sync_id=sync_id,
                    portfolio_id=portfolio_id,
                    prices_synced=result.prices_synced,
                    duration_seconds=float(result.duration_seconds),
                )

            except Exception as e:
                logger.error(
                    "sync_failed",
                    sync_id=sync_id,
                    portfolio_id=portfolio_id,
                    error=str(e),
                )
                result.status = SyncStatus.FAILED
                result.errors.append(str(e))
                result.completed_at = datetime.utcnow()
                result.duration_seconds = Decimal(
                    str((result.completed_at - started_at).total_seconds())
                )

            finally:
                # Restore original db reference
                self.db = original_db

            # Commit any changes
            try:
                await db.commit()
            except Exception:
                await db.rollback()

        self._sync_results[sync_id] = result
        self._complete_sync(portfolio_id, result)

    def _update_progress(
        self,
        portfolio_id: str,
        progress_pct: int,
        current_step: str,
    ) -> None:
        """Update sync progress."""
        if portfolio_id in self._active_syncs:
            self._active_syncs[portfolio_id].progress_pct = progress_pct
            self._active_syncs[portfolio_id].current_step = current_step

    def _complete_sync(
        self,
        portfolio_id: str,
        result: SyncResultResponse,
    ) -> None:
        """Mark sync as complete and update status."""
        # Update last sync status
        self._last_sync_status[portfolio_id] = SyncStatusResponse(
            portfolio_id=portfolio_id,
            last_sync_time=result.completed_at,
            last_sync_status=result.status,
            last_sync_type=result.sync_type,
            total_value=result.valuation_summary.total_value if result.valuation_summary else None,
            total_unrealized_gain=(
                result.valuation_summary.total_unrealized_gain if result.valuation_summary else None
            ),
            holdings_count=len(result.holding_valuations),
        )

        # Remove from active syncs
        if portfolio_id in self._active_syncs:
            del self._active_syncs[portfolio_id]

    async def _get_portfolio_holdings(
        self,
        portfolio_id: str,
    ) -> list[dict]:
        """
        Get holdings for a portfolio from the database.

        Args:
            portfolio_id: Portfolio UUID string

        Returns:
            List of holding dictionaries with security info
        """
        from uuid import UUID as PyUUID

        if self.db:
            try:
                portfolio_uuid = PyUUID(portfolio_id)

                # Query holdings with security info
                result = await self.db.execute(
                    select(Holding, Security)
                    .join(Security, Holding.security_id == Security.id)
                    .where(Holding.portfolio_id == portfolio_uuid)
                )
                rows = result.all()

                if rows:
                    holdings = []
                    for holding, security in rows:
                        total_cost = holding.quantity * holding.average_cost
                        holdings.append(
                            {
                                "holding_id": str(holding.id),
                                "security_id": str(security.id),
                                "symbol": security.symbol,
                                "name": security.name,
                                "quantity": Decimal(str(holding.quantity)),
                                "average_cost": Decimal(str(holding.average_cost)),
                                "total_cost_basis": Decimal(str(total_cost)),
                                "exchange": getattr(security, "exchange", "nse") or "nse",
                            }
                        )
                    return holdings

            except Exception as e:
                logger.warning(
                    "holdings_query_failed",
                    portfolio_id=portfolio_id,
                    error=str(e),
                )
                # Fall through to mock data for graceful degradation

        # No holdings found - return empty list
        logger.info("no_holdings_found", portfolio_id=portfolio_id)
        return []

    async def _sync_prices(
        self,
        symbols: list[str],
    ) -> list[PriceSyncResult]:
        """
        Fetch latest prices for symbols and persist to database.

        Uses Yahoo Finance client to get current prices.
        """

        results = []
        today = date.today()

        for symbol in symbols:
            try:
                # Get live price from Yahoo Finance
                price = await self.yahoo_client.get_live_price(symbol, exchange="nse")

                if price is not None:
                    # Persist first: this used to append "success" and only
                    # then attempt the write, so a failed write was reported
                    # to the user as a completed sync.
                    persisted = True
                    if self.db:
                        persisted = await self._persist_price(symbol, price, today)

                    results.append(
                        PriceSyncResult(
                            security_id=symbol,
                            symbol=symbol,
                            current_price=price,
                            last_updated=datetime.utcnow(),
                            status="success" if persisted else "failed",
                            error=None if persisted else "Could not save the price",
                        )
                    )
                    logger.debug("price_synced", symbol=symbol, price=float(price))
                else:
                    # Price not available
                    results.append(
                        PriceSyncResult(
                            security_id=symbol,
                            symbol=symbol,
                            current_price=Decimal("0"),
                            last_updated=datetime.utcnow(),
                            status="failed",
                            error="Price not available",
                        )
                    )

            except Exception as e:
                logger.warning("price_sync_failed", symbol=symbol, error=str(e))
                results.append(
                    PriceSyncResult(
                        security_id=symbol,
                        symbol=symbol,
                        current_price=Decimal("0"),
                        last_updated=datetime.utcnow(),
                        status="failed",
                        error=str(e),
                    )
                )

        return results

    async def _persist_price(
        self,
        symbol: str,
        price: Decimal,
        price_date: date,
    ) -> bool:
        """
        Persist a price record to the database.

        Uses upsert to handle duplicate dates gracefully. Returns whether the
        row was actually written, so the caller cannot report a sync as
        successful when nothing reached the database.
        """
        from sqlalchemy.dialects.postgresql import insert

        if not self.db:
            return False

        try:
            # Find security by symbol
            result = await self.db.execute(select(Security).where(Security.symbol == symbol))
            security = result.scalar_one_or_none()

            if not security:
                logger.warning("security_not_found", symbol=symbol)
                return False

            # Upsert the price row. `prices` is keyed on (security_id, date)
            # and has no id and no updated_at; passing them made every insert
            # fail with "Unconsumed column names: id", which the except below
            # then swallowed into a warning while the sync reported success.
            # adj_close is NOT NULL, so a single live quote fills it too - the
            # quote is already adjusted for anything before today.
            stmt = (
                insert(Price)
                .values(
                    security_id=security.id,
                    date=price_date,
                    open=price,  # one live quote, so OHLC all carry it
                    high=price,
                    low=price,
                    close=price,
                    adj_close=price,
                    volume=0,
                )
                .on_conflict_do_update(
                    index_elements=["security_id", "date"],
                    set_={"close": price, "adj_close": price},
                )
            )

            await self.db.execute(stmt)
            await self.db.flush()

            logger.debug(
                "price_persisted",
                symbol=symbol,
                price=float(price),
                date=price_date.isoformat(),
            )
            return True

        except Exception as e:
            logger.error(
                "price_persist_failed",
                symbol=symbol,
                error=str(e),
                exc_info=True,
            )
            return False

    async def _calculate_valuations(
        self,
        portfolio_id: str,
        holdings: list[dict],
        price_results: list[PriceSyncResult] | None,
    ) -> tuple[list[HoldingValuation], PortfolioValuationSummary]:
        """
        Calculate valuations and unrealized gains for all holdings.
        """
        # Create price lookup from sync results
        price_lookup: dict[str, Decimal] = {}
        if price_results:
            price_lookup = {
                p.symbol: p.current_price for p in price_results if p.status == "success"
            }

        # If no price results, try to get latest prices from database
        if not price_lookup and self.db:
            for holding in holdings:
                symbol = holding["symbol"]
                try:
                    result = await self.db.execute(
                        select(Price.close)
                        .join(Security, Price.security_id == Security.id)
                        .where(Security.symbol == symbol)
                        .order_by(Price.date.desc())
                        .limit(1)
                    )
                    latest_price = result.scalar_one_or_none()
                    if latest_price:
                        price_lookup[symbol] = Decimal(str(latest_price))
                except Exception as e:
                    logger.warning("price_fetch_failed", symbol=symbol, error=str(e))

        valuations = []
        total_value = Decimal("0")
        total_cost = Decimal("0")
        total_day_change = Decimal("0")

        for holding in holdings:
            symbol = holding["symbol"]
            quantity = Decimal(str(holding["quantity"]))
            avg_cost = Decimal(str(holding["average_cost"]))
            cost_basis = Decimal(str(holding["total_cost_basis"]))

            current_price = price_lookup.get(symbol, avg_cost)
            current_value = quantity * current_price
            unrealized_gain = current_value - cost_basis

            # Calculate percentage gain
            unrealized_gain_pct = Decimal("0")
            if cost_basis > 0:
                unrealized_gain_pct = (unrealized_gain / cost_basis) * 100

            # Mock day change (in production, would compare to previous close)
            day_change = current_value * Decimal("0.005")  # Mock 0.5% change
            day_change_pct = Decimal("0.5")

            valuation = HoldingValuation(
                holding_id=holding["holding_id"],
                security_id=holding["security_id"],
                symbol=symbol,
                name=holding.get("name"),
                quantity=quantity,
                average_cost=avg_cost,
                current_price=current_price,
                current_value=current_value,
                cost_basis=cost_basis,
                unrealized_gain=unrealized_gain,
                unrealized_gain_pct=unrealized_gain_pct.quantize(Decimal("0.01")),
                day_change=day_change.quantize(Decimal("0.01")),
                day_change_pct=day_change_pct,
            )

            valuations.append(valuation)
            total_value += current_value
            total_cost += cost_basis
            total_day_change += day_change

        # Calculate portfolio summary
        total_unrealized_gain = total_value - total_cost
        total_unrealized_gain_pct = Decimal("0")
        if total_cost > 0:
            total_unrealized_gain_pct = (total_unrealized_gain / total_cost) * 100

        total_day_change_pct = Decimal("0")
        if total_value > total_day_change:
            total_day_change_pct = (total_day_change / (total_value - total_day_change)) * 100

        summary = PortfolioValuationSummary(
            portfolio_id=portfolio_id,
            total_value=total_value.quantize(Decimal("0.01")),
            total_cost_basis=total_cost.quantize(Decimal("0.01")),
            total_unrealized_gain=total_unrealized_gain.quantize(Decimal("0.01")),
            total_unrealized_gain_pct=total_unrealized_gain_pct.quantize(Decimal("0.01")),
            day_change=total_day_change.quantize(Decimal("0.01")),
            day_change_pct=total_day_change_pct.quantize(Decimal("0.01")),
            holdings_count=len(holdings),
            last_synced=datetime.utcnow(),
        )

        return valuations, summary

    async def _sync_corporate_actions(
        self,
        symbols: list[str],
    ) -> list[CorporateActionSync]:
        """
        Sync corporate actions (dividends, splits, bonuses) for symbols.

        Fetches data from NSE/BSE corporate actions API and processes:
        - Dividends: Updates dividend income tracking
        - Splits: Adjusts quantity and cost basis
        - Bonuses: Adjusts quantity and cost basis
        """
        from datetime import timedelta

        from vriddhi.data.ingestion.corporate_actions import CorporateActionsClient
        from vriddhi.data.models import CorporateActionType

        actions: list[CorporateActionSync] = []
        client = CorporateActionsClient()

        try:
            # Fetch upcoming and recent corporate actions
            from_date = date.today() - timedelta(days=90)  # Last 90 days
            to_date = date.today() + timedelta(days=30)  # Next 30 days

            for symbol in symbols:
                try:
                    # Get corporate actions for this symbol
                    symbol_actions = await client.get_actions_by_symbol(
                        symbol=symbol,
                        from_date=from_date,
                        to_date=to_date,
                    )

                    for action_data in symbol_actions:
                        action_type_str = action_data.get("action_type", "other")
                        ex_date = action_data.get("ex_date")

                        if not ex_date:
                            continue

                        # Map action type
                        action_type_map = {
                            "dividend": CorporateActionType.DIVIDEND,
                            "split": CorporateActionType.SPLIT,
                            "bonus": CorporateActionType.BONUS,
                            "rights": CorporateActionType.RIGHTS,
                            "buyback": CorporateActionType.BUYBACK,
                            "merger": CorporateActionType.MERGER,
                            "demerger": CorporateActionType.DEMERGER,
                        }
                        action_type = action_type_map.get(action_type_str)

                        if not action_type:
                            continue

                        # Parse ratio from subject text for splits/bonuses
                        ratio_num = None
                        ratio_den = None
                        amount = None
                        subject = action_data.get("subject", "")

                        if action_type == CorporateActionType.SPLIT:
                            # Parse split ratio (e.g., "Stock Split From Rs 10/- to Rs 2/-")
                            ratio_num, ratio_den = self._parse_split_ratio(subject)
                        elif action_type == CorporateActionType.BONUS:
                            # Parse bonus ratio (e.g., "Bonus 1:1" or "1:2")
                            ratio_num, ratio_den = self._parse_bonus_ratio(subject)
                        elif action_type == CorporateActionType.DIVIDEND:
                            # Parse dividend amount
                            amount = self._parse_dividend_amount(subject)

                        # Save to database if we have one
                        if self.db:
                            await self._save_corporate_action(
                                symbol=symbol,
                                action_type=action_type,
                                ex_date=ex_date,
                                record_date=action_data.get("record_date"),
                                ratio_num=ratio_num,
                                ratio_den=ratio_den,
                                amount=amount,
                                description=subject,
                            )

                        # Add to results
                        actions.append(
                            CorporateActionSync(
                                symbol=symbol,
                                action_type=action_type_str,
                                ex_date=ex_date,
                                record_date=action_data.get("record_date"),
                                ratio=(
                                    f"{ratio_num}:{ratio_den}" if ratio_num and ratio_den else None
                                ),
                                amount=amount,
                                description=subject,
                                is_processed=False,
                            )
                        )

                        logger.debug(
                            "corporate_action_synced",
                            symbol=symbol,
                            action_type=action_type_str,
                            ex_date=ex_date.isoformat() if ex_date else None,
                        )

                except Exception as e:
                    logger.warning(
                        "corporate_action_sync_symbol_failed",
                        symbol=symbol,
                        error=str(e),
                    )

            logger.info(
                "corporate_actions_synced",
                total_actions=len(actions),
                symbols_count=len(symbols),
            )

        except Exception as e:
            logger.error("corporate_actions_sync_failed", error=str(e))

        finally:
            await client.close()

        return actions

    def _parse_split_ratio(self, subject: str) -> tuple[Decimal | None, Decimal | None]:
        """Parse stock split ratio from subject text."""
        import re

        # Try pattern like "Rs 10/- to Rs 2/-" => 10:2 (5:1 split)
        match = re.search(r"Rs\.?\s*(\d+)[/-]?\s*to\s*Rs\.?\s*(\d+)", subject, re.IGNORECASE)
        if match:
            old_fv = Decimal(match.group(1))
            new_fv = Decimal(match.group(2))
            if new_fv > 0:
                return old_fv / new_fv, Decimal("1")  # e.g., 5:1

        # Try pattern like "5:1" or "5-for-1"
        match = re.search(r"(\d+)[:\-](\d+)", subject)
        if match:
            return Decimal(match.group(1)), Decimal(match.group(2))

        return None, None

    def _parse_bonus_ratio(self, subject: str) -> tuple[Decimal | None, Decimal | None]:
        """Parse bonus issue ratio from subject text."""
        import re

        # Try pattern like "1:1" or "1:2" or "Bonus 1:1"
        match = re.search(r"(\d+)\s*[:\-]\s*(\d+)", subject)
        if match:
            return Decimal(match.group(1)), Decimal(match.group(2))

        return None, None

    def _parse_dividend_amount(self, subject: str) -> Decimal | None:
        """Parse dividend amount from subject text."""
        import re

        # Try patterns like "Rs 5/-", "Rs. 10 per share", "₹15", "5%"
        # Amount in Rs
        match = re.search(r"Rs\.?\s*(\d+(?:\.\d+)?)[/-]?", subject, re.IGNORECASE)
        if match:
            return Decimal(match.group(1))

        # Percentage (convert to approximate Rs assuming Rs 10 face value)
        match = re.search(r"(\d+(?:\.\d+)?)\s*%", subject)
        if match:
            pct = Decimal(match.group(1))
            return pct / 100 * 10  # Assume Rs 10 face value

        return None

    async def _save_corporate_action(
        self,
        symbol: str,
        action_type,
        ex_date: date,
        record_date: date | None,
        ratio_num: Decimal | None,
        ratio_den: Decimal | None,
        amount: Decimal | None,
        description: str,
    ) -> None:
        """Save corporate action to database."""
        from vriddhi.data.models import CorporateAction, CorporateActionType, Security

        if not self.db:
            return

        try:
            # Find security by symbol
            result = await self.db.execute(select(Security).where(Security.symbol == symbol))
            security = result.scalar_one_or_none()

            if not security:
                logger.warning("security_not_found_for_action", symbol=symbol)
                return

            # Check if action already exists
            from sqlalchemy import and_

            existing = await self.db.execute(
                select(CorporateAction).where(
                    and_(
                        CorporateAction.security_id == security.id,
                        CorporateAction.ex_date == ex_date,
                        CorporateAction.action_type == action_type,
                    )
                )
            )
            if existing.scalar_one_or_none():
                logger.debug("corporate_action_already_exists", symbol=symbol, ex_date=ex_date)
                return

            # Create new corporate action record
            # The table stores event-specific fields in `details` and the price
            # multiplier in `adjustment_factor`: a 5:1 split makes a share worth
            # a fifth (1/5), a 1:2 bonus leaves 2 shares' value spread over 3.
            details: dict[str, str] = {}
            adjustment_factor = Decimal("1.0")

            if ratio_num and ratio_den:
                details["ratio_numerator"] = str(ratio_num)
                details["ratio_denominator"] = str(ratio_den)
                if action_type == CorporateActionType.SPLIT and ratio_num > 0:
                    adjustment_factor = ratio_den / ratio_num
                elif action_type == CorporateActionType.BONUS and (ratio_num + ratio_den) > 0:
                    adjustment_factor = ratio_den / (ratio_num + ratio_den)
            if amount is not None:
                details["amount"] = str(amount)
            if description:
                details["description"] = description

            new_action = CorporateAction(
                id=uuid4(),
                security_id=security.id,
                action_type=action_type,
                ex_date=ex_date,
                record_date=record_date,
                details=details,
                adjustment_factor=adjustment_factor.quantize(Decimal("0.000001")),
                is_processed=False,
            )

            self.db.add(new_action)
            await self.db.flush()

            logger.debug(
                "corporate_action_saved",
                symbol=symbol,
                action_type=action_type.value,
                ex_date=ex_date.isoformat(),
            )

        except Exception as e:
            logger.warning(
                "corporate_action_save_failed",
                symbol=symbol,
                error=str(e),
            )

    async def get_sync_status(
        self,
        portfolio_id: str,
    ) -> SyncStatusResponse:
        """Get the current sync status for a portfolio."""
        # Check if sync is currently in progress
        current_sync = self._active_syncs.get(portfolio_id)

        # Get last sync status
        if portfolio_id in self._last_sync_status:
            status = self._last_sync_status[portfolio_id]
            status.current_sync = current_sync
            return status

        # No sync history
        return SyncStatusResponse(
            portfolio_id=portfolio_id,
            current_sync=current_sync,
        )

    async def get_sync_result(
        self,
        sync_id: str,
    ) -> SyncResultResponse | None:
        """Get the result of a specific sync operation."""
        return self._sync_results.get(sync_id)

    async def get_sync_progress(
        self,
        portfolio_id: str,
    ) -> SyncProgressResponse | None:
        """Get the progress of an ongoing sync."""
        return self._active_syncs.get(portfolio_id)

    async def get_sync_history(
        self,
        portfolio_id: str,
        limit: int = 10,
    ) -> list[SyncHistoryItem]:
        """Get sync history for a portfolio."""
        # Filter results for this portfolio
        history = []
        for sync_id, result in self._sync_results.items():
            if result.portfolio_id == portfolio_id:
                history.append(
                    SyncHistoryItem(
                        sync_id=sync_id,
                        sync_type=result.sync_type,
                        status=result.status,
                        started_at=result.started_at,
                        completed_at=result.completed_at,
                        duration_seconds=result.duration_seconds,
                        prices_synced=result.prices_synced,
                        errors_count=len(result.errors),
                    )
                )

        # Sort by started_at descending and limit
        history.sort(key=lambda x: x.started_at, reverse=True)
        return history[:limit]

    async def close(self) -> None:
        """Clean up resources."""
        await self.yahoo_client.close()
