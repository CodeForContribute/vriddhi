package com.tensorportfolio.data.local.database.mappers

import com.tensorportfolio.data.local.database.entities.*
import com.tensorportfolio.domain.entities.*
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId

// ==================== Portfolio Mappers ====================

/**
 * Convert domain Portfolio to cached entity.
 */
fun Portfolio.toCached(
    totalValue: java.math.BigDecimal? = null,
    totalInvested: java.math.BigDecimal? = null,
    totalPnl: java.math.BigDecimal? = null,
    totalPnlPercent: java.math.BigDecimal? = null,
    dayPnl: java.math.BigDecimal? = null,
    dayPnlPercent: java.math.BigDecimal? = null,
    holdingsCount: Int? = null
): CachedPortfolio = CachedPortfolio(
    id = this.id,
    userId = this.userId,
    name = this.name,
    description = this.description,
    riskTolerance = this.riskTolerance,
    isActive = this.isActive,
    createdAt = LocalDateTime.ofInstant(this.createdAt, ZoneId.systemDefault()),
    updatedAt = this.updatedAt?.let { LocalDateTime.ofInstant(it, ZoneId.systemDefault()) }
        ?: LocalDateTime.now(),
    totalValue = totalValue,
    totalInvested = totalInvested,
    totalPnl = totalPnl,
    totalPnlPercent = totalPnlPercent,
    dayPnl = dayPnl,
    dayPnlPercent = dayPnlPercent,
    holdingsCount = holdingsCount,
    cachedAt = Instant.now(),
    isStale = false
)

/**
 * Convert cached entity to domain Portfolio.
 */
fun CachedPortfolio.toDomain(): Portfolio = Portfolio(
    id = this.id,
    userId = this.userId,
    name = this.name,
    description = this.description,
    riskTolerance = this.riskTolerance,
    isActive = this.isActive,
    createdAt = this.createdAt.atZone(ZoneId.systemDefault()).toInstant(),
    updatedAt = this.updatedAt.atZone(ZoneId.systemDefault()).toInstant()
)

/**
 * Convert list of cached portfolios to domain list.
 */
fun List<CachedPortfolio>.toDomainPortfolios(): List<Portfolio> = map { it.toDomain() }

/**
 * Convert list of domain portfolios to cached list.
 */
fun List<Portfolio>.toCachedPortfolios(): List<CachedPortfolio> = map { it.toCached() }

// ==================== Holding Mappers ====================

/**
 * Convert domain Holding to cached entity.
 */
fun Holding.toCached(portfolioId: String): CachedHolding = CachedHolding(
    id = this.id ?: "${portfolioId}_${this.symbol}",
    portfolioId = this.portfolioId ?: portfolioId,
    securityId = this.securityId ?: this.symbol,
    symbol = this.symbol,
    name = this.name ?: this.symbol,
    quantity = this.quantity,
    averageCost = this.averageCost,
    totalCostBasis = this.totalInvested,
    currentPrice = this.currentPrice,
    currentValue = this.currentValue,
    unrealizedPnl = this.unrealizedPnL,
    unrealizedPnlPercent = this.unrealizedPnLPercent,
    currentWeight = this.currentWeight,
    targetWeight = this.targetWeight,
    sector = this.sector,
    updatedAt = LocalDateTime.now(),
    cachedAt = Instant.now()
)

/**
 * Convert cached entity to domain Holding.
 */
fun CachedHolding.toDomain(): Holding = Holding(
    id = this.id,
    portfolioId = this.portfolioId,
    securityId = this.securityId,
    symbol = this.symbol,
    name = this.name,
    quantity = this.quantity,
    averageCost = this.averageCost,
    currentPrice = this.currentPrice,
    currentWeight = this.currentWeight,
    targetWeight = this.targetWeight,
    sector = this.sector
)

/**
 * Convert list of cached holdings to domain list.
 */
fun List<CachedHolding>.toDomainHoldings(): List<Holding> = map { it.toDomain() }

/**
 * Convert list of domain holdings to cached list.
 */
fun List<Holding>.toCachedHoldings(portfolioId: String): List<CachedHolding> =
    map { it.toCached(portfolioId) }

// ==================== Tax Lot Mappers ====================

/**
 * Convert domain TaxLot to cached entity.
 */
