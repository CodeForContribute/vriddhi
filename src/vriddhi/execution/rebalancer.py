"""
Portfolio Rebalancing Engine.

Generates optimal trades to move from current allocation to target,
considering:
- Transaction costs (brokerage, STT, stamp duty)
- Tax implications (STCG/LTCG)
- Lot sizes
- Minimum trade thresholds
- Circuit limits and liquidity

Supports tax-aware rebalancing to minimize tax drag.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum

import structlog

from vriddhi.tax import rules
from vriddhi.tax.types import SecurityTaxCategory
from vriddhi.execution.brokers.base import (
    Exchange,
    Holding,
    Order,
    OrderSide,
    OrderType,
    ProductType,
    TransactionCost,
)

logger = structlog.get_logger(__name__)


class TradeReason(Enum):
    """Reason for trade generation."""

    REBALANCE = "rebalance"
    NEW_INVESTMENT = "new_investment"
    WITHDRAWAL = "withdrawal"
    TAX_HARVESTING = "tax_harvesting"
    DIVIDEND_REINVESTMENT = "dividend_reinvestment"


@dataclass
class Trade:
    """A proposed trade."""

    symbol: str
    exchange: Exchange
    side: OrderSide
    quantity: int
    price: Decimal
    value: Decimal
    reason: TradeReason
    current_weight: Decimal
    target_weight: Decimal
    weight_change: Decimal
    transaction_cost: TransactionCost
    tax_impact: Decimal | None = None
    is_ltcg: bool | None = None
    priority: int = 0  # Higher = execute first
    notes: list[str] = field(default_factory=list)

    @property
    def net_value(self) -> Decimal:
        """Value after transaction costs."""
        if self.side == OrderSide.BUY:
            return self.value + self.transaction_cost.total
        else:
            return self.value - self.transaction_cost.total

    def to_order(self, product: ProductType = ProductType.CNC) -> Order:
        """Convert to Order for execution."""
        return Order(
            symbol=self.symbol,
            exchange=self.exchange,
            order_type=OrderType.MARKET,
            side=self.side,
            quantity=self.quantity,
            product=product,
            price=None,  # Market order
            tag=f"rebal_{self.reason.value}",
        )

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "symbol": self.symbol,
            "exchange": self.exchange.value,
            "side": self.side.value,
            "quantity": self.quantity,
            "price": str(self.price),
            "value": str(self.value),
            "reason": self.reason.value,
            "current_weight": str(self.current_weight),
            "target_weight": str(self.target_weight),
            "weight_change": str(self.weight_change),
            "transaction_cost": self.transaction_cost.to_dict(),
            "tax_impact": str(self.tax_impact) if self.tax_impact else None,
            "is_ltcg": self.is_ltcg,
            "priority": self.priority,
            "notes": self.notes,
        }


@dataclass
class RebalanceConstraints:
    """Constraints for rebalancing."""

    # Minimum trade value (ignore smaller trades)
    min_trade_value: Decimal = Decimal("1000")

    # Maximum single trade as % of portfolio
    max_trade_percent: Decimal = Decimal("10")

    # Tolerance band (no trade if within band)
    tolerance_percent: Decimal = Decimal("1")

    # Minimum holding quantity after sell
    min_holding_quantity: int = 1

    # Maximum number of trades in single rebalance
    max_trades: int = 20

    # Consider tax impact
    tax_aware: bool = True

    # Avoid selling positions close to LTCG threshold
    avoid_near_ltcg: bool = True
    near_ltcg_days: int = 30  # Days before LTCG

    # Cash buffer to maintain
    cash_buffer_percent: Decimal = Decimal("2")

    # Round to lot sizes
    use_lot_sizes: bool = True


@dataclass
class RebalancePlan:
    """Complete rebalancing plan."""

    trades: list[Trade]
    total_buy_value: Decimal
    total_sell_value: Decimal
    net_cash_flow: Decimal
    total_transaction_cost: Decimal
    estimated_tax: Decimal
    turnover: Decimal
    turnover_percent: Decimal
    portfolio_value: Decimal
    target_weights: dict[str, Decimal]
    current_weights: dict[str, Decimal]
    post_rebalance_weights: dict[str, Decimal]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "trades": [t.to_dict() for t in self.trades],
            "trade_count": len(self.trades),
            "total_buy_value": str(self.total_buy_value),
            "total_sell_value": str(self.total_sell_value),
            "net_cash_flow": str(self.net_cash_flow),
            "total_transaction_cost": str(self.total_transaction_cost),
            "estimated_tax": str(self.estimated_tax),
            "turnover": str(self.turnover),
            "turnover_percent": str(self.turnover_percent),
            "portfolio_value": str(self.portfolio_value),
            "target_weights": {k: str(v) for k, v in self.target_weights.items()},
            "current_weights": {k: str(v) for k, v in self.current_weights.items()},
            "post_rebalance_weights": {k: str(v) for k, v in self.post_rebalance_weights.items()},
            "warnings": self.warnings,
        }


@dataclass
class ExecutionPlan:
    """Ordered execution plan for trades."""

    phases: list[list[Trade]]  # Grouped by execution phase
    total_phases: int
    estimated_duration_minutes: int
    sell_first: bool
    notes: list[str] = field(default_factory=list)

    def get_all_trades(self) -> list[Trade]:
        """Get flattened list of all trades."""
        return [trade for phase in self.phases for trade in phase]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "phases": [[t.to_dict() for t in phase] for phase in self.phases],
            "total_phases": self.total_phases,
            "estimated_duration_minutes": self.estimated_duration_minutes,
            "sell_first": self.sell_first,
            "notes": self.notes,
        }


class Rebalancer:
    """
    Portfolio rebalancing engine.

    Generates optimal trades to move from current to target allocation
    while minimizing costs and tax impact.
    """

    # Default lot sizes for F&O stocks (approximate)
    DEFAULT_LOT_SIZES = {
        "RELIANCE": 250,
        "TCS": 150,
        "HDFCBANK": 550,
        "INFY": 300,
        "ICICIBANK": 700,
        "HINDUNILVR": 300,
        "ITC": 1600,
        "SBIN": 750,
        "BHARTIARTL": 475,
        "KOTAKBANK": 400,
        "LT": 75,
        "AXISBANK": 600,
        "BAJFINANCE": 125,
    }

    def __init__(
        self,
        constraints: RebalanceConstraints | None = None,
        lot_sizes: dict[str, int] | None = None,
    ):
        """
        Initialize rebalancer.

        Args:
            constraints: Rebalancing constraints
            lot_sizes: Custom lot sizes by symbol
        """
        self.constraints = constraints or RebalanceConstraints()
        self.lot_sizes = lot_sizes or self.DEFAULT_LOT_SIZES
        self.logger = logger.bind(component="Rebalancer")

    def generate_rebalance_plan(
        self,
        holdings: list[Holding],
        target_weights: dict[str, Decimal],
        current_prices: dict[str, Decimal],
        available_cash: Decimal = Decimal("0"),
        portfolio_value: Decimal | None = None,
        holding_dates: dict[str, date] | None = None,
    ) -> RebalancePlan:
        """
        Generate rebalancing trades.

        Args:
            holdings: Current holdings
            target_weights: Target weights by symbol
            current_prices: Current prices by symbol
            available_cash: Available cash for investment
            portfolio_value: Total portfolio value (calculated if not provided)
            holding_dates: Purchase dates for tax calculation

        Returns:
            RebalancePlan with all trades
        """
        holding_dates = holding_dates or {}

        # Calculate portfolio value
        holdings_value = sum(
            h.quantity * current_prices.get(h.symbol, h.last_price) for h in holdings
        )

        if portfolio_value is None:
            portfolio_value = holdings_value + available_cash

        if portfolio_value <= 0:
            raise ValueError("Portfolio value must be positive")

        # Calculate current weights
        current_weights = {}
        holdings_map = {}
        for h in holdings:
            price = current_prices.get(h.symbol, h.last_price)
            value = h.quantity * price
            weight = value / portfolio_value
            current_weights[h.symbol] = weight
            holdings_map[h.symbol] = h

        # Add cash weight
        available_cash / portfolio_value

        # Generate trades
        trades = []
        warnings = []

        # Get all symbols (union of current and target)
        all_symbols = set(current_weights.keys()) | set(target_weights.keys())

        for symbol in all_symbols:
            current = current_weights.get(symbol, Decimal("0"))
            target = target_weights.get(symbol, Decimal("0"))
            weight_diff = target - current

            # Skip if within tolerance
            if abs(weight_diff) < self.constraints.tolerance_percent / 100:
                continue

            price = current_prices.get(symbol)
            if not price or price <= 0:
                warnings.append(f"No price available for {symbol}, skipping")
                continue

            # Calculate trade value and quantity
            trade_value = abs(weight_diff) * portfolio_value
            trade_quantity = int(trade_value / price)

            # Apply lot size rounding
            if self.constraints.use_lot_sizes and symbol in self.lot_sizes:
                lot_size = self.lot_sizes[symbol]
                trade_quantity = (trade_quantity // lot_size) * lot_size

            # Skip if trade too small
            actual_value = trade_quantity * price
            if actual_value < self.constraints.min_trade_value:
                continue

            # Determine side
            if weight_diff > 0:
                side = OrderSide.BUY
            else:
                side = OrderSide.SELL
                # Check if we have enough to sell
                holding = holdings_map.get(symbol)
                if holding:
                    max_sell = holding.quantity - self.constraints.min_holding_quantity
                    trade_quantity = min(trade_quantity, max(0, max_sell))
                else:
                    continue  # Can't sell what we don't have

            if trade_quantity <= 0:
                continue

            # Calculate transaction cost
            tx_cost = TransactionCost.calculate(
                actual_value,
                side,
                ProductType.CNC,
            )

            # Calculate tax impact for sells
            tax_impact = None
            is_ltcg = None
            if side == OrderSide.SELL:
                purchase_date = holding_dates.get(symbol)
                if purchase_date:
                    is_ltcg = rules.is_long_term(
                        SecurityTaxCategory.LISTED_EQUITY, purchase_date, date.today()
                    )

                    # Check if near LTCG threshold
                    if self.constraints.avoid_near_ltcg and not is_ltcg:
                        days_to_ltcg = rules.days_until_long_term(
                            SecurityTaxCategory.LISTED_EQUITY, purchase_date, date.today()
                        )
                        if days_to_ltcg is not None and (
                            days_to_ltcg <= self.constraints.near_ltcg_days
                        ):
                            warnings.append(
                                f"{symbol}: {days_to_ltcg} days to LTCG. Consider waiting."
                            )

                    # Estimate tax (simplified)
                    holding = holdings_map.get(symbol)
                    if holding:
                        gain = (price - holding.average_price) * trade_quantity
                        if gain > 0:
                            rate = (
                                rules.equity_ltcg_rate(date.today())
                                if is_ltcg
                                else rules.equity_stcg_rate(date.today())
                            )
                            tax_impact = gain * rate

            trade = Trade(
                symbol=symbol,
                exchange=holdings_map.get(
                    symbol,
                    Holding(
                        symbol=symbol,
                        isin="",
                        exchange=Exchange.NSE,
                        quantity=0,
                        average_price=Decimal("0"),
                        last_price=price,
                        pnl=Decimal("0"),
                        pnl_percent=Decimal("0"),
                        day_change=Decimal("0"),
                        day_change_percent=Decimal("0"),
                        invested_value=Decimal("0"),
                        current_value=Decimal("0"),
                    ),
                ).exchange,
                side=side,
                quantity=trade_quantity,
                price=price,
                value=actual_value,
                reason=TradeReason.REBALANCE,
                current_weight=current,
                target_weight=target,
                weight_change=weight_diff,
                transaction_cost=tx_cost,
                tax_impact=tax_impact,
                is_ltcg=is_ltcg,
            )

            trades.append(trade)

        # Limit number of trades
        if len(trades) > self.constraints.max_trades:
            # Sort by absolute weight change and take top N
            trades.sort(key=lambda t: abs(t.weight_change), reverse=True)
            trades = trades[: self.constraints.max_trades]
            warnings.append(f"Trade count limited to {self.constraints.max_trades}")

        # Calculate totals
        total_buy = sum(t.value for t in trades if t.side == OrderSide.BUY)
        total_sell = sum(t.value for t in trades if t.side == OrderSide.SELL)
        net_cash = total_sell - total_buy
        total_cost = sum(t.transaction_cost.total for t in trades)
        total_tax = sum(t.tax_impact or Decimal("0") for t in trades)
        turnover = total_buy + total_sell
        turnover_pct = (turnover / portfolio_value * 100).quantize(Decimal("0.01"))

        # Calculate post-rebalance weights
        post_weights = current_weights.copy()
        for trade in trades:
            if trade.side == OrderSide.BUY:
                post_weights[trade.symbol] = (
                    post_weights.get(trade.symbol, Decimal("0")) + trade.value / portfolio_value
                )
            else:
                post_weights[trade.symbol] = (
                    post_weights.get(trade.symbol, Decimal("0")) - trade.value / portfolio_value
                )

        return RebalancePlan(
            trades=trades,
            total_buy_value=total_buy,
            total_sell_value=total_sell,
            net_cash_flow=net_cash,
            total_transaction_cost=total_cost,
            estimated_tax=total_tax,
            turnover=turnover,
            turnover_percent=turnover_pct,
            portfolio_value=portfolio_value,
            target_weights=target_weights,
            current_weights=current_weights,
            post_rebalance_weights=post_weights,
            warnings=warnings,
        )

    def optimize_execution_order(
        self,
        plan: RebalancePlan,
        available_cash: Decimal,
    ) -> ExecutionPlan:
        """
        Optimize trade execution order.

        Determines whether to sell first (to generate cash) or buy first.

        Args:
            plan: Rebalancing plan
            available_cash: Current available cash

        Returns:
            ExecutionPlan with ordered phases
        """
        # Separate buys and sells
        buys = [t for t in plan.trades if t.side == OrderSide.BUY]
        sells = [t for t in plan.trades if t.side == OrderSide.SELL]

        # Sort by value (larger trades first for efficiency)
        buys.sort(key=lambda t: t.value, reverse=True)
        sells.sort(key=lambda t: t.value, reverse=True)

        # Determine if we need to sell first
        total_buy = sum(t.value for t in buys)
        sell_first = available_cash < total_buy

        phases = []
        notes = []

        if sell_first:
            notes.append("Executing sells first to generate cash for buys")

            # Phase 1: Sells
            if sells:
                phases.append(sells)

            # Phase 2: Buys
            if buys:
                phases.append(buys)
        else:
            notes.append("Sufficient cash available, executing buys first")

            # Phase 1: Buys (prioritize)
            if buys:
                phases.append(buys)

            # Phase 2: Sells
            if sells:
                phases.append(sells)

        # Estimate duration (1 minute per trade for market orders)
        total_trades = len(plan.trades)
        estimated_duration = max(total_trades * 1, 5)

        return ExecutionPlan(
            phases=phases,
            total_phases=len(phases),
            estimated_duration_minutes=estimated_duration,
            sell_first=sell_first,
            notes=notes,
        )

    def generate_new_investment_trades(
        self,
        investment_amount: Decimal,
        target_weights: dict[str, Decimal],
        current_prices: dict[str, Decimal],
    ) -> list[Trade]:
        """
        Generate trades for new investment.

        Args:
            investment_amount: Amount to invest
            target_weights: Target weights by symbol
            current_prices: Current prices by symbol

        Returns:
            List of buy trades
        """
        trades = []

        for symbol, weight in target_weights.items():
            if weight <= 0:
                continue

            price = current_prices.get(symbol)
            if not price or price <= 0:
                continue

            # Calculate allocation
            allocation = investment_amount * weight
            quantity = int(allocation / price)

            # Apply lot size
            if self.constraints.use_lot_sizes and symbol in self.lot_sizes:
                lot_size = self.lot_sizes[symbol]
                quantity = (quantity // lot_size) * lot_size

            if quantity <= 0:
                continue

            actual_value = quantity * price

            tx_cost = TransactionCost.calculate(
                actual_value,
                OrderSide.BUY,
                ProductType.CNC,
            )

            trade = Trade(
                symbol=symbol,
                exchange=Exchange.NSE,
                side=OrderSide.BUY,
                quantity=quantity,
                price=price,
                value=actual_value,
                reason=TradeReason.NEW_INVESTMENT,
                current_weight=Decimal("0"),
                target_weight=weight,
                weight_change=weight,
                transaction_cost=tx_cost,
            )
            trades.append(trade)

        return trades

    def generate_withdrawal_trades(
        self,
        withdrawal_amount: Decimal,
        holdings: list[Holding],
        current_prices: dict[str, Decimal],
        prefer_ltcg: bool = True,
        holding_dates: dict[str, date] | None = None,
    ) -> list[Trade]:
        """
        Generate trades for withdrawal.

        Args:
            withdrawal_amount: Amount to withdraw
            holdings: Current holdings
            current_prices: Current prices
            prefer_ltcg: Prefer selling LTCG positions
            holding_dates: Purchase dates for LTCG calculation

        Returns:
            List of sell trades
        """
        holding_dates = holding_dates or {}
        trades = []
        remaining = withdrawal_amount

        # Sort holdings by preference
        def sort_key(h: Holding) -> tuple:
            purchase_date = holding_dates.get(h.symbol)
            is_ltcg = False
            if purchase_date:
                is_ltcg = rules.is_long_term(
                    SecurityTaxCategory.LISTED_EQUITY, purchase_date, date.today()
                )

            # Prefer: LTCG first (if prefer_ltcg), then by value
            price = current_prices.get(h.symbol, h.last_price)
            value = h.quantity * price

            if prefer_ltcg:
                return (not is_ltcg, -value)
            else:
                return (-value,)

        sorted_holdings = sorted(holdings, key=sort_key)

        for holding in sorted_holdings:
            if remaining <= 0:
                break

            price = current_prices.get(holding.symbol, holding.last_price)
            if price <= 0:
                continue

            # Calculate how much to sell
            holding_value = holding.quantity * price
            sell_value = min(holding_value, remaining)
            quantity = int(sell_value / price)

            # Ensure minimum holding
            quantity = min(quantity, holding.quantity - self.constraints.min_holding_quantity)
            if quantity <= 0:
                continue

            actual_value = quantity * price

            tx_cost = TransactionCost.calculate(
                actual_value,
                OrderSide.SELL,
                ProductType.CNC,
            )

            # Calculate tax
            purchase_date = holding_dates.get(holding.symbol)
            is_ltcg = False
            tax_impact = None
            if purchase_date:
                is_ltcg = rules.is_long_term(
                    SecurityTaxCategory.LISTED_EQUITY, purchase_date, date.today()
                )
                gain = (price - holding.average_price) * quantity
                if gain > 0:
                    tax_impact = gain * (
                        rules.equity_ltcg_rate(date.today())
                        if is_ltcg
                        else rules.equity_stcg_rate(date.today())
                    )

            trade = Trade(
                symbol=holding.symbol,
                exchange=holding.exchange,
                side=OrderSide.SELL,
                quantity=quantity,
                price=price,
                value=actual_value,
                reason=TradeReason.WITHDRAWAL,
                current_weight=Decimal("0"),  # Not applicable
                target_weight=Decimal("0"),
                weight_change=Decimal("0"),
                transaction_cost=tx_cost,
                tax_impact=tax_impact,
                is_ltcg=is_ltcg,
            )
            trades.append(trade)

            remaining -= actual_value

        return trades
