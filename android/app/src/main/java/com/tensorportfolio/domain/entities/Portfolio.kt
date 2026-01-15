package com.tensorportfolio.domain.entities

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate
import java.time.temporal.ChronoUnit

// Portfolio Entity
@JsonClass(generateAdapter = true)
data class Portfolio(
    val id: String,
    @Json(name = "user_id") val userId: String,
    val name: String,
    val description: String? = null,
    @Json(name = "risk_tolerance") val riskTolerance: String,
    val constraints: Map<String, Any>? = null,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "created_at") val createdAt: Instant,
    @Json(name = "updated_at") val updatedAt: Instant? = null
)

// Holding Entity
@JsonClass(generateAdapter = true)
data class Holding(
    val id: String? = null,
    @Json(name = "portfolio_id") val portfolioId: String? = null,
    @Json(name = "security_id") val securityId: String? = null,
    val symbol: String,
    val name: String? = null,
    val quantity: BigDecimal,
    @Json(name = "average_cost") val averageCost: BigDecimal,
    @Json(name = "current_price") val currentPrice: BigDecimal? = null,
    @Json(name = "current_weight") val currentWeight: BigDecimal? = null,
    @Json(name = "target_weight") val targetWeight: BigDecimal? = null,
    val sector: String? = null,
    val exchange: String? = null,
    @Json(name = "purchase_date") val purchaseDate: LocalDate? = null,
    @Json(name = "day_change") val dayChange: BigDecimal? = null,
    @Json(name = "day_change_percent") val dayChangePercent: BigDecimal? = null,
    @Json(name = "fifty_two_week_high") val fiftyTwoWeekHigh: BigDecimal? = null,
    @Json(name = "fifty_two_week_low") val fiftyTwoWeekLow: BigDecimal? = null
) {
    val totalInvested: BigDecimal
        get() = quantity * averageCost

    val currentValue: BigDecimal
        get() = quantity * (currentPrice ?: averageCost)

    val unrealizedPnL: BigDecimal
        get() = currentValue - totalInvested

    val unrealizedPnLPercent: BigDecimal
        get() = if (totalInvested > BigDecimal.ZERO) {
            (unrealizedPnL / totalInvested) * BigDecimal(100)
        } else BigDecimal.ZERO

    val holdingPeriodDays: Long?
        get() = purchaseDate?.let {
            ChronoUnit.DAYS.between(it, LocalDate.now())
        }

    val isLTCG: Boolean
        get() = (holdingPeriodDays ?: 0) >= 365

    val taxType: String
        get() = if (isLTCG) "LTCG" else "STCG"
}

// Portfolio Summary
@JsonClass(generateAdapter = true)
data class PortfolioSummary(
    @Json(name = "portfolio_id") val portfolioId: String,
    @Json(name = "portfolio_name") val portfolioName: String,
    @Json(name = "total_value") val totalValue: BigDecimal,
    @Json(name = "total_invested") val totalInvested: BigDecimal,
    @Json(name = "total_pnl") val totalPnL: BigDecimal,
    @Json(name = "total_pnl_percent") val totalPnLPercent: BigDecimal,
    @Json(name = "day_pnl") val dayPnL: BigDecimal,
    @Json(name = "day_pnl_percent") val dayPnLPercent: BigDecimal,
    @Json(name = "holdings_count") val holdingsCount: Int,
    @Json(name = "top_gainer") val topGainer: HoldingSummary? = null,
    @Json(name = "top_loser") val topLoser: HoldingSummary? = null,
    @Json(name = "sector_allocation") val sectorAllocation: List<SectorWeight>,
    @Json(name = "last_updated") val lastUpdated: Instant
)

@JsonClass(generateAdapter = true)
data class HoldingSummary(
    val symbol: String,
    val name: String,
    val quantity: BigDecimal,
    @Json(name = "current_value") val currentValue: BigDecimal,
    val pnl: BigDecimal,
    @Json(name = "pnl_percent") val pnlPercent: BigDecimal
)

@JsonClass(generateAdapter = true)
data class SectorWeight(
    val sector: String,
    val weight: BigDecimal,
    val value: BigDecimal
)

// Tax Lot
@JsonClass(generateAdapter = true)
data class TaxLot(
    val id: String,
    @Json(name = "portfolio_id") val portfolioId: String? = null,
    @Json(name = "security_id") val securityId: String? = null,
    val symbol: String? = null,
    @Json(name = "purchase_date") val purchaseDate: LocalDate? = null,
    @Json(name = "purchase_price") val purchasePrice: BigDecimal,
    val quantity: BigDecimal,
    @Json(name = "remaining_quantity") val remainingQuantity: BigDecimal? = null,
    @Json(name = "cost_basis") val costBasis: BigDecimal? = null,
    @Json(name = "cost_per_unit") val costPerUnit: BigDecimal? = null,
    @Json(name = "fmv_grandfathering") val fmvGrandfathering: BigDecimal? = null,
    @Json(name = "is_closed") val isClosed: Boolean = false,
    @Json(name = "current_price") val currentPrice: BigDecimal? = null
) {
    val holdingPeriodDays: Long
        get() = purchaseDate?.let { ChronoUnit.DAYS.between(it, LocalDate.now()) } ?: 0

    val isLTCG: Boolean
        get() = holdingPeriodDays >= 365
}

