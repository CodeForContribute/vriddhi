"""
Broker Adapters for Indian Stock Brokers.

Provides unified interface for:
- Zerodha (Kite Connect)
- Upstox (Upstox API v2)
- Groww (Limited support)

All adapters implement the BrokerAdapter abstract base class.
"""

from vriddhi.execution.brokers.base import (
    AuthToken,
    BrokerAdapter,
    BrokerType,
    Holding,
    MarketQuote,
    Order,
    OrderResponse,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    TransactionCost,
)
from vriddhi.execution.brokers.groww import GrowwAdapter
from vriddhi.execution.brokers.upstox import UpstoxAdapter
from vriddhi.execution.brokers.zerodha import ZerodhaAdapter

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
