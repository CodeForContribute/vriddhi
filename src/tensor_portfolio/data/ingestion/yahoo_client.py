"""
Yahoo Finance data client.

Fetches stock price data from Yahoo Finance using yfinance library.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional
import asyncio

import structlog
import yfinance as yf
import pandas as pd

logger = structlog.get_logger(__name__)


class YahooFinanceClient:
    """
    Client for fetching data from Yahoo Finance.

    Uses the yfinance library to fetch:
    - Historical price data (OHLCV)
    - Current quotes
    - Company info
    """

    def __init__(self):
        """Initialize the Yahoo Finance client."""
        self._session = None

    def get_historical_prices(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        interval: str = "1d",
    ) -> pd.DataFrame:
        """
        Get historical price data for a symbol.

        Args:
            symbol: Stock symbol (e.g., "RELIANCE.NS" for NSE)
            start_date: Start date for historical data
            end_date: End date for historical data
            interval: Data interval (1d, 1wk, 1mo)

        Returns:
            DataFrame with OHLCV data
        """
        if start_date is None:
            start_date = date.today() - timedelta(days=365)
        if end_date is None:
            end_date = date.today()

        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(
                start=start_date.isoformat(),
                end=end_date.isoformat(),
                interval=interval,
            )

            if df.empty:
                logger.warning("no_data_returned", symbol=symbol)
                return pd.DataFrame()

            # Standardize column names
            df = df.rename(columns={
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Close": "close",
                "Volume": "volume",
                "Adj Close": "adj_close",
            })

            df.index.name = "date"
            return df.reset_index()

        except Exception as e:
            logger.error("yahoo_fetch_error", symbol=symbol, error=str(e))
            return pd.DataFrame()

    def get_current_price(self, symbol: str) -> Optional[Decimal]:
        """
        Get current price for a symbol.

        Args:
            symbol: Stock symbol

        Returns:
            Current price or None if unavailable
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.fast_info
            price = info.get("lastPrice") or info.get("regularMarketPrice")
            return Decimal(str(price)) if price else None
        except Exception as e:
            logger.error("yahoo_price_error", symbol=symbol, error=str(e))
            return None

    def get_batch_prices(
        self,
        symbols: list[str],
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> dict[str, pd.DataFrame]:
        """
        Get historical prices for multiple symbols.

        Args:
            symbols: List of stock symbols
            start_date: Start date
            end_date: End date

        Returns:
            Dictionary mapping symbols to DataFrames
        """
        results = {}

        if start_date is None:
            start_date = date.today() - timedelta(days=30)
        if end_date is None:
            end_date = date.today()

        try:
            # Download all at once for efficiency
            data = yf.download(
                symbols,
                start=start_date.isoformat(),
                end=end_date.isoformat(),
                group_by="ticker",
                progress=False,
            )

            for symbol in symbols:
                try:
                    if len(symbols) == 1:
                        df = data.copy()
                    else:
                        df = data[symbol].copy()

                    if df.empty:
                        continue

                    df = df.rename(columns={
                        "Open": "open",
                        "High": "high",
                        "Low": "low",
                        "Close": "close",
                        "Volume": "volume",
                        "Adj Close": "adj_close",
                    })
                    df.index.name = "date"
                    results[symbol] = df.reset_index()

                except Exception as e:
                    logger.warning("batch_symbol_error", symbol=symbol, error=str(e))

        except Exception as e:
            logger.error("yahoo_batch_error", error=str(e))

        return results

    def get_company_info(self, symbol: str) -> dict:
        """
        Get company information for a symbol.

        Args:
            symbol: Stock symbol

        Returns:
            Dictionary with company info
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            return {
                "name": info.get("longName") or info.get("shortName"),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "market_cap": info.get("marketCap"),
                "currency": info.get("currency"),
                "exchange": info.get("exchange"),
            }
        except Exception as e:
            logger.error("yahoo_info_error", symbol=symbol, error=str(e))
            return {}

    async def get_historical_prices_async(
        self,
        symbol: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """Async wrapper for get_historical_prices."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.get_historical_prices(symbol, start_date, end_date)
        )

    async def get_batch_prices_async(
        self,
        symbols: list[str],
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> dict[str, pd.DataFrame]:
        """Async wrapper for get_batch_prices."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.get_batch_prices(symbols, start_date, end_date)
        )