// Market Regime Response
@JsonClass(generateAdapter = true)
data class MarketRegimeResponse(
    val regime: String,
    @Json(name = "regime_display") val regimeDisplay: String,
    val confidence: BigDecimal,
    @Json(name = "since_date") val sinceDate: Instant? = null,
    @Json(name = "nifty_value") val niftyValue: BigDecimal,
    @Json(name = "nifty_change_percent") val niftyChangePercent: BigDecimal,
    @Json(name = "india_vix") val indiaVix: BigDecimal
)

// Domain model for market regime
data class MarketRegime(
    val regime: String,
    val regimeDisplay: String,
    val confidence: BigDecimal,
    val sinceDate: Instant?,
    val niftyValue: BigDecimal,
    val niftyChangePercent: BigDecimal,
    val indiaVix: BigDecimal
) {
    companion object {
        fun fromResponse(response: MarketRegimeResponse) = MarketRegime(
            regime = response.regime,
            regimeDisplay = response.regimeDisplay,
            confidence = response.confidence,
            sinceDate = response.sinceDate,
            niftyValue = response.niftyValue,
            niftyChangePercent = response.niftyChangePercent,
            indiaVix = response.indiaVix
        )
    }
}

// Trade Related
@JsonClass(generateAdapter = true)
data class TradePreviewRequest(
    val symbol: String,
    val exchange: String = "NSE",
    val side: String,
    val quantity: Int,
    @Json(name = "order_type") val orderType: String = "market",
    val price: BigDecimal? = null
)

@JsonClass(generateAdapter = true)
data class TradePreviewResponse(
    val symbol: String,
    val exchange: String,
    val side: String,
    val quantity: Int,
    val price: BigDecimal,
    @Json(name = "trade_value") val tradeValue: BigDecimal,
    val charges: TradeCharges,
    @Json(name = "total_amount") val totalAmount: BigDecimal,
    @Json(name = "tax_impact") val taxImpact: TaxImpact? = null
)

@JsonClass(generateAdapter = true)
data class TradeCharges(
    val brokerage: BigDecimal,
    val stt: BigDecimal,
    @Json(name = "exchange_charges") val exchangeCharges: BigDecimal,
    val gst: BigDecimal,
    @Json(name = "stamp_duty") val stampDuty: BigDecimal,
    @Json(name = "sebi_fees") val sebiFees: BigDecimal,
    @Json(name = "total_charges") val totalCharges: BigDecimal
)

@JsonClass(generateAdapter = true)
data class TaxImpact(
    @Json(name = "tax_type") val taxType: String,
    @Json(name = "tax_type_display") val taxTypeDisplay: String,
    @Json(name = "gain_amount") val gainAmount: BigDecimal,
    @Json(name = "estimated_tax") val estimatedTax: BigDecimal,
    @Json(name = "holding_period_days") val holdingPeriodDays: Int
)

@JsonClass(generateAdapter = true)
data class OrderRequest(
    val symbol: String,
    val exchange: String = "NSE",
    val side: String,
    val quantity: Int,
    @Json(name = "order_type") val orderType: String = "market",
    val price: BigDecimal? = null,
    val product: String = "CNC"
)

@JsonClass(generateAdapter = true)
data class TradeExecuteRequest(
    @Json(name = "portfolio_id") val portfolioId: String,
    val broker: String,
    val orders: List<OrderRequest>,
    @Json(name = "totp_code") val totpCode: String
)

@JsonClass(generateAdapter = true)
data class TradeExecuteResponse(
    @Json(name = "portfolio_id") val portfolioId: String,
    val broker: String,
    @Json(name = "total_orders") val totalOrders: Int,
    @Json(name = "successful_orders") val successfulOrders: Int,
    @Json(name = "failed_orders") val failedOrders: Int,
    val results: List<OrderExecutionResult>,
    @Json(name = "executed_at") val executedAt: Instant
)

@JsonClass(generateAdapter = true)
data class OrderExecutionResult(
    val symbol: String,
    val side: String,
    val quantity: Int,
    @Json(name = "requested_price") val requestedPrice: BigDecimal? = null,
    @Json(name = "executed_price") val executedPrice: BigDecimal? = null,
    val status: String,
    @Json(name = "broker_order_id") val brokerOrderId: String? = null,
    @Json(name = "rejection_reason") val rejectionReason: String? = null,
    @Json(name = "filled_quantity") val filledQuantity: Int = 0
)
