package com.tensorportfolio.data.repositories

import com.tensorportfolio.data.network.*
import com.tensorportfolio.domain.repositories.MarketsRepository
import java.math.BigDecimal
import java.time.Duration
import java.time.Instant
import java.util.concurrent.ConcurrentHashMap

/**
 * Implementation of MarketsRepository with in-memory caching.
 *
 * Uses a cache-first strategy for frequently accessed data like indices
 * and watchlists, while fetching fresh data for searches and quotes.
 */
class MarketsRepositoryImpl(
    private val apiService: ApiService
) : MarketsRepository {

    // In-memory cache for market data
    private val cache = MarketDataCache()

    // Cache configuration
    private val indicesCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(1),  // Indices update frequently
        staleWhileRevalidate = Duration.ofMinutes(5),
        serveStaleOnError = true
    )

    private val topMoversCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(2),
        staleWhileRevalidate = Duration.ofMinutes(10),
        serveStaleOnError = true
    )

    private val fiiDiiCacheConfig = CacheConfig(
        maxAge = Duration.ofHours(1),  // FII/DII data updates daily
        staleWhileRevalidate = Duration.ofHours(6),
        serveStaleOnError = true
    )

    private val stockDetailCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(5),
        staleWhileRevalidate = Duration.ofMinutes(30),
        serveStaleOnError = true
    )

    private val watchlistCacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(5),
        staleWhileRevalidate = Duration.ofMinutes(30),
        serveStaleOnError = true
    )

    // ==================== Market Overview ====================

    override suspend fun getMarketStatus(): Result<MarketStatusResponse> {
        return try {
            val response = apiService.getMarketStatus()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get market status"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getIndices(): Result<List<IndexQuote>> {
        return cacheFirst(
            getCached = { cache.indices },
            getFromNetwork = {
                val response = apiService.getIndices()
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get indices")
                }
            },
            saveToCache = { indices ->
                cache.indices = indices
                cache.indicesCachedAt = Instant.now()
            },
            getCacheTimestamp = { cache.indicesCachedAt },
            config = indicesCacheConfig
        )
    }

    override suspend fun getTopMovers(
        moverType: String,
        index: String,
        limit: Int
    ): Result<List<TopMover>> {
        val cacheKey = "$moverType-$index-$limit"
        return cacheFirst(
            getCached = { cache.topMovers[cacheKey] },
            getFromNetwork = {
                val response = apiService.getTopMovers(moverType, index, limit)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get top movers")
                }
            },
            saveToCache = { movers ->
                cache.topMovers[cacheKey] = movers
                cache.topMoversCachedAt[cacheKey] = Instant.now()
            },
            getCacheTimestamp = { cache.topMoversCachedAt[cacheKey] },
            config = topMoversCacheConfig
        )
    }

    override suspend fun getFiiDiiActivity(days: Int): Result<List<FiiDiiActivity>> {
        return cacheFirst(
            getCached = { cache.fiiDiiActivity?.takeIf { cache.fiiDiiDays == days } },
            getFromNetwork = {
                val response = apiService.getFiiDiiActivity(days)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get FII/DII activity")
                }
            },
            saveToCache = { activity ->
                cache.fiiDiiActivity = activity
                cache.fiiDiiDays = days
                cache.fiiDiiCachedAt = Instant.now()
            },
            getCacheTimestamp = { cache.fiiDiiCachedAt },
            config = fiiDiiCacheConfig
        )
    }

    // ==================== Stocks ====================

    override suspend fun getStocks(
        index: String?,
        sector: String?,
        marketCap: String?,
        page: Int,
        pageSize: Int
    ): Result<PaginatedStocksResponse> {
        // No caching for paginated lists - always fetch fresh
        return try {
            val response = apiService.getStocks(index, sector, marketCap, page, pageSize)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get stocks"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun searchStocks(query: String, limit: Int): Result<List<StockSearchResult>> {
        // No caching for search - always fetch fresh
        return try {
            val response = apiService.searchStocks(query, limit)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to search stocks"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getStockDetail(symbol: String): Result<StockDetail> {
        return cacheFirst(
            getCached = { cache.stockDetails[symbol] },
            getFromNetwork = {
                val response = apiService.getStockDetail(symbol)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get stock detail")
                }
            },
            saveToCache = { detail ->
                cache.stockDetails[symbol] = detail
                cache.stockDetailsCachedAt[symbol] = Instant.now()
            },
            getCacheTimestamp = { cache.stockDetailsCachedAt[symbol] },
            config = stockDetailCacheConfig
        )
    }

    override suspend fun getStockQuote(symbol: String): Result<StockQuoteResponse> {
        // Quotes should always be fresh - no caching
        return try {
            val response = apiService.getStockQuote(symbol)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get stock quote"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getStockHistorical(
        symbol: String,
        fromDate: String?,
        toDate: String?,
        period: String
    ): Result<List<HistoricalPrice>> {
        // Historical data doesn't need aggressive caching
        return try {
            val response = apiService.getStockHistorical(symbol, fromDate, toDate, period)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get historical data"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    // ==================== Mutual Funds ====================

    override suspend fun getMutualFunds(
        category: String?,
        fundHouse: String?,
        page: Int,
        pageSize: Int
    ): Result<PaginatedMutualFundsResponse> {
        return try {
            val response = apiService.getMutualFunds(category, fundHouse, page, pageSize)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get mutual funds"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun searchMutualFunds(query: String, limit: Int): Result<List<MutualFundSearchResult>> {
        return try {
            val response = apiService.searchMutualFunds(query, limit)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to search mutual funds"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getMutualFundDetail(schemeCode: String): Result<MutualFundDetail> {
        return cacheFirst(
            getCached = { cache.mutualFundDetails[schemeCode] },
            getFromNetwork = {
                val response = apiService.getMutualFundDetail(schemeCode)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get mutual fund detail")
                }
            },
            saveToCache = { detail ->
                cache.mutualFundDetails[schemeCode] = detail
                cache.mutualFundDetailsCachedAt[schemeCode] = Instant.now()
            },
            getCacheTimestamp = { cache.mutualFundDetailsCachedAt[schemeCode] },
            config = stockDetailCacheConfig
        )
    }

    override suspend fun getMutualFundHistorical(
        schemeCode: String,
        fromDate: String?,
        toDate: String?,
        period: String
    ): Result<List<HistoricalNav>> {
        return try {
            val response = apiService.getMutualFundHistorical(schemeCode, fromDate, toDate, period)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get historical NAV"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    // ==================== Watchlists ====================

    override suspend fun getWatchlists(): Result<List<WatchlistResponse>> {
        return cacheFirst(
            getCached = { cache.watchlists },
            getFromNetwork = {
                val response = apiService.getWatchlists()
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get watchlists")
                }
            },
            saveToCache = { watchlists ->
                cache.watchlists = watchlists
                cache.watchlistsCachedAt = Instant.now()
            },
            getCacheTimestamp = { cache.watchlistsCachedAt },
            config = watchlistCacheConfig
        )
    }

    override suspend fun createWatchlist(
        name: String,
        description: String?,
        isDefault: Boolean
    ): Result<WatchlistResponse> {
        return try {
            val request = CreateWatchlistRequest(name, description, isDefault)
            val response = apiService.createWatchlist(request)
            if (response.isSuccessful && response.body() != null) {
                val watchlist = response.body()!!
                // Invalidate watchlists cache
                cache.watchlists = null
                cache.watchlistsCachedAt = null
                Result.success(watchlist)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to create watchlist"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getWatchlist(watchlistId: String): Result<WatchlistResponse> {
        return cacheFirst(
            getCached = { cache.watchlistDetails[watchlistId] },
            getFromNetwork = {
                val response = apiService.getWatchlist(watchlistId)
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get watchlist")
                }
            },
            saveToCache = { watchlist ->
                cache.watchlistDetails[watchlistId] = watchlist
                cache.watchlistDetailsCachedAt[watchlistId] = Instant.now()
            },
            getCacheTimestamp = { cache.watchlistDetailsCachedAt[watchlistId] },
            config = watchlistCacheConfig
        )
    }

    override suspend fun updateWatchlist(
        watchlistId: String,
        name: String?,
        description: String?,
        isDefault: Boolean?
    ): Result<WatchlistResponse> {
        return try {
            val request = UpdateWatchlistRequest(name, description, isDefault)
            val response = apiService.updateWatchlist(watchlistId, request)
            if (response.isSuccessful && response.body() != null) {
                val watchlist = response.body()!!
                // Update cache
                cache.watchlistDetails[watchlistId] = watchlist
                cache.watchlistDetailsCachedAt[watchlistId] = Instant.now()
                // Invalidate watchlists list cache
                cache.watchlists = null
                Result.success(watchlist)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to update watchlist"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun deleteWatchlist(watchlistId: String): Result<Unit> {
        return try {
            val response = apiService.deleteWatchlist(watchlistId)
            if (response.isSuccessful) {
                // Remove from cache
                cache.watchlistDetails.remove(watchlistId)
                cache.watchlistDetailsCachedAt.remove(watchlistId)
                cache.watchlists = null
                Result.success(Unit)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to delete watchlist"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun addWatchlistItem(
        watchlistId: String,
        symbol: String,
        itemType: String,
        schemeCode: String?,
        notes: String?,
        alertPriceAbove: BigDecimal?,
        alertPriceBelow: BigDecimal?
    ): Result<WatchlistItemResponse> {
        return try {
            val request = AddWatchlistItemRequest(
                symbol = symbol,
                itemType = itemType,
                schemeCode = schemeCode,
                notes = notes,
                alertPriceAbove = alertPriceAbove,
                alertPriceBelow = alertPriceBelow
            )
            val response = apiService.addWatchlistItem(watchlistId, request)
            if (response.isSuccessful && response.body() != null) {
                // Invalidate watchlist cache
                cache.watchlistDetails.remove(watchlistId)
                cache.watchlistDetailsCachedAt.remove(watchlistId)
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to add watchlist item"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun removeWatchlistItem(watchlistId: String, itemId: String): Result<Unit> {
        return try {
            val response = apiService.removeWatchlistItem(watchlistId, itemId)
            if (response.isSuccessful) {
                // Invalidate watchlist cache
                cache.watchlistDetails.remove(watchlistId)
                cache.watchlistDetailsCachedAt.remove(watchlistId)
                Result.success(Unit)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to remove watchlist item"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    // ==================== Cache Management ====================

    override suspend fun refreshIndices(): Result<List<IndexQuote>> {
        return try {
            val response = apiService.getIndices()
            if (response.isSuccessful && response.body() != null) {
                val indices = response.body()!!
                cache.indices = indices
                cache.indicesCachedAt = Instant.now()
                Result.success(indices)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to refresh indices"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun refreshWatchlists(): Result<List<WatchlistResponse>> {
        return try {
            val response = apiService.getWatchlists()
            if (response.isSuccessful && response.body() != null) {
                val watchlists = response.body()!!
                cache.watchlists = watchlists
                cache.watchlistsCachedAt = Instant.now()
                Result.success(watchlists)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to refresh watchlists"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun clearCache() {
        cache.clear()
    }
}

/**
 * In-memory cache for market data.
 */
private class MarketDataCache {
    // Indices
    var indices: List<IndexQuote>? = null
    var indicesCachedAt: Instant? = null

    // Top movers (keyed by moverType-index-limit)
    val topMovers = ConcurrentHashMap<String, List<TopMover>>()
    val topMoversCachedAt = ConcurrentHashMap<String, Instant>()

    // FII/DII
    var fiiDiiActivity: List<FiiDiiActivity>? = null
    var fiiDiiDays: Int = 0
    var fiiDiiCachedAt: Instant? = null

    // Stock details (keyed by symbol)
    val stockDetails = ConcurrentHashMap<String, StockDetail>()
    val stockDetailsCachedAt = ConcurrentHashMap<String, Instant>()

    // Mutual fund details (keyed by scheme code)
    val mutualFundDetails = ConcurrentHashMap<String, MutualFundDetail>()
    val mutualFundDetailsCachedAt = ConcurrentHashMap<String, Instant>()

    // Watchlists
    var watchlists: List<WatchlistResponse>? = null
    var watchlistsCachedAt: Instant? = null

    // Watchlist details (keyed by watchlist ID)
    val watchlistDetails = ConcurrentHashMap<String, WatchlistResponse>()
    val watchlistDetailsCachedAt = ConcurrentHashMap<String, Instant>()

    fun clear() {
        indices = null
        indicesCachedAt = null
        topMovers.clear()
        topMoversCachedAt.clear()
        fiiDiiActivity = null
        fiiDiiCachedAt = null
        stockDetails.clear()
        stockDetailsCachedAt.clear()
        mutualFundDetails.clear()
        mutualFundDetailsCachedAt.clear()
        watchlists = null
        watchlistsCachedAt = null
        watchlistDetails.clear()
        watchlistDetailsCachedAt.clear()
    }
}
