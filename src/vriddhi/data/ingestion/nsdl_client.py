"""
NSDL (National Securities Depository Limited) data client.

Fetches FII/DII flow data from NSDL website.
"""

import asyncio
import contextlib
from datetime import date, datetime
from decimal import Decimal

import aiohttp
import pandas as pd
import structlog
from bs4 import BeautifulSoup

logger = structlog.get_logger(__name__)


class NSDLClient:
    """
    Client for fetching FII/DII data from NSDL.

    Provides access to:
    - Daily FII/DII investment data
    - Historical flow data
    """

    BASE_URL = "https://www.fpi.nsdl.co.in"
    FII_DATA_URL = "https://www.fpi.nsdl.co.in/web/StaticReports/FortnightlyTrendEquity.html"

    def __init__(self):
        """Initialize the NSDL client."""
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create an aiohttp session."""
        if self._session is None or self._session.closed:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_fii_dii_data(self, target_date: date | None = None) -> dict | None:
        """
        Get FII/DII investment data for a specific date.

        Args:
            target_date: Date to fetch data for (defaults to today)

        Returns:
            Dictionary with FII/DII buy/sell/net values
        """
        if target_date is None:
            target_date = date.today()

        try:
            session = await self._get_session()

            async with session.get(self.FII_DATA_URL) as response:
                if response.status != 200:
                    logger.warning("nsdl_data_error", status=response.status)
                    return None

                html = await response.text()
                soup = BeautifulSoup(html, "lxml")

                # Parse the table data
                tables = soup.find_all("table")
                for table in tables:
                    rows = table.find_all("tr")
                    for row in rows:
                        cells = row.find_all(["td", "th"])
                        if len(cells) >= 4:
                            # Try to find the row with the target date
                            date_cell = cells[0].get_text(strip=True)
                            try:
                                row_date = datetime.strptime(date_cell, "%d-%b-%Y").date()
                                if row_date == target_date:
                                    return {
                                        "date": row_date,
                                        "fii_buy": self._parse_decimal(
                                            cells[1].get_text(strip=True)
                                        ),
                                        "fii_sell": self._parse_decimal(
                                            cells[2].get_text(strip=True)
                                        ),
                                        "fii_net": self._parse_decimal(
                                            cells[3].get_text(strip=True)
                                        ),
                                        "dii_buy": Decimal("0"),  # May need separate endpoint
                                        "dii_sell": Decimal("0"),
                                        "dii_net": Decimal("0"),
                                    }
                            except:
                                continue

                return None

        except Exception as e:
            logger.error("nsdl_data_error", error=str(e))
            return None

    def _parse_decimal(self, value: str) -> Decimal:
        """Parse a decimal value from string, handling commas and brackets."""
        try:
            # Remove commas
            value = value.replace(",", "")
            # Handle negative values in brackets
            if "(" in value and ")" in value:
                value = "-" + value.replace("(", "").replace(")", "")
            return Decimal(value)
        except:
            return Decimal("0")

    async def get_historical_fii_dii_data(
        self,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """
        Get historical FII/DII data for a date range.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with daily FII/DII data
        """
        try:
            session = await self._get_session()

            async with session.get(self.FII_DATA_URL) as response:
                if response.status != 200:
                    logger.warning("nsdl_historical_error", status=response.status)
                    return pd.DataFrame()

                html = await response.text()
                soup = BeautifulSoup(html, "lxml")

                records = []
                tables = soup.find_all("table")

                for table in tables:
                    rows = table.find_all("tr")
                    for row in rows:
                        cells = row.find_all("td")
                        if len(cells) >= 4:
                            try:
                                date_cell = cells[0].get_text(strip=True)
                                row_date = datetime.strptime(date_cell, "%d-%b-%Y").date()

                                if start_date <= row_date <= end_date:
                                    records.append(
                                        {
                                            "date": row_date,
                                            "fii_buy": self._parse_decimal(
                                                cells[1].get_text(strip=True)
                                            ),
                                            "fii_sell": self._parse_decimal(
                                                cells[2].get_text(strip=True)
                                            ),
                                            "fii_net": self._parse_decimal(
                                                cells[3].get_text(strip=True)
                                            ),
                                        }
                                    )
                            except:
                                continue

                return pd.DataFrame(records)

        except Exception as e:
            logger.error("nsdl_historical_error", error=str(e))
            return pd.DataFrame()

    async def get_latest_fii_dii_data(self) -> dict | None:
        """
        Get the most recent FII/DII data available.

        Returns:
            Most recent FII/DII data record
        """
        try:
            session = await self._get_session()

            async with session.get(self.FII_DATA_URL) as response:
                if response.status != 200:
                    return None

                html = await response.text()
                soup = BeautifulSoup(html, "lxml")

                tables = soup.find_all("table")
                latest_record = None
                latest_date = None

                for table in tables:
                    rows = table.find_all("tr")
                    for row in rows:
                        cells = row.find_all("td")
                        if len(cells) >= 4:
                            try:
                                date_cell = cells[0].get_text(strip=True)
                                row_date = datetime.strptime(date_cell, "%d-%b-%Y").date()

                                if latest_date is None or row_date > latest_date:
                                    latest_date = row_date
                                    latest_record = {
                                        "date": row_date,
                                        "fii_buy": self._parse_decimal(
                                            cells[1].get_text(strip=True)
                                        ),
                                        "fii_sell": self._parse_decimal(
                                            cells[2].get_text(strip=True)
                                        ),
                                        "fii_net": self._parse_decimal(
                                            cells[3].get_text(strip=True)
                                        ),
                                        "dii_buy": Decimal("0"),
                                        "dii_sell": Decimal("0"),
                                        "dii_net": Decimal("0"),
                                    }
                            except:
                                continue

                return latest_record

        except Exception as e:
            logger.error("nsdl_latest_error", error=str(e))
            return None

    def __del__(self):
        """Cleanup on deletion."""
        if self._session and not self._session.closed:
            with contextlib.suppress(BaseException):
                asyncio.get_event_loop().run_until_complete(self.close())