fun TaxLot.toCached(holdingId: String): CachedTaxLot = CachedTaxLot(
    id = this.id,
    holdingId = holdingId,
    portfolioId = this.portfolioId ?: "",
    purchaseDate = this.purchaseDate ?: java.time.LocalDate.now(),
    purchasePrice = this.purchasePrice,
    quantity = this.quantity,
    remainingQuantity = this.remainingQuantity ?: this.quantity,
    costBasis = this.costBasis ?: (this.purchasePrice * this.quantity),
    costPerUnit = this.costPerUnit ?: this.purchasePrice,
    currentValue = this.currentPrice?.let { it * this.quantity },
    unrealizedPnl = this.currentPrice?.let { (it - this.purchasePrice) * this.quantity },
    holdingPeriodDays = this.holdingPeriodDays.toInt(),
    taxType = if (this.isLTCG) "ltcg" else "stcg",
    isClosed = this.isClosed,
    cachedAt = Instant.now()
)

/**
 * Convert cached entity to domain TaxLot.
 */
fun CachedTaxLot.toDomain(): TaxLot = TaxLot(
    id = this.id,
    portfolioId = this.portfolioId,
    purchaseDate = this.purchaseDate,
    purchasePrice = this.purchasePrice,
    quantity = this.quantity,
    remainingQuantity = this.remainingQuantity,
    costBasis = this.costBasis,
    costPerUnit = this.costPerUnit,
    isClosed = this.isClosed,
    currentPrice = this.currentValue?.let { it / this.quantity }
)

/**
 * Convert list of cached tax lots to domain list.
 */
fun List<CachedTaxLot>.toDomainTaxLots(): List<TaxLot> = map { it.toDomain() }

/**
 * Convert list of domain tax lots to cached list.
 */
fun List<TaxLot>.toCachedTaxLots(holdingId: String): List<CachedTaxLot> =
    map { it.toCached(holdingId) }

// ==================== Market Regime Mappers ====================

/**
 * Convert domain MarketRegimeResponse to cached entity.
 */
fun MarketRegimeResponse.toCached(): CachedMarketRegime = CachedMarketRegime(
    id = 1,
    regime = this.regime,
    regimeDisplay = this.regimeDisplay,
    confidence = this.confidence,
    probabilities = emptyMap(), // Not available in response
    niftyReturn1M = this.niftyChangePercent,
    niftyVolatility = null,
    fiiNetFlow = null,
    indiaVix = this.indiaVix,
    updatedAt = LocalDateTime.now(),
    cachedAt = Instant.now()
)

/**
 * Convert cached entity to domain MarketRegimeResponse.
 */
fun CachedMarketRegime.toDomain(): MarketRegimeResponse = MarketRegimeResponse(
    regime = this.regime,
    regimeDisplay = this.regimeDisplay,
    confidence = this.confidence,
    niftyValue = java.math.BigDecimal.ZERO, // Not stored in cache
    niftyChangePercent = this.niftyReturn1M ?: java.math.BigDecimal.ZERO,
    indiaVix = this.indiaVix ?: java.math.BigDecimal.ZERO
)

// ==================== Portfolio Summary Mapper ====================

/**
 * Create PortfolioSummary from cached data.
 */
fun CachedPortfolio.toSummary(
    topGainer: HoldingSummary? = null,
    topLoser: HoldingSummary? = null,
    sectorAllocation: List<SectorWeight> = emptyList()
): PortfolioSummary = PortfolioSummary(
    portfolioId = this.id,
    portfolioName = this.name,
    totalValue = this.totalValue ?: java.math.BigDecimal.ZERO,
    totalInvested = this.totalInvested ?: java.math.BigDecimal.ZERO,
    totalPnL = this.totalPnl ?: java.math.BigDecimal.ZERO,
    totalPnLPercent = this.totalPnlPercent ?: java.math.BigDecimal.ZERO,
    dayPnL = this.dayPnl ?: java.math.BigDecimal.ZERO,
    dayPnLPercent = this.dayPnlPercent ?: java.math.BigDecimal.ZERO,
    holdingsCount = this.holdingsCount ?: 0,
    topGainer = topGainer,
    topLoser = topLoser,
    sectorAllocation = sectorAllocation,
    lastUpdated = this.cachedAt
)
