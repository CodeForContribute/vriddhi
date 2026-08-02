"""
Tax-Aware Portfolio Optimizer.

Integrates tax considerations into portfolio optimization and rebalancing
decisions. Modifies the objective function to account for tax costs of
trades and prefers tax-efficient strategies.

Key Features:
- Tax cost estimation for proposed trades
- Preference for LTCG over STCG positions
- Optimal utilization of Rs 1.25 lakh LTCG exemption
- Tax-loss harvesting integration
- Wash sale avoidance (not required in India but available)
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import structlog

from vriddhi.tax import rules
from vriddhi.tax.classification import SecurityTaxCategory, TaxClassifier, TaxType
from vriddhi.tax.fifo import FIFOEngine
from vriddhi.tax.harvesting import HarvestingSummary, TaxHarvester
from vriddhi.tax.lot_tracker import TaxLot, TaxLotTracker

logger = structlog.get_logger(__name__)


@dataclass
class TradeTaxImpact:
    """Tax impact of a proposed trade."""

    security_id: str
    symbol: str
    trade_type: str  # "BUY" or "SELL"
    quantity: Decimal
    price: Decimal
    gross_proceeds: Decimal
    cost_basis: Decimal
    capital_gain: Decimal
    tax_type: TaxType | None
    estimated_tax: Decimal
    after_tax_proceeds: Decimal
    lots_affected: list[str]
    is_ltcg: bool
    holding_period_days: int | None
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "security_id": self.security_id,
            "symbol": self.symbol,
            "trade_type": self.trade_type,
            "quantity": str(self.quantity),
            "price": str(self.price),
            "gross_proceeds": str(self.gross_proceeds),
            "cost_basis": str(self.cost_basis),
            "capital_gain": str(self.capital_gain),
            "tax_type": self.tax_type.value if self.tax_type else None,
            "estimated_tax": str(self.estimated_tax),
            "after_tax_proceeds": str(self.after_tax_proceeds),
            "lots_affected": self.lots_affected,
            "is_ltcg": self.is_ltcg,
            "holding_period_days": self.holding_period_days,
            "notes": self.notes,
        }


@dataclass
class TaxOptimizationResult:
    """Result of tax-aware portfolio optimization."""

    original_trades: list[dict]
    optimized_trades: list[dict]
    trade_impacts: list[TradeTaxImpact]
    total_tax_cost: Decimal
    tax_savings_vs_naive: Decimal
    ltcg_exemption_utilized: Decimal
    ltcg_exemption_remaining: Decimal
    harvest_opportunities_used: list[str]
    recommendations: list[str]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "original_trades": self.original_trades,
            "optimized_trades": self.optimized_trades,
            "trade_impacts": [t.to_dict() for t in self.trade_impacts],
            "total_tax_cost": str(self.total_tax_cost),
            "tax_savings_vs_naive": str(self.tax_savings_vs_naive),
            "ltcg_exemption_utilized": str(self.ltcg_exemption_utilized),
            "ltcg_exemption_remaining": str(self.ltcg_exemption_remaining),
            "harvest_opportunities_used": self.harvest_opportunities_used,
            "recommendations": self.recommendations,
        }


class TaxAwareOptimizer:
    """
    Tax-aware portfolio optimizer.

    Integrates tax considerations into portfolio optimization:
    1. Estimates tax cost of each proposed trade
    2. Modifies objective to minimize after-tax return erosion
    3. Optimally utilizes LTCG exemption
    4. Suggests tax-loss harvesting opportunities
    5. Prefers selling LTCG positions over STCG
    """

    def __init__(
        self,
        lot_tracker: TaxLotTracker,
        classifier: TaxClassifier | None = None,
        harvester: TaxHarvester | None = None,
        fifo_engine: FIFOEngine | None = None,
    ):
        """
        Initialize tax-aware optimizer.

        Args:
            lot_tracker: Tax lot tracker with current holdings
            classifier: Tax classifier
            harvester: Tax-loss harvester
            fifo_engine: FIFO matching engine
        """
        self.lot_tracker = lot_tracker
        self.classifier = classifier or TaxClassifier()
        self.harvester = harvester or TaxHarvester(self.classifier)
        self.fifo_engine = fifo_engine or FIFOEngine()
        self.logger = logger.bind(component="TaxAwareOptimizer")

    def estimate_trade_tax(
        self,
        security_id: str,
        symbol: str,
        quantity: Decimal,
        current_price: Decimal,
        trade_type: str = "SELL",
        sale_date: date | None = None,
        security_category: SecurityTaxCategory = SecurityTaxCategory.LISTED_EQUITY,
    ) -> TradeTaxImpact:
        """
        Estimate tax impact of a proposed trade.

        Args:
            security_id: Security identifier
            symbol: Security symbol
            quantity: Quantity to trade
            current_price: Current market price
            trade_type: "BUY" or "SELL"
            sale_date: Date of sale
            security_category: Security category for tax rules

        Returns:
            TradeTaxImpact with estimated tax
        """
        sale_date = sale_date or date.today()

        # Buy has no immediate tax impact
        if trade_type.upper() == "BUY":
            return TradeTaxImpact(
                security_id=security_id,
                symbol=symbol,
                trade_type="BUY",
                quantity=quantity,
                price=current_price,
                gross_proceeds=quantity * current_price,
                cost_basis=quantity * current_price,
                capital_gain=Decimal("0"),
                tax_type=None,
                estimated_tax=Decimal("0"),
                after_tax_proceeds=Decimal("0"),
                lots_affected=[],
                is_ltcg=False,
                holding_period_days=None,
                notes=["Buy transaction - no immediate tax impact"],
            )

        # Get lots for this security
        lots = self.lot_tracker.get_lots_for_security(security_id, only_open=True)

        if not lots:
            return TradeTaxImpact(
                security_id=security_id,
                symbol=symbol,
                trade_type="SELL",
                quantity=quantity,
                price=current_price,
                gross_proceeds=quantity * current_price,
                cost_basis=Decimal("0"),
                capital_gain=quantity * current_price,
                tax_type=TaxType.STCG_EQUITY,
                estimated_tax=quantity * current_price * rules.equity_stcg_rate(sale_date),
                after_tax_proceeds=(
                    quantity * current_price * (Decimal("1") - rules.equity_stcg_rate(sale_date))
                ),
                lots_affected=[],
                is_ltcg=False,
                holding_period_days=0,
                notes=["No lots found - assuming full proceeds as gain"],
            )

        # Simulate FIFO sale
        try:
            fifo_result = self.fifo_engine.simulate_sale(
                lots=lots,
                quantity_to_sell=quantity,
                sale_date=sale_date,
                sale_price=current_price,
                security_id=security_id,
                symbol=symbol,
            )
        except ValueError as e:
            return TradeTaxImpact(
                security_id=security_id,
                symbol=symbol,
                trade_type="SELL",
                quantity=quantity,
                price=current_price,
                gross_proceeds=quantity * current_price,
                cost_basis=Decimal("0"),
                capital_gain=Decimal("0"),
                tax_type=None,
                estimated_tax=Decimal("0"),
                after_tax_proceeds=Decimal("0"),
                lots_affected=[],
                is_ltcg=False,
                holding_period_days=None,
                notes=[f"Error: {str(e)}"],
            )

        # Calculate tax
        total_tax = Decimal("0")
        notes = []

        # Tax on STCG
        if fifo_result.stcg_amount > 0:
            stcg_tax = self.classifier.compute_tax(
                gain=fifo_result.stcg_amount,
                tax_type=TaxType.STCG_EQUITY,
                security_category=security_category,
                holding_days=180,  # Approximate
                apply_exemption=False,
            )
            total_tax += stcg_tax.total_tax
            notes.append(f"STCG: {fifo_result.stcg_amount} @ 15% = {stcg_tax.total_tax}")

        # Tax on LTCG (with exemption consideration)
        if fifo_result.ltcg_amount > 0:
            ltcg_tax = self.classifier.compute_tax(
                gain=fifo_result.ltcg_amount,
                tax_type=TaxType.LTCG_EQUITY,
                security_category=security_category,
                holding_days=400,  # Approximate
                apply_exemption=True,
                track_exemption=False,  # Don't track for simulation
            )
            total_tax += ltcg_tax.total_tax
            notes.append(
                f"LTCG: {fifo_result.ltcg_amount} "
                f"(exemption: {ltcg_tax.exemption_used}) "
                f"@ 10% = {ltcg_tax.total_tax}"
            )

        # Determine primary tax type
        is_ltcg = fifo_result.ltcg_amount > fifo_result.stcg_amount
        tax_type = TaxType.LTCG_EQUITY if is_ltcg else TaxType.STCG_EQUITY

        # Average holding period
        avg_holding = 0
        if fifo_result.matches:
            avg_holding = int(
                sum(m.holding_period_days * float(m.quantity_matched) for m in fifo_result.matches)
                / sum(float(m.quantity_matched) for m in fifo_result.matches)
            )

        return TradeTaxImpact(
            security_id=security_id,
            symbol=symbol,
            trade_type="SELL",
            quantity=quantity,
            price=current_price,
            gross_proceeds=fifo_result.total_sale_proceeds,
            cost_basis=fifo_result.total_cost_basis,
            capital_gain=fifo_result.total_gain_loss,
            tax_type=tax_type,
            estimated_tax=total_tax,
            after_tax_proceeds=fifo_result.total_sale_proceeds - total_tax,
            lots_affected=[m.lot_id for m in fifo_result.matches],
            is_ltcg=is_ltcg,
            holding_period_days=avg_holding,
            notes=notes,
        )

    def optimize_rebalancing_trades(
        self,
        target_weights: dict[str, Decimal],
        current_prices: dict[str, Decimal],
        portfolio_value: Decimal,
        current_holdings: dict[str, Decimal],
        sale_date: date | None = None,
    ) -> TaxOptimizationResult:
        """
        Optimize rebalancing trades for tax efficiency.

        Args:
            target_weights: Target portfolio weights by security_id
            current_prices: Current prices by security_id
            portfolio_value: Total portfolio value
            current_holdings: Current holdings (quantities) by security_id
            sale_date: Date of trades

        Returns:
            TaxOptimizationResult with optimized trades
        """
        sale_date = sale_date or date.today()

        # Calculate naive trades (without tax consideration)
        naive_trades = self._calculate_naive_trades(
            target_weights,
            current_prices,
            portfolio_value,
            current_holdings,
        )

        # Estimate tax impact of each trade
        trade_impacts = []
        total_tax = Decimal("0")

        for trade in naive_trades:
            if trade["trade_type"] == "SELL":
                impact = self.estimate_trade_tax(
                    security_id=trade["security_id"],
                    symbol=trade["symbol"],
                    quantity=Decimal(str(trade["quantity"])),
                    current_price=Decimal(str(trade["price"])),
                    trade_type="SELL",
                    sale_date=sale_date,
                )
                trade_impacts.append(impact)
                total_tax += impact.estimated_tax

        # Optimize trade order and identify opportunities
        optimized_trades, recommendations = self._optimize_trade_order(
            naive_trades,
            trade_impacts,
            current_prices,
            sale_date,
        )

        # Calculate exemption utilization
        ltcg_used = sum(t.capital_gain for t in trade_impacts if t.is_ltcg and t.capital_gain > 0)
        exemption_limit = self.classifier.ltcg_exemption_for(sale_date)
        exemption_remaining = max(
            exemption_limit - self.classifier.ltcg_exemption_used_ytd,
            Decimal("0"),
        )

        # Calculate savings vs naive approach
        # (In this simplified version, savings come from trade ordering and exemption use)
        sum(t.estimated_tax for t in trade_impacts)
        tax_savings = Decimal("0")  # Would be calculated with alternative strategies

        return TaxOptimizationResult(
            original_trades=naive_trades,
            optimized_trades=optimized_trades,
            trade_impacts=trade_impacts,
            total_tax_cost=total_tax,
            tax_savings_vs_naive=tax_savings,
            ltcg_exemption_utilized=min(ltcg_used, exemption_limit),
            ltcg_exemption_remaining=exemption_remaining,
            harvest_opportunities_used=[],
            recommendations=recommendations,
        )

    def _calculate_naive_trades(
        self,
        target_weights: dict[str, Decimal],
        current_prices: dict[str, Decimal],
        portfolio_value: Decimal,
        current_holdings: dict[str, Decimal],
    ) -> list[dict]:
        """Calculate naive rebalancing trades."""
        trades = []

        all_securities = set(target_weights.keys()) | set(current_holdings.keys())

        for security_id in all_securities:
            target_weight = target_weights.get(security_id, Decimal("0"))
            current_qty = current_holdings.get(security_id, Decimal("0"))
            price = current_prices.get(security_id, Decimal("0"))

            if price <= 0:
                continue

            target_value = portfolio_value * target_weight
            target_qty = (target_value / price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

            delta = target_qty - current_qty

            if delta != 0:
                trades.append(
                    {
                        "security_id": security_id,
                        "symbol": security_id,  # Would map to symbol
                        "trade_type": "BUY" if delta > 0 else "SELL",
                        "quantity": abs(delta),
                        "price": float(price),
                        "value": float(abs(delta) * price),
                    }
                )

        return trades

    def _optimize_trade_order(
        self,
        trades: list[dict],
        impacts: list[TradeTaxImpact],
        current_prices: dict[str, Decimal],
        sale_date: date,
    ) -> tuple[list[dict], list[str]]:
        """Optimize trade order and generate recommendations."""
        recommendations = []
        optimized = list(trades)

        # Create impact lookup
        impact_map = {i.security_id: i for i in impacts}

        # Identify LTCG vs STCG sells
        ltcg_sells = [
            t
            for t in trades
            if t["trade_type"] == "SELL"
            and impact_map.get(
                t["security_id"],
                TradeTaxImpact(
                    security_id="",
                    symbol="",
                    trade_type="",
                    quantity=Decimal("0"),
                    price=Decimal("0"),
                    gross_proceeds=Decimal("0"),
                    cost_basis=Decimal("0"),
                    capital_gain=Decimal("0"),
                    tax_type=None,
                    estimated_tax=Decimal("0"),
                    after_tax_proceeds=Decimal("0"),
                    lots_affected=[],
                    is_ltcg=False,
                    holding_period_days=None,
                ),
            ).is_ltcg
        ]
        stcg_sells = [
            t
            for t in trades
            if t["trade_type"] == "SELL"
            and not impact_map.get(
                t["security_id"],
                TradeTaxImpact(
                    security_id="",
                    symbol="",
                    trade_type="",
                    quantity=Decimal("0"),
                    price=Decimal("0"),
                    gross_proceeds=Decimal("0"),
                    cost_basis=Decimal("0"),
                    capital_gain=Decimal("0"),
                    tax_type=None,
                    estimated_tax=Decimal("0"),
                    after_tax_proceeds=Decimal("0"),
                    lots_affected=[],
                    is_ltcg=False,
                    holding_period_days=None,
                ),
            ).is_ltcg
        ]

        # Recommendation: Prefer LTCG sells if exemption available
        exemption_remaining = (
            self.classifier.ltcg_exemption_for(sale_date)
            - self.classifier.ltcg_exemption_used_ytd
        )
        if exemption_remaining > 0 and ltcg_sells:
            recommendations.append(
                f"LTCG exemption available: Rs {exemption_remaining:,.0f}. "
                f"Consider prioritizing LTCG sells to utilize exemption."
            )

        # Recommendation: Check for positions close to LTCG threshold
        for trade in stcg_sells:
            security_id = trade["security_id"]
            lots = self.lot_tracker.get_lots_for_security(security_id, only_open=True)

            for lot in lots:
                days_to_ltcg = lot.days_to_ltcg(sale_date)
                if days_to_ltcg and 0 < days_to_ltcg <= 30:
                    recommendations.append(
                        f"{lot.symbol}: Lot {lot.id[:8]} becomes LTCG in {days_to_ltcg} days. "
                        f"Consider waiting to save ~5% tax."
                    )

        # Recommendation: Harvest losses
        harvest_summary = self._check_harvest_opportunities(current_prices, sale_date)
        if harvest_summary and harvest_summary.num_opportunities > 0:
            recommendations.append(
                f"Tax-loss harvesting opportunity: {harvest_summary.num_opportunities} positions "
                f"with Rs {harvest_summary.total_harvestable_loss:,.0f} harvestable losses."
            )

        # Order: Execute buys before sells to avoid being out of market
        # Or execute sells first if capital is needed
        buy_trades = [t for t in optimized if t["trade_type"] == "BUY"]
        sell_trades = [t for t in optimized if t["trade_type"] == "SELL"]

        # Sort sells: LTCG first (to use exemption), then by gain (harvest losses)
        sell_trades.sort(
            key=lambda t: (
                not impact_map.get(
                    t["security_id"],
                    TradeTaxImpact(
                        security_id="",
                        symbol="",
                        trade_type="",
                        quantity=Decimal("0"),
                        price=Decimal("0"),
                        gross_proceeds=Decimal("0"),
                        cost_basis=Decimal("0"),
                        capital_gain=Decimal("0"),
                        tax_type=None,
                        estimated_tax=Decimal("0"),
                        after_tax_proceeds=Decimal("0"),
                        lots_affected=[],
                        is_ltcg=False,
                        holding_period_days=None,
                    ),
                ).is_ltcg,
                float(
                    impact_map.get(
                        t["security_id"],
                        TradeTaxImpact(
                            security_id="",
                            symbol="",
                            trade_type="",
                            quantity=Decimal("0"),
                            price=Decimal("0"),
                            gross_proceeds=Decimal("0"),
                            cost_basis=Decimal("0"),
                            capital_gain=Decimal("0"),
                            tax_type=None,
                            estimated_tax=Decimal("0"),
                            after_tax_proceeds=Decimal("0"),
                            lots_affected=[],
                            is_ltcg=False,
                            holding_period_days=None,
                        ),
                    ).capital_gain
                ),
            )
        )

        # Sells first (to generate capital), then buys
        optimized = sell_trades + buy_trades

        return optimized, recommendations

    def _check_harvest_opportunities(
        self,
        current_prices: dict[str, Decimal],
        sale_date: date,
    ) -> HarvestingSummary | None:
        """Check for tax-loss harvesting opportunities."""
        all_lots = []
        for security_id in current_prices:
            lots = self.lot_tracker.get_lots_for_security(security_id, only_open=True)
            all_lots.extend(lots)

        if not all_lots:
            return None

        return self.harvester.find_opportunities(
            lots=all_lots,
            current_prices=current_prices,
            as_of_date=sale_date,
        )

    def calculate_tax_efficient_sale_order(
        self,
        security_id: str,
        quantity: Decimal,
        current_price: Decimal,
        sale_date: date | None = None,
    ) -> dict:
        """
        Determine most tax-efficient way to sell a quantity.

        Note: Indian tax law requires FIFO, so this is informational
        to show the user what lots will be affected.

        Args:
            security_id: Security to sell
            quantity: Quantity to sell
            current_price: Current price
            sale_date: Sale date

        Returns:
            Dict with lot analysis
        """
        sale_date = sale_date or date.today()
        lots = self.lot_tracker.get_lots_for_security(security_id, only_open=True)

        if not lots:
            return {"error": "No lots found for security"}

        # FIFO order (required by law)
        fifo_result = self.fifo_engine.simulate_sale(
            lots=lots,
            quantity_to_sell=quantity,
            sale_date=sale_date,
            sale_price=current_price,
            security_id=security_id,
            symbol=lots[0].symbol if lots else security_id,
        )

        # Analyze what would happen with different strategies (for comparison)
        # Strategy 1: FIFO (required)
        fifo_tax = Decimal("0")
        if fifo_result.stcg_amount > 0:
            fifo_tax += fifo_result.stcg_amount * rules.equity_stcg_rate(sale_date)
        if fifo_result.ltcg_amount > 0:
            taxable_ltcg = max(
                fifo_result.ltcg_amount - self.classifier.ltcg_exemption_for(sale_date),
                Decimal("0"),
            )
            fifo_tax += taxable_ltcg * rules.equity_ltcg_rate(sale_date)

        # Hypothetical: Sell LTCG lots first
        sorted_ltcg_first = sorted(lots, key=lambda l: not l.is_ltcg_eligible(sale_date))
        hypothetical_ltcg = self._simulate_alternative_order(
            sorted_ltcg_first, quantity, current_price, sale_date
        )

        # Hypothetical: Sell highest cost lots first (minimize gain)
        sorted_high_cost = sorted(
            lots, key=lambda l: l.effective_cost_per_unit(current_price), reverse=True
        )
        hypothetical_high_cost = self._simulate_alternative_order(
            sorted_high_cost, quantity, current_price, sale_date
        )

        return {
            "fifo_required": True,
            "note": "Indian tax law requires FIFO. Other strategies shown for comparison only.",
            "fifo_result": {
                "stcg": str(fifo_result.stcg_amount),
                "ltcg": str(fifo_result.ltcg_amount),
                "estimated_tax": str(fifo_tax),
                "lots_used": len(fifo_result.matches),
            },
            "hypothetical_ltcg_first": hypothetical_ltcg,
            "hypothetical_high_cost_first": hypothetical_high_cost,
            "lots_queue": self.fifo_engine.get_fifo_queue_status(lots, sale_date),
        }

    def _simulate_alternative_order(
        self,
        ordered_lots: list[TaxLot],
        quantity: Decimal,
        price: Decimal,
        sale_date: date,
    ) -> dict:
        """Simulate sale with alternative lot ordering."""
        remaining = quantity
        stcg = Decimal("0")
        ltcg = Decimal("0")

        for lot in ordered_lots:
            if remaining <= 0:
                break
            if lot.remaining_quantity <= 0:
                continue

            qty = min(lot.remaining_quantity, remaining)
            cost = lot.effective_cost_per_unit(price)
            gain = (price - cost) * qty

            if lot.is_ltcg_eligible(sale_date):
                ltcg += gain
            else:
                stcg += gain

            remaining -= qty

        tax = Decimal("0")
        if stcg > 0:
            tax += stcg * rules.equity_stcg_rate(sale_date)
        if ltcg > 0:
            taxable = max(
                ltcg - self.classifier.ltcg_exemption_for(sale_date), Decimal("0")
            )
            tax += taxable * rules.equity_ltcg_rate(sale_date)

        return {
            "stcg": str(stcg),
            "ltcg": str(ltcg),
            "estimated_tax": str(tax.quantize(Decimal("0.01"))),
        }

    def recommend_optimal_sell_timing(
        self,
        security_id: str,
        target_quantity: Decimal,
        current_price: Decimal,
    ) -> dict:
        """
        Recommend optimal timing for selling.

        Considers:
        - Lots approaching LTCG threshold
        - End of financial year
        - LTCG exemption availability

        Args:
            security_id: Security to sell
            target_quantity: Quantity to sell
            current_price: Current price

        Returns:
            Timing recommendations
        """
        today = date.today()
        lots = self.lot_tracker.get_lots_for_security(security_id, only_open=True)

        if not lots:
            return {"recommendation": "No lots found"}

        recommendations = []

        # Check for lots approaching LTCG
        stcg_lots_near_threshold = []
        for lot in lots:
            if lot.remaining_quantity <= 0:
                continue
            days_to_ltcg = lot.days_to_ltcg(today)
            if days_to_ltcg and 0 < days_to_ltcg <= 60:
                stcg_lots_near_threshold.append(
                    {
                        "lot_id": lot.id,
                        "quantity": str(lot.remaining_quantity),
                        "days_to_ltcg": days_to_ltcg,
                        "ltcg_date": (today + timedelta(days=days_to_ltcg)).isoformat(),
                    }
                )

        if stcg_lots_near_threshold:
            recommendations.append(
                {
                    "type": "WAIT_FOR_LTCG",
                    "message": f"{len(stcg_lots_near_threshold)} lot(s) approaching LTCG threshold",
                    "lots": stcg_lots_near_threshold,
                    "tax_savings": "~5% (15% STCG vs 10% LTCG)",
                }
            )

        # Check FY end
        fy_end = date(today.year if today.month <= 3 else today.year + 1, 3, 31)
        days_to_fy_end = (fy_end - today).days

        if days_to_fy_end <= 90:
            exemption_remaining = (
                self.classifier.ltcg_exemption_for(today)
                - self.classifier.ltcg_exemption_used_ytd
            )
            recommendations.append(
                {
                    "type": "FY_END_CONSIDERATION",
                    "message": f"Financial year ends in {days_to_fy_end} days",
                    "ltcg_exemption_remaining": str(exemption_remaining),
                    "suggestion": (
                        "Consider utilizing LTCG exemption before March 31"
                        if exemption_remaining > 0
                        else "LTCG exemption exhausted for this FY"
                    ),
                }
            )

        # Simulate sell now vs later
        sell_now = self.estimate_trade_tax(
            security_id=security_id,
            symbol=lots[0].symbol if lots else security_id,
            quantity=target_quantity,
            current_price=current_price,
            sale_date=today,
        )

        return {
            "current_date": today.isoformat(),
            "sell_now_tax": str(sell_now.estimated_tax),
            "sell_now_gain": str(sell_now.capital_gain),
            "recommendations": recommendations,
        }
