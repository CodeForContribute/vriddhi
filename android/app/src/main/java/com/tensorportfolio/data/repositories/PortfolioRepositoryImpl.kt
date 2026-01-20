package com.tensorportfolio.data.repositories

import com.tensorportfolio.data.local.database.dao.HoldingDao
import com.tensorportfolio.data.local.database.dao.MarketDataDao
import com.tensorportfolio.data.local.database.dao.PortfolioDao
import com.tensorportfolio.data.local.database.dao.TaxLotDao
import com.tensorportfolio.data.local.database.mappers.*
import com.tensorportfolio.data.network.AddHoldingRequest
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.CreatePortfolioRequest
import com.tensorportfolio.data.network.UpdateHoldingRequest
import com.tensorportfolio.data.sync.SyncManager
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.MarketRegimeResponse
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.domain.entities.PortfolioSummary
import com.tensorportfolio.domain.entities.TaxLot
import com.tensorportfolio.domain.repositories.PortfolioRepository
import java.math.BigDecimal
import java.time.Duration

class PortfolioRepositoryImpl(
    private val apiService: ApiService,
    private val portfolioDao: PortfolioDao,
    private val holdingDao: HoldingDao,
    private val taxLotDao: TaxLotDao,
    private val marketDataDao: MarketDataDao,
    private val syncManager: SyncManager? = null
) : PortfolioRepository {

    private val portfolioCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(5),
        staleWhileRevalidate = Duration.ofMinutes(30),
        serveStaleOnError = true
    )

    private val holdingsCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(2),  // Holdings change more frequently
        staleWhileRevalidate = Duration.ofMinutes(15),
        serveStaleOnError = true
    )

    override suspend fun getPortfolios(): Result<List<Portfolio>> {
        return cacheFirst(
            getCached = {
                val cached = portfolioDao.getAll()
                cached.takeIf { it.isNotEmpty() }?.toDomainPortfolios()
            },
            getFromNetwork = {
                val response = apiService.getPortfolios()
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get portfolios")
                }
            },
            saveToCache = { portfolios ->
                portfolioDao.insertAll(portfolios.toCachedPortfolios())
            },
            getCacheTimestamp = {
                portfolioDao.getAll().firstOrNull()?.cachedAt
            },
            config = portfolioCacheConfig
        )
    }

    override suspend fun getPortfolio(portfolioId: String): Result<Portfolio> {
        return cacheFirst(
            getCached = {
                portfolioDao.getById(portfolioId)?.toDomain()
            },
            getFromNetwork = {
                val response = apiService.getPortfolio(portfolioId)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get portfolio")
                }
            },
            saveToCache = { portfolio ->
                portfolioDao.insert(portfolio.toCached())
            },
            getCacheTimestamp = {
                portfolioDao.getById(portfolioId)?.cachedAt
            },
            config = portfolioCacheConfig
        )
    }

    override suspend fun createPortfolio(
        name: String,
        description: String?,
        riskTolerance: String
    ): Result<Portfolio> {
        return try {
            val request = CreatePortfolioRequest(name, description, riskTolerance)
            val response = apiService.createPortfolio(request)
            if (response.isSuccessful && response.body() != null) {
                val portfolio = response.body()!!
                // Save to cache immediately
                portfolioDao.insert(portfolio.toCached())
                Result.success(portfolio)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to create portfolio"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getHoldings(portfolioId: String): Result<List<Holding>> {
        return cacheFirst(
            getCached = {
                val cached = holdingDao.getByPortfolio(portfolioId)
                cached.takeIf { it.isNotEmpty() }?.toDomainHoldings()
            },
            getFromNetwork = {
                val response = apiService.getHoldings(portfolioId)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get holdings")
                }
            },
            saveToCache = { holdings ->
                // Clear old holdings and insert new ones
                holdingDao.deleteByPortfolio(portfolioId)
                holdingDao.insertAll(holdings.toCachedHoldings(portfolioId))
            },
            getCacheTimestamp = {
                holdingDao.getByPortfolio(portfolioId).firstOrNull()?.cachedAt
            },
            config = holdingsCacheConfig
        )
    }

    override suspend fun getPortfolioSummary(portfolioId: String): Result<PortfolioSummary> {
        return cacheFirst(
            getCached = {
                val cachedPortfolio = portfolioDao.getById(portfolioId)
                // Only return cached summary if we have summary data
                if (cachedPortfolio?.totalValue != null) {
                    cachedPortfolio.toSummary()
                } else {
                    null
                }
            },
            getFromNetwork = {
                val response = apiService.getPortfolioSummary(portfolioId)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get portfolio summary")
                }
            },
            saveToCache = { summary ->
                // Update portfolio with summary data
                portfolioDao.updateSummary(
                    portfolioId = portfolioId,
                    totalValue = summary.totalValue,
                    totalInvested = summary.totalInvested,
                    totalPnl = summary.totalPnL,
                    totalPnlPercent = summary.totalPnLPercent,
                    dayPnl = summary.dayPnL,
                    dayPnlPercent = summary.dayPnLPercent,
                    holdingsCount = summary.holdingsCount,
                    cachedAt = java.time.Instant.now()
                )
            },
            getCacheTimestamp = {
                portfolioDao.getById(portfolioId)?.cachedAt
            },
            config = portfolioCacheConfig
        )
    }

    override suspend fun getMarketRegime(): Result<MarketRegimeResponse> {
        return cacheFirst(
            getCached = {
                marketDataDao.getMarketRegime()?.toDomain()
            },
            getFromNetwork = {
                val response = apiService.getMarketRegime()
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get market regime")
                }
            },
            saveToCache = { marketRegime ->
                marketDataDao.insertMarketRegime(marketRegime.toCached())
            },
            getCacheTimestamp = {
                marketDataDao.getMarketRegime()?.cachedAt
            },
            config = CacheConfig(
                maxAge = Duration.ofMinutes(15),  // Market regime changes less frequently
                staleWhileRevalidate = Duration.ofHours(1),
                serveStaleOnError = true
            )
        )
    }

    override suspend fun getTaxLots(holdingId: String): Result<List<TaxLot>> {
        return cacheFirst(
            getCached = {
                val cached = taxLotDao.getOpenLotsByHolding(holdingId)
                cached.takeIf { it.isNotEmpty() }?.toDomainTaxLots()
            },
            getFromNetwork = {
                val response = apiService.getTaxLots(holdingId)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get tax lots")
                }
            },
            saveToCache = { taxLots ->
                // Clear old tax lots and insert new ones
                taxLotDao.deleteByHolding(holdingId)
                taxLotDao.insertAll(taxLots.toCachedTaxLots(holdingId))
            },
            getCacheTimestamp = {
                taxLotDao.getOpenLotsByHolding(holdingId).firstOrNull()?.cachedAt
            },
            config = CacheConfig(
                maxAge = Duration.ofMinutes(10),
                staleWhileRevalidate = Duration.ofHours(1),
                serveStaleOnError = true
            )
        )
    }

    override suspend fun addHolding(
        portfolioId: String,
        symbol: String,
        exchange: String,
        quantity: BigDecimal,
        purchasePrice: BigDecimal,
        purchaseDate: String
    ): Result<Holding> {
        val request = AddHoldingRequest(
            symbol = symbol,
            quantity = quantity,
            purchasePrice = purchasePrice,
            purchaseDate = purchaseDate,
            exchange = exchange
        )

        return try {
            val response = apiService.addHolding(portfolioId, request)
            if (response.isSuccessful && response.body() != null) {
                val addResponse = response.body()!!
                // Convert AddHoldingResponse to Holding
                val holding = Holding(
                    id = addResponse.id,
                    portfolioId = addResponse.portfolioId,
                    symbol = addResponse.symbol,
                    quantity = addResponse.quantity,
                    averageCost = addResponse.costPerUnit // Use cost per unit as average cost
                )
                // Persist to local DB
                holdingDao.insert(holding.toCached(portfolioId))
                Result.success(holding)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to add holding"))
            }
        } catch (e: Exception) {
            // Queue for offline sync if network fails
            syncManager?.queueSync(
                operationType = "create_holding",
                entityType = "holding",
                entityId = portfolioId,
                payload = request
            )

            // Create a temporary local holding
            val tempHolding = Holding(
                id = "${portfolioId}_${symbol}_temp",
                portfolioId = portfolioId,
                symbol = symbol,
                quantity = quantity,
                averageCost = purchasePrice
            )
            holdingDao.insert(tempHolding.toCached(portfolioId))

            Result.failure(OfflineSyncedException("Holding queued for sync when online", tempHolding))
        }
    }

    override suspend fun updateHolding(
        holdingId: String,
        quantity: BigDecimal?,
        averageCost: BigDecimal?
    ): Result<Holding> {
        val request = UpdateHoldingRequest(
            quantity = quantity,
            averageCost = averageCost
        )

        return try {
            val response = apiService.updateHolding(holdingId, request)
            if (response.isSuccessful && response.body() != null) {
                val holding = response.body()!!
                // Update local DB
                holdingDao.getById(holdingId)?.let { cached ->
                    holdingDao.insert(holding.toCached(cached.portfolioId))
                }
                Result.success(holding)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to update holding"))
            }
        } catch (e: Exception) {
            // Queue for offline sync
            syncManager?.queueSync(
                operationType = "update_holding",
                entityType = "holding",
                entityId = holdingId,
                payload = request
            )
            Result.failure(OfflineSyncedException("Update queued for sync when online"))
        }
    }

    override suspend fun deleteHolding(holdingId: String): Result<Unit> {
        return try {
            val response = apiService.deleteHolding(holdingId)
            if (response.isSuccessful) {
                // Delete from local DB
                holdingDao.deleteById(holdingId)
                Result.success(Unit)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to delete holding"))
            }
        } catch (e: Exception) {
            // Queue for offline sync
            syncManager?.queueSync(
                operationType = "delete_holding",
                entityType = "holding",
                entityId = holdingId,
                payload = mapOf("holdingId" to holdingId)
            )
            // Optimistically delete from local DB
            holdingDao.deleteById(holdingId)
            Result.failure(OfflineSyncedException("Delete queued for sync when online"))
        }
    }

    /**
     * Force refresh from network, bypassing cache.
     */
    suspend fun refreshPortfolios(): Result<List<Portfolio>> {
        return try {
            val response = apiService.getPortfolios()
            if (response.isSuccessful && response.body() != null) {
                val portfolios = response.body()!!
                portfolioDao.insertAll(portfolios.toCachedPortfolios())
                Result.success(portfolios)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to refresh portfolios"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    /**
     * Force refresh holdings from network.
     */
    override suspend fun refreshHoldings(portfolioId: String): Result<List<Holding>> {
        return try {
            val response = apiService.getHoldings(portfolioId)
            if (response.isSuccessful && response.body() != null) {
                val holdings = response.body()!!
                holdingDao.deleteByPortfolio(portfolioId)
                holdingDao.insertAll(holdings.toCachedHoldings(portfolioId))
                Result.success(holdings)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to refresh holdings"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    /**
     * Invalidate all cached data.
     */
    suspend fun invalidateCache() {
        portfolioDao.markAllStale()
    }

    /**
     * Clear all cached data (useful on logout).
     */
    suspend fun clearCache() {
        portfolioDao.deleteAll()
        holdingDao.deleteAll()
        taxLotDao.deleteAll()
        marketDataDao.clearMarketRegime()
    }
}

/**
 * Exception indicating the operation was queued for offline sync.
 */
class OfflineSyncedException(
    message: String,
    val pendingData: Any? = null
) : Exception(message)
