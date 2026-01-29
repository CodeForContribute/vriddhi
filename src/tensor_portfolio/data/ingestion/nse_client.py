"""
NSE (National Stock Exchange) data client.

Fetches stock data from NSE India including:
- Live quotes
- Historical data
- Index data
- Market status
"""

import asyncio
from datetime import date, datetime
from decimal import Decimal

import aiohttp
import pandas as pd
import structlog

logger = structlog.get_logger(__name__)


class NSEClient:
    """
    Client for fetching data from NSE India.

    Provides access to:
    - Live stock quotes
    - Historical price data
    - Index constituents
    - Market status
    """

    BASE_URL = "https://www.nseindia.com"
    API_URL = "https://www.nseindia.com/api"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
    }

    def __init__(self):
        """Initialize the NSE client."""
        self._session: aiohttp.ClientSession | None = None
        self._cookies = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create an aiohttp session with cookies."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers=self.HEADERS)
            # Get cookies from main page first
            async with self._session.get(self.BASE_URL) as response:
                self._cookies = response.cookies

        return self._session

    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def get_quote(self, symbol: str) -> dict | None:
        """
        Get live quote for a symbol.

        Args:
            symbol: NSE symbol (e.g., "RELIANCE")

        Returns:
            Quote data or None if unavailable
        """
        try:
            session = await self._get_session()
            url = f"{self.API_URL}/quote-equity?symbol={symbol}"

            async with session.get(url, cookies=self._cookies) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "symbol": symbol,
                        "last_price": Decimal(str(data.get("priceInfo", {}).get("lastPrice", 0))),
                        "change": Decimal(str(data.get("priceInfo", {}).get("change", 0))),
                        "change_pct": Decimal(str(data.get("priceInfo", {}).get("pChange", 0))),
                        "open": Decimal(str(data.get("priceInfo", {}).get("open", 0))),
                        "high": Decimal(
                            str(data.get("priceInfo", {}).get("intraDayHighLow", {}).get("max", 0))
                        ),
                        "low": Decimal(
                            str(data.get("priceInfo", {}).get("intraDayHighLow", {}).get("min", 0))
                        ),
                        "close": Decimal(str(data.get("priceInfo", {}).get("previousClose", 0))),
                        "volume": data.get("securityWiseDP", {}).get("quantityTraded", 0),
                    }
                else:
                    logger.warning("nse_quote_error", symbol=symbol, status=response.status)
                    return None

        except Exception as e:
            logger.error("nse_quote_error", symbol=symbol, error=str(e))
            return None

    async def get_historical_data(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> pd.DataFrame:
        """
        Get historical price data for a symbol.

        Args:
            symbol: NSE symbol
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with OHLCV data
        """
        try:
            session = await self._get_session()

            from_date = start_date.strftime("%d-%m-%Y")
            to_date = end_date.strftime("%d-%m-%Y")

            url = (
                f"{self.API_URL}/historical/cm/equity?symbol={symbol}&from={from_date}&to={to_date}"
            )

            async with session.get(url, cookies=self._cookies) as response:
                if response.status == 200:
                    data = await response.json()
                    records = data.get("data", [])

                    if not records:
                        return pd.DataFrame()

                    df = pd.DataFrame(records)
                    df["date"] = pd.to_datetime(df["CH_TIMESTAMP"])
                    df = df.rename(
                        columns={
                            "CH_OPENING_PRICE": "open",
                            "CH_TRADE_HIGH_PRICE": "high",
                            "CH_TRADE_LOW_PRICE": "low",
                            "CH_CLOSING_PRICE": "close",
                            "CH_TOT_TRADED_QTY": "volume",
                        }
                    )

                    return df[["date", "open", "high", "low", "close", "volume"]]

                else:
                    logger.warning("nse_historical_error", symbol=symbol, status=response.status)
                    return pd.DataFrame()

        except Exception as e:
            logger.error("nse_historical_error", symbol=symbol, error=str(e))
            return pd.DataFrame()

    async def get_index_constituents(self, index_name: str = "NIFTY 50") -> list[dict]:
        """
        Get constituents of an index.

        Args:
            index_name: Name of the index

        Returns:
            List of constituent stocks
        """
        try:
            session = await self._get_session()
            url = f"{self.API_URL}/equity-stockIndices?index={index_name.replace(' ', '%20')}"

            async with session.get(url, cookies=self._cookies) as response:
                if response.status == 200:
                    data = await response.json()
                    return [
                        {
                            "symbol": item.get("symbol"),
                            "name": item.get("companyName"),
                            "weight": item.get("indexWeight"),
                        }
                        for item in data.get("data", [])
                        if item.get("symbol")
                    ]
                else:
                    return []

        except Exception as e:
            logger.error("nse_index_error", index_name=index_name, error=str(e))
            return []

    async def get_market_status(self) -> dict:
        """
        Get current market status.

        Returns:
            Market status information
        """
        try:
            session = await self._get_session()
            url = f"{self.API_URL}/marketStatus"

            async with session.get(url, cookies=self._cookies) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "status": data.get("marketState", [{}])[0].get("marketStatus"),
                        "timestamp": datetime.now().isoformat(),
                    }
                else:
                    return {"status": "unknown"}

        except Exception as e:
            logger.error("nse_market_status_error", error=str(e))
            return {"status": "unknown"}

    def __del__(self):
        """Cleanup on deletion."""
        if self._session and not self._session.closed:
            asyncio.get_event_loop().run_until_complete(self.close())
