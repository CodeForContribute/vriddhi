"""
Corporate Actions data client.

Fetches corporate action data (dividends, splits, bonuses) from various sources.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional
import asyncio

import aiohttp
import structlog
import pandas as pd
from bs4 import BeautifulSoup

logger = structlog.get_logger(__name__)


class CorporateActionsClient:
    """
    Client for fetching corporate action data.

    Provides access to:
    - Dividend announcements
    - Stock splits
    - Bonus issues
    - Rights issues
    """

    NSE_CORPORATE_ACTIONS_URL = "https://www.nseindia.com/api/corporates-corporateActions"
    BSE_CORPORATE_ACTIONS_URL = "https://api.bseindia.com/BseIndiaAPI/api/CorporateAction/w"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }

    def __init__(self):
        """Initialize the corporate actions client."""
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create an aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers=self.HEADERS)
        return self._session

    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_upcoming_actions(
        self,
        segment: str = "equities",
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
    ) -> list[dict]:
        """
        Get upcoming corporate actions.

        Args:
            segment: Market segment (equities, debt, etc.)
            from_date: Start date filter
            to_date: End date filter

        Returns:
            List of corporate action records
        """
        if from_date is None:
            from_date = date.today()
        if to_date is None:
            to_date = date.today() + timedelta(days=30)

        try:
            session = await self._get_session()

            # First get cookies from NSE main page
            async with session.get("https://www.nseindia.com") as resp:
                cookies = resp.cookies

            params = {
                "index": segment,
                "from_date": from_date.strftime("%d-%m-%Y"),
                "to_date": to_date.strftime("%d-%m-%Y"),
            }

            async with session.get(
                self.NSE_CORPORATE_ACTIONS_URL,
                params=params,
                cookies=cookies,
            ) as response:
                if response.status != 200:
                    logger.warning("corporate_actions_error", status=response.status)
                    return []

                data = await response.json()
                return self._parse_nse_actions(data)

        except Exception as e:
            logger.error("corporate_actions_error", error=str(e))
            return []

    def _parse_nse_actions(self, data: list) -> list[dict]:
        """Parse NSE corporate actions response."""
        actions = []

        for item in data:
            try:
                action_type = self._determine_action_type(item.get("subject", ""))

                actions.append({
                    "symbol": item.get("symbol"),
                    "company_name": item.get("comp"),
                    "action_type": action_type,
                    "subject": item.get("subject"),
                    "ex_date": self._parse_date(item.get("exDate")),
                    "record_date": self._parse_date(item.get("recDate")),
                    "bc_start_date": self._parse_date(item.get("bcStartDate")),
                    "bc_end_date": self._parse_date(item.get("bcEndDate")),
                })

            except Exception as e:
                logger.debug("action_parse_error", item=item, error=str(e))

        return actions

    def _determine_action_type(self, subject: str) -> str:
        """Determine the type of corporate action from subject text."""
        subject_lower = subject.lower()

        if "dividend" in subject_lower:
            return "dividend"
        elif "split" in subject_lower:
            return "split"
        elif "bonus" in subject_lower:
            return "bonus"
        elif "rights" in subject_lower:
            return "rights"
        elif "buyback" in subject_lower:
            return "buyback"
        elif "merger" in subject_lower or "amalgamation" in subject_lower:
            return "merger"
        elif "demerger" in subject_lower:
            return "demerger"
        else:
            return "other"

    def _parse_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse date string to date object."""
        if not date_str or date_str == "-":
            return None

        for fmt in ["%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d"]:
            try:
                return datetime.strptime(date_str, fmt).date()
            except:
                continue

        return None

    async def get_dividend_history(
        self,
        symbol: str,
        years: int = 5,
    ) -> list[dict]:
        """
        Get dividend history for a symbol.

        Args:
            symbol: Stock symbol
            years: Number of years of history

        Returns:
            List of dividend records
        """
        try:
            session = await self._get_session()

            # Get cookies first
            async with session.get("https://www.nseindia.com") as resp:
                cookies = resp.cookies

            from_date = date.today() - timedelta(days=years * 365)
            to_date = date.today()

            params = {
                "index": "equities",
                "symbol": symbol,
                "from_date": from_date.strftime("%d-%m-%Y"),
                "to_date": to_date.strftime("%d-%m-%Y"),
            }

            async with session.get(
                self.NSE_CORPORATE_ACTIONS_URL,
                params=params,
                cookies=cookies,
            ) as response:
                if response.status != 200:
                    return []

                data = await response.json()
                actions = self._parse_nse_actions(data)

                # Filter for dividends only
                return [a for a in actions if a.get("action_type") == "dividend"]

        except Exception as e:
            logger.error("dividend_history_error", symbol=symbol, error=str(e))
            return []

    async def get_split_history(
        self,
        symbol: str,
        years: int = 10,
    ) -> list[dict]:
        """
        Get stock split history for a symbol.

        Args:
            symbol: Stock symbol
            years: Number of years of history

        Returns:
            List of split records
        """
        try:
            session = await self._get_session()

            async with session.get("https://www.nseindia.com") as resp:
                cookies = resp.cookies

            from_date = date.today() - timedelta(days=years * 365)
            to_date = date.today()

            params = {
                "index": "equities",
                "symbol": symbol,
                "from_date": from_date.strftime("%d-%m-%Y"),
                "to_date": to_date.strftime("%d-%m-%Y"),
            }

            async with session.get(
                self.NSE_CORPORATE_ACTIONS_URL,
                params=params,
                cookies=cookies,
            ) as response:
                if response.status != 200:
                    return []

                data = await response.json()
                actions = self._parse_nse_actions(data)

                # Filter for splits and bonuses
                return [
                    a for a in actions
                    if a.get("action_type") in ["split", "bonus"]
                ]

        except Exception as e:
            logger.error("split_history_error", symbol=symbol, error=str(e))
            return []

    async def get_actions_by_symbol(
        self,
        symbol: str,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
    ) -> list[dict]:
        """
        Get all corporate actions for a specific symbol.

        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date

        Returns:
            List of corporate action records
        """
        if from_date is None:
            from_date = date.today() - timedelta(days=365)
        if to_date is None:
            to_date = date.today() + timedelta(days=30)

        try:
            session = await self._get_session()

            async with session.get("https://www.nseindia.com") as resp:
                cookies = resp.cookies

            params = {
                "index": "equities",
                "symbol": symbol,
                "from_date": from_date.strftime("%d-%m-%Y"),
                "to_date": to_date.strftime("%d-%m-%Y"),
            }

            async with session.get(
                self.NSE_CORPORATE_ACTIONS_URL,
                params=params,
                cookies=cookies,
            ) as response:
                if response.status != 200:
                    return []

                data = await response.json()
                return self._parse_nse_actions(data)

        except Exception as e:
            logger.error("symbol_actions_error", symbol=symbol, error=str(e))
            return []

    def __del__(self):
        """Cleanup on deletion."""
        if self._session and not self._session.closed:
            try:
                asyncio.get_event_loop().run_until_complete(self.close())
            except:
                pass


# Import timedelta at module level
from datetime import timedelta
