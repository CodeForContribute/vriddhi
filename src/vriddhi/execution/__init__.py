"""
Execution Layer for Portfolio Management.

Provides broker integration, trade generation, and order management:
- Abstract broker interface with adapters for Indian brokers
- Tax-aware rebalancing engine
- Order lifecycle management
- Transaction cost modeling

Supported Brokers:
- Zerodha (Kite Connect API)
- Upstox (Upstox API v2)
- Groww (Limited API support)

Key Features:
- Unified broker interface
- Lot size and circuit limit handling
- SEBI-compliant order validation
- Tax-aware trade generation
- Real-time order tracking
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
from vriddhi.execution.order_manager import (
    ExecutionReport,
    OrderEvent,
    OrderManager,
    OrderQueue,
)
from vriddhi.execution.rebalancer import (
    ExecutionPlan,
    RebalanceConstraints,
    RebalancePlan,
    Rebalancer,
    Trade,
)

__all__ = [
    # Broker Base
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
    # Broker Adapters
    "ZerodhaAdapter",
    "UpstoxAdapter",
    "GrowwAdapter",
    # Rebalancer
    "Rebalancer",
    "RebalanceConstraints",
    "Trade",
    "RebalancePlan",
    "ExecutionPlan",
    # Order Manager
    "OrderManager",
    "OrderQueue",
    "OrderEvent",
    "ExecutionReport",
]
