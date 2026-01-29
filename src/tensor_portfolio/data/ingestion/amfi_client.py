"""
AMFI (Association of Mutual Funds in India) data client.

Fetches mutual fund NAV data from AMFI website.
"""

import asyncio
import contextlib
from datetime import date, datetime
from decimal import Decimal

import aiohttp
import pandas as pd
import structlog

logger = structlog.get_logger(__name__)


class AMFIClient:
    """
    Client for fetching mutual fund NAV data from AMFI.

    Provides access to:
    - Latest NAV for all mutual funds
    - Historical NAV data
    - Fund information
    """

    NAV_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
    HISTORICAL_URL = "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx"

    def __init__(self):
        """Initialize the AMFI client."""
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create an aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_all_navs(self) -> list[dict]:
        """
        Get latest NAV for all mutual funds.

        Returns:
            List of NAV records with scheme details
        """
        try:
            session = await self._get_session()

            async with session.get(self.NAV_URL) as response:
                if response.status != 200:
                    logger.error("amfi_nav_error", status=response.status)
                    return []

                text = await response.text()
                return self._parse_nav_text(text)

        except Exception as e:
            logger.error("amfi_nav_error", error=str(e))
            return []

    def _parse_nav_text(self, text: str) -> list[dict]:
        """
        Parse the AMFI NAV text file format.

        The file has a specific format with fund house headers
        and scheme details in subsequent rows.
        """
        records = []
        current_fund_house = None
        current_category = None

        lines = text.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Skip headers
            if line.startswith("Scheme Code"):
                continue

            # Check if this is a fund house/category header
            if ";" not in line:
                if "Mutual Fund" in line:
                    current_fund_house = line
                else:
                    current_category = line
                continue

            # Parse scheme data
            parts = line.split(";")
            if len(parts) >= 6:
                try:
                    scheme_code = parts[0].strip()
                    isin_div = parts[1].strip() if len(parts) > 1 else None
                    isin_growth = parts[2].strip() if len(parts) > 2 else None
                    scheme_name = parts[3].strip() if len(parts) > 3 else None
                    nav_str = parts[4].strip() if len(parts) > 4 else "0"
                    nav_date = parts[5].strip() if len(parts) > 5 else None

                    # Parse NAV value
                    try:
                        nav = Decimal(nav_str) if nav_str and nav_str != "N.A." else None
                    except:
                        nav = None

                    records.append(
                        {
                            "scheme_code": scheme_code,
                            "isin_dividend": isin_div if isin_div else None,
                            "isin_growth": isin_growth if isin_growth else None,
                            "scheme_name": scheme_name,
                            "nav": nav,
                            "nav_date": nav_date,
                            "fund_house": current_fund_house,
                            "category": current_category,
                        }
                    )

                except Exception as e:
                    logger.debug("amfi_parse_error", line=line, error=str(e))

        return records

    async def get_nav_by_scheme_code(self, scheme_code: str) -> dict | None:
        """
        Get NAV for a specific scheme by code.

        Args:
            scheme_code: AMFI scheme code

        Returns:
            NAV record or None
        """
        all_navs = await self.get_all_navs()
        for nav in all_navs:
            if nav.get("scheme_code") == scheme_code:
                return nav
        return None

    async def get_nav_by_isin(self, isin: str) -> dict | None:
        """
        Get NAV for a specific scheme by ISIN.

        Args:
            isin: ISIN code

        Returns:
            NAV record or None
        """
        all_navs = await self.get_all_navs()
        for nav in all_navs:
            if nav.get("isin_dividend") == isin or nav.get("isin_growth") == isin:
                return nav
        return None

    async def get_historical_nav(
        self,
        scheme_code: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """
        Get historical NAV data for a scheme.

        Args:
            scheme_code: AMFI scheme code
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with historical NAV data
        """
        try:
            session = await self._get_session()

            params = {
                "mession": scheme_code,
                "fDate": start_date.strftime("%d-%b-%Y"),
                "tDate": end_date.strftime("%d-%b-%Y"),
            }

            async with session.get(self.HISTORICAL_URL, params=params) as response:
                if response.status != 200:
                    logger.warning("amfi_historical_error", status=response.status)
                    return pd.DataFrame()

                text = await response.text()

                # Parse the response
                lines = text.strip().split("\n")
                records = []

                for line in lines[1:]:  # Skip header
                    parts = line.split(";")
                    if len(parts) >= 2:
                        try:
                            nav_date = datetime.strptime(parts[0].strip(), "%d-%b-%Y").date()
                            nav_value = Decimal(parts[1].strip())
                            records.append({"date": nav_date, "nav": nav_value})
                        except:
                            continue

                return pd.DataFrame(records)

        except Exception as e:
            logger.error("amfi_historical_error", scheme_code=scheme_code, error=str(e))
            return pd.DataFrame()

    def __del__(self):
        """Cleanup on deletion."""
        if self._session and not self._session.closed:
            with contextlib.suppress(BaseException):
                asyncio.get_event_loop().run_until_complete(self.close())
