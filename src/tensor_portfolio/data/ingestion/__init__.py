"""
Data ingestion clients for external data sources.

Provides clients for fetching market data from:
- Yahoo Finance (stock prices)
- NSE (Indian stock data)
- AMFI (mutual fund NAVs)
- NSDL (FII/DII flows)
"""

from tensor_portfolio.data.ingestion.amfi_client import AMFIClient
from tensor_portfolio.data.ingestion.corporate_actions import CorporateActionsClient
from tensor_portfolio.data.ingestion.nsdl_client import NSDLClient
from tensor_portfolio.data.ingestion.nse_client import NSEClient
from tensor_portfolio.data.ingestion.yahoo_client import YahooFinanceClient

__all__ = [
    "YahooFinanceClient",
    "NSEClient",
    "AMFIClient",
    "NSDLClient",
    "CorporateActionsClient",
]
