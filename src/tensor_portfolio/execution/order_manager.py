"""
Order Manager for Trade Execution.

Manages the lifecycle of orders:
- Order queuing and prioritization
- Execution tracking
- Partial fill handling
- Reconciliation
- Event logging

Provides a unified interface for executing trades across brokers.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional, Callable, Awaitable
from collections import deque
import asyncio

import structlog

from tensor_portfolio.execution.brokers.base import (
    BrokerAdapter,
    Order,
    OrderResponse,
    OrderStatus,
    OrderSide,
    Exchange,
)
from tensor_portfolio.execution.rebalancer import Trade, ExecutionPlan

logger = structlog.get_logger(__name__)


class OrderEventType(Enum):
    """Types of order events."""

    QUEUED = "queued"
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PARTIAL_FILL = "partial_fill"
    FILLED = "filled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    ERROR = "error"


@dataclass
class OrderEvent:
    """Event in order lifecycle."""

    event_type: OrderEventType
    order_id: str
    symbol: str
    timestamp: datetime
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "event_type": self.event_type.value,
            "order_id": self.order_id,
            "symbol": self.symbol,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details,
        }


@dataclass
class ManagedOrder:
    """Order being managed by the order manager."""

    trade: Trade
    order: Optional[Order] = None
    response: Optional[OrderResponse] = None
    status: OrderStatus = OrderStatus.PENDING
    submitted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    events: list[OrderEvent] = field(default_factory=list)
    retries: int = 0
    max_retries: int = 3

    @property
    def is_complete(self) -> bool:
        """Check if order is fully executed."""
        return self.status == OrderStatus.COMPLETE

    @property
    def is_terminal(self) -> bool:
        """Check if order is in terminal state."""
        return self.status in [
            OrderStatus.COMPLETE,
            OrderStatus.CANCELLED,
            OrderStatus.REJECTED,
        ]

    def add_event(self, event_type: OrderEventType, details: dict = None) -> None:
        """Add event to order history."""
        event = OrderEvent(
            event_type=event_type,
            order_id=self.response.order_id if self.response else "",
            symbol=self.trade.symbol,
            timestamp=datetime.now(),
            details=details or {},
        )
        self.events.append(event)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "trade": self.trade.to_dict(),
            "order_id": self.response.order_id if self.response else None,
            "status": self.status.value,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "retries": self.retries,
            "events": [e.to_dict() for e in self.events],
        }


@dataclass
class ExecutionReport:
    """Report of execution results."""

    total_orders: int
    completed_orders: int
    failed_orders: int
    partial_orders: int
    total_value_executed: Decimal
    total_fees: Decimal
    execution_start: datetime
    execution_end: Optional[datetime]
    orders: list[ManagedOrder]
    errors: list[str] = field(default_factory=list)

    @property
    def success_rate(self) -> float:
        """Percentage of orders successfully executed."""
        if self.total_orders == 0:
            return 0.0
        return self.completed_orders / self.total_orders * 100

    @property
    def duration_seconds(self) -> float:
        """Execution duration in seconds."""
        if not self.execution_end:
            return 0.0
        return (self.execution_end - self.execution_start).total_seconds()

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "total_orders": self.total_orders,
            "completed_orders": self.completed_orders,
            "failed_orders": self.failed_orders,
            "partial_orders": self.partial_orders,
            "total_value_executed": str(self.total_value_executed),
            "total_fees": str(self.total_fees),
            "execution_start": self.execution_start.isoformat(),
            "execution_end": self.execution_end.isoformat() if self.execution_end else None,
            "duration_seconds": self.duration_seconds,
            "success_rate": self.success_rate,
            "orders": [o.to_dict() for o in self.orders],
            "errors": self.errors,
        }


class OrderQueue:
    """Queue for managing order execution."""

    def __init__(self):
        """Initialize order queue."""
        self._queue: deque[ManagedOrder] = deque()
        self._processing: dict[str, ManagedOrder] = {}
        self._completed: list[ManagedOrder] = []

    def add(self, managed_order: ManagedOrder) -> None:
        """Add order to queue."""
        managed_order.add_event(OrderEventType.QUEUED)
        self._queue.append(managed_order)

    def get_next(self) -> Optional[ManagedOrder]:
        """Get next order from queue."""
        if self._queue:
            return self._queue.popleft()
        return None

    def mark_processing(self, order_id: str, managed_order: ManagedOrder) -> None:
        """Mark order as being processed."""
        self._processing[order_id] = managed_order

    def mark_complete(self, order_id: str) -> Optional[ManagedOrder]:
        """Mark order as complete and move to completed list."""
        if order_id in self._processing:
            managed_order = self._processing.pop(order_id)
            managed_order.completed_at = datetime.now()
            self._completed.append(managed_order)
            return managed_order
        return None

    def requeue(self, managed_order: ManagedOrder) -> None:
        """Requeue failed order for retry."""
        managed_order.retries += 1
        self._queue.appendleft(managed_order)

    @property
    def pending_count(self) -> int:
        """Number of pending orders."""
        return len(self._queue)

    @property
    def processing_count(self) -> int:
        """Number of orders being processed."""
        return len(self._processing)

    @property
    def completed_count(self) -> int:
        """Number of completed orders."""
        return len(self._completed)

    def get_all_orders(self) -> list[ManagedOrder]:
        """Get all orders (queued, processing, completed)."""
        return list(self._queue) + list(self._processing.values()) + self._completed


class OrderManager:
    """
    Manages order execution lifecycle.

    Handles:
    - Order queuing and execution
    - Status monitoring
    - Retry logic for failed orders
    - Execution reporting
    """

    def __init__(
        self,
        broker: BrokerAdapter,
        max_concurrent_orders: int = 5,
        order_check_interval: float = 1.0,
        max_retries: int = 3,
    ):
        """
        Initialize order manager.

        Args:
            broker: Broker adapter for execution
            max_concurrent_orders: Max orders to process simultaneously
            order_check_interval: Seconds between status checks
            max_retries: Maximum retry attempts for failed orders
        """
        self.broker = broker
        self.max_concurrent = max_concurrent_orders
        self.check_interval = order_check_interval
        self.max_retries = max_retries
        self.queue = OrderQueue()
        self._running = False
        self._callbacks: list[Callable[[OrderEvent], Awaitable[None]]] = []
        self.logger = logger.bind(component="OrderManager")

    def register_callback(
        self,
        callback: Callable[[OrderEvent], Awaitable[None]],
    ) -> None:
        """Register callback for order events."""
        self._callbacks.append(callback)

    async def _notify_callbacks(self, event: OrderEvent) -> None:
        """Notify all registered callbacks of an event."""
        for callback in self._callbacks:
            try:
                await callback(event)
            except Exception as e:
                self.logger.error("callback_error", error=str(e))

    async def execute_trades(
        self,
        trades: list[Trade],
        wait_for_completion: bool = True,
    ) -> ExecutionReport:
        """
        Execute a list of trades.

        Args:
            trades: List of trades to execute
            wait_for_completion: Wait for all orders to complete

        Returns:
            ExecutionReport with results
        """
        start_time = datetime.now()

        # Queue all trades
        for trade in trades:
            managed = ManagedOrder(
                trade=trade,
                max_retries=self.max_retries,
            )
            self.queue.add(managed)

        self.logger.info("trades_queued", count=len(trades))

        # Execute orders
        if wait_for_completion:
            await self._process_queue()

        # Generate report
        return self._generate_report(start_time)

    async def execute_plan(
        self,
        plan: ExecutionPlan,
        wait_between_phases: float = 5.0,
    ) -> ExecutionReport:
        """
        Execute an execution plan with phases.

        Args:
            plan: Execution plan with ordered phases
            wait_between_phases: Seconds to wait between phases

        Returns:
            ExecutionReport with results
        """
        start_time = datetime.now()
        all_managed: list[ManagedOrder] = []

        for phase_idx, phase in enumerate(plan.phases):
            self.logger.info(
                "executing_phase",
                phase=phase_idx + 1,
                total_phases=plan.total_phases,
                orders=len(phase),
            )

            # Queue phase orders
            phase_managed = []
            for trade in phase:
                managed = ManagedOrder(
                    trade=trade,
                    max_retries=self.max_retries,
                )
                self.queue.add(managed)
                phase_managed.append(managed)

            # Process phase
            await self._process_queue()
            all_managed.extend(phase_managed)

            # Wait before next phase
            if phase_idx < len(plan.phases) - 1:
                await asyncio.sleep(wait_between_phases)

        # Generate report
        return self._generate_report(start_time, all_managed)

    async def _process_queue(self) -> None:
        """Process all orders in queue."""
        self._running = True

        while self._running and (
            self.queue.pending_count > 0 or self.queue.processing_count > 0
        ):
            # Submit new orders up to max concurrent
            while (
                self.queue.pending_count > 0
                and self.queue.processing_count < self.max_concurrent
            ):
                managed = self.queue.get_next()
                if managed:
                    await self._submit_order(managed)

            # Check status of processing orders
            await self._check_processing_orders()

            # Brief pause
            await asyncio.sleep(self.check_interval)

        self._running = False

    async def _submit_order(self, managed: ManagedOrder) -> None:
        """Submit a single order to broker."""
        try:
            # Convert trade to order
            order = managed.trade.to_order()
            managed.order = order
            managed.submitted_at = datetime.now()

            # Submit to broker
            response = await self.broker.place_order(order)
            managed.response = response
            managed.status = response.status

            self.queue.mark_processing(response.order_id, managed)

            # Record event
            managed.add_event(
                OrderEventType.SUBMITTED,
                {"order_id": response.order_id},
            )

            self.logger.info(
                "order_submitted",
                order_id=response.order_id,
                symbol=order.symbol,
                side=order.side.value,
                quantity=order.quantity,
            )

            await self._notify_callbacks(managed.events[-1])

        except Exception as e:
            managed.status = OrderStatus.REJECTED
            managed.add_event(
                OrderEventType.ERROR,
                {"error": str(e)},
            )

            self.logger.error(
                "order_submit_failed",
                symbol=managed.trade.symbol,
                error=str(e),
            )

            # Retry if possible
            if managed.retries < managed.max_retries:
                self.queue.requeue(managed)
            else:
                managed.add_event(
                    OrderEventType.REJECTED,
                    {"reason": f"Max retries exceeded: {e}"},
                )

    async def _check_processing_orders(self) -> None:
        """Check status of orders being processed."""
        orders_to_complete = []

        for order_id, managed in list(self.queue._processing.items()):
            try:
                response = await self.broker.get_order_status(order_id)
                managed.response = response
                managed.status = response.status

                if response.status == OrderStatus.COMPLETE:
                    managed.add_event(
                        OrderEventType.FILLED,
                        {
                            "filled_quantity": response.filled_quantity,
                            "average_price": str(response.average_price),
                        },
                    )
                    orders_to_complete.append(order_id)

                    self.logger.info(
                        "order_filled",
                        order_id=order_id,
                        symbol=response.symbol,
                        quantity=response.filled_quantity,
                        price=str(response.average_price),
                    )

                elif response.status == OrderStatus.REJECTED:
                    managed.add_event(
                        OrderEventType.REJECTED,
                        {"reason": response.rejection_reason},
                    )
                    orders_to_complete.append(order_id)

                    self.logger.warning(
                        "order_rejected",
                        order_id=order_id,
                        reason=response.rejection_reason,
                    )

                elif response.status == OrderStatus.CANCELLED:
                    managed.add_event(OrderEventType.CANCELLED)
                    orders_to_complete.append(order_id)

                elif response.status == OrderStatus.PARTIALLY_FILLED:
                    managed.add_event(
                        OrderEventType.PARTIAL_FILL,
                        {"filled_quantity": response.filled_quantity},
                    )

            except Exception as e:
                self.logger.error(
                    "status_check_failed",
                    order_id=order_id,
                    error=str(e),
                )

        # Complete orders
        for order_id in orders_to_complete:
            managed = self.queue.mark_complete(order_id)
            if managed and managed.events:
                await self._notify_callbacks(managed.events[-1])

    def _generate_report(
        self,
        start_time: datetime,
        orders: Optional[list[ManagedOrder]] = None,
    ) -> ExecutionReport:
        """Generate execution report."""
        all_orders = orders or self.queue.get_all_orders()

        completed = sum(1 for o in all_orders if o.status == OrderStatus.COMPLETE)
        failed = sum(1 for o in all_orders if o.status == OrderStatus.REJECTED)
        partial = sum(1 for o in all_orders if o.status == OrderStatus.PARTIALLY_FILLED)

        total_value = sum(
            o.response.filled_quantity * (o.response.average_price or Decimal("0"))
            for o in all_orders
            if o.response and o.response.filled_quantity > 0
        )

        total_fees = sum(
            o.trade.transaction_cost.total
            for o in all_orders
            if o.status == OrderStatus.COMPLETE
        )

        errors = [
            e.details.get("error") or e.details.get("reason")
            for o in all_orders
            for e in o.events
            if e.event_type in [OrderEventType.ERROR, OrderEventType.REJECTED]
        ]

        return ExecutionReport(
            total_orders=len(all_orders),
            completed_orders=completed,
            failed_orders=failed,
            partial_orders=partial,
            total_value_executed=total_value,
            total_fees=total_fees,
            execution_start=start_time,
            execution_end=datetime.now(),
            orders=all_orders,
            errors=[e for e in errors if e],
        )

    async def cancel_all_pending(self) -> int:
        """
        Cancel all pending and open orders.

        Returns:
            Number of orders cancelled
        """
        cancelled = 0

        for order_id, managed in list(self.queue._processing.items()):
            try:
                success = await self.broker.cancel_order(order_id)
                if success:
                    managed.status = OrderStatus.CANCELLED
                    managed.add_event(OrderEventType.CANCELLED)
                    self.queue.mark_complete(order_id)
                    cancelled += 1
            except Exception as e:
                self.logger.error(
                    "cancel_failed",
                    order_id=order_id,
                    error=str(e),
                )

        self.logger.info("orders_cancelled", count=cancelled)
        return cancelled

    def stop(self) -> None:
        """Stop processing queue."""
        self._running = False

    async def get_status(self) -> dict:
        """Get current manager status."""
        return {
            "running": self._running,
            "pending_orders": self.queue.pending_count,
            "processing_orders": self.queue.processing_count,
            "completed_orders": self.queue.completed_count,
            "broker": self.broker.broker_type.value,
            "broker_authenticated": self.broker.is_authenticated,
        }
