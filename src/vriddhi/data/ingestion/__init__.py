"""
Data ingestion clients for external data sources.

Provides clients for fetching market data from:
- Yahoo Finance (stock prices)
- NSE (Indian stock data)
- AMFI (mutual fund NAVs)
- NSDL (FII/DII flows)
"""

from vriddhi.data.ingestion.amfi_client import AMFIClient
from vriddhi.data.ingestion.corporate_actions import CorporateActionsClient
from vriddhi.data.ingestion.nsdl_client import NSDLClient
from vriddhi.data.ingestion.nse_client import NSEClient
from vriddhi.data.ingestion.yahoo_client import YahooFinanceClient

__all__ = [
    "YahooFinanceClient",
    "NSEClient",
    "AMFIClient",
    "NSDLClient",
    "CorporateActionsClient",
]
