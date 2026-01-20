package com.tensorportfolio.domain.repositories

import com.tensorportfolio.domain.entities.*
import java.math.BigDecimal

interface PortfolioRepository {
    suspend fun getPortfolios(): Result<List<Portfolio>>
    suspend fun getPortfolio(portfolioId: String): Result<Portfolio>
    suspend fun createPortfolio(name: String, description: String?, riskTolerance: String = "moderate"): Result<Portfolio>
    suspend fun getHoldings(portfolioId: String): Result<List<Holding>>
    suspend fun getPortfolioSummary(portfolioId: String): Result<PortfolioSummary>
    suspend fun getTaxLots(holdingId: String): Result<List<TaxLot>>
    suspend fun getMarketRegime(): Result<MarketRegimeResponse>

    /**
     * Add a new holding to a portfolio.
     * On network failure, queues the operation for offline sync.
     */
    suspend fun addHolding(
        portfolioId: String,
        symbol: String,
        exchange: String,
        quantity: BigDecimal,
        purchasePrice: BigDecimal,
        purchaseDate: String // Required: YYYY-MM-DD format
    ): Result<Holding>

    /**
     * Update an existing holding.
     */
    suspend fun updateHolding(
        holdingId: String,
        quantity: BigDecimal?,
        averageCost: BigDecimal?
    ): Result<Holding>

    /**
     * Delete a holding.
     */
    suspend fun deleteHolding(holdingId: String): Result<Unit>

    /**
     * Force refresh holdings from network.
     */
    suspend fun refreshHoldings(portfolioId: String): Result<List<Holding>>
}
