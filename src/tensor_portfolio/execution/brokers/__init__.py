"""
Broker Adapters for Indian Stock Brokers.

Provides unified interface for:
- Zerodha (Kite Connect)
- Upstox (Upstox API v2)
- Groww (Limited support)

All adapters implement the BrokerAdapter abstract base class.
"""

from tensor_portfolio.execution.brokers.base import (
    BrokerAdapter,
    BrokerType,
    AuthToken,
    Holding,
    Position,
    Order,
    OrderType,
    OrderSide,
    OrderStatus,
    OrderResponse,
    MarketQuote,
    TransactionCost,
)
from tensor_portfolio.execution.brokers.zerodha import ZerodhaAdapter
from tensor_portfolio.execution.brokers.upstox import UpstoxAdapter
from tensor_portfolio.execution.brokers.groww import GrowwAdapter

__all__ = [
    "BrokerAdapter",
    "BrokerType",
    "AuthToken",
    "Holding",
    "Position",
    "Order",
    "OrderType",
    "OrderSide",
    "OrderStatus",
    "OrderResponse",
    "MarketQuote",
    "TransactionCost",
    "ZerodhaAdapter",
    "UpstoxAdapter",
    "GrowwAdapter",
]
