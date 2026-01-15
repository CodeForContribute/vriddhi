package com.tensorportfolio.domain.repositories

import com.tensorportfolio.domain.entities.*

interface PortfolioRepository {
    suspend fun getPortfolios(): Result<List<Portfolio>>
    suspend fun getPortfolio(portfolioId: String): Result<Portfolio>
    suspend fun createPortfolio(name: String, description: String?, riskTolerance: String = "moderate"): Result<Portfolio>
    suspend fun getHoldings(portfolioId: String): Result<List<Holding>>
    suspend fun getPortfolioSummary(portfolioId: String): Result<PortfolioSummary>
    suspend fun getTaxLots(holdingId: String): Result<List<TaxLot>>
    suspend fun getMarketRegime(): Result<MarketRegimeResponse>
}
