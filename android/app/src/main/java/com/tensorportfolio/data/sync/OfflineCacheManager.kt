package com.tensorportfolio.data.sync

import android.content.Context
import android.util.Log
import com.tensorportfolio.data.local.database.dao.HoldingDao
import com.tensorportfolio.data.local.database.dao.PortfolioDao
import com.tensorportfolio.data.local.database.dao.PriceDao
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.time.Duration
import java.time.Instant

/**
 * Manages offline cache for the app.
 * Handles cache invalidation, cleanup, and size management.
 */
class OfflineCacheManager(
    private val context: Context,
    private val portfolioDao: PortfolioDao,
    private val holdingDao: HoldingDao,
    private val priceDao: PriceDao
) {
    companion object {
        private const val TAG = "OfflineCacheManager"

        // Cache expiration durations
        val PORTFOLIO_CACHE_DURATION: Duration = Duration.ofHours(24)
        val HOLDINGS_CACHE_DURATION: Duration = Duration.ofHours(12)
        val PRICE_CACHE_DURATION: Duration = Duration.ofMinutes(15)

        // Maximum cache size in bytes (50 MB)
        private const val MAX_CACHE_SIZE_BYTES = 50 * 1024 * 1024L
    }

    /**
     * Get the current cache size in bytes.
     */
    suspend fun getCacheSize(): Long = withContext(Dispatchers.IO) {
        try {
            val dbFile = context.getDatabasePath("tensor_portfolio_db")
            if (dbFile.exists()) {
                dbFile.length()
            } else {
                0L
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error getting cache size", e)
            0L
        }
    }

    /**
     * Get formatted cache size string.
     */
    suspend fun getFormattedCacheSize(): String {
        val sizeBytes = getCacheSize()
        return formatSize(sizeBytes)
    }

    /**
     * Check if cache is below size limit.
     */
    suspend fun isCacheWithinLimit(): Boolean {
        return getCacheSize() < MAX_CACHE_SIZE_BYTES
    }

    /**
     * Clear expired prices from cache.
     */
    suspend fun clearExpiredPrices() = withContext(Dispatchers.IO) {
        try {
            val expirationTime = Instant.now().minus(PRICE_CACHE_DURATION)
            priceDao.deleteOlderThan(expirationTime)
            Log.d(TAG, "Cleared expired prices")
        } catch (e: Exception) {
            Log.e(TAG, "Error clearing expired prices", e)
        }
    }

    /**
     * Clear all cached data.
     */
    suspend fun clearAllCache() = withContext(Dispatchers.IO) {
        try {
            portfolioDao.deleteAll()
            holdingDao.deleteAll()
            priceDao.deleteAll()
            Log.d(TAG, "Cleared all cache")
        } catch (e: Exception) {
            Log.e(TAG, "Error clearing cache", e)
        }
    }

    /**
     * Clear cache for a specific portfolio.
     */
    suspend fun clearPortfolioCache(portfolioId: String) = withContext(Dispatchers.IO) {
        try {
            holdingDao.deleteByPortfolio(portfolioId)
            portfolioDao.deleteById(portfolioId)
            Log.d(TAG, "Cleared cache for portfolio: $portfolioId")
        } catch (e: Exception) {
            Log.e(TAG, "Error clearing portfolio cache", e)
        }
    }

    /**
     * Mark all portfolios as stale.
     * This forces a network refresh on next access.
     */
    suspend fun invalidatePortfolioCache() = withContext(Dispatchers.IO) {
        try {
            portfolioDao.markAllStale()
            Log.d(TAG, "Invalidated portfolio cache")
        } catch (e: Exception) {
            Log.e(TAG, "Error invalidating portfolio cache", e)
        }
    }

    /**
     * Perform cache maintenance.
     * Clears expired data and trims if over size limit.
     */
    suspend fun performMaintenance() = withContext(Dispatchers.IO) {
        Log.d(TAG, "Starting cache maintenance")

        // Clear expired prices
        clearExpiredPrices()

        // Check if we need to reduce cache size
        if (!isCacheWithinLimit()) {
            Log.w(TAG, "Cache over limit, trimming...")
            // Clear oldest prices first
            priceDao.deleteAll()
        }

        Log.d(TAG, "Cache maintenance complete. Size: ${getFormattedCacheSize()}")
    }

    /**
     * Get cache statistics.
     */
    suspend fun getCacheStats(): CacheStats = withContext(Dispatchers.IO) {
        CacheStats(
            totalSize = getCacheSize(),
            portfolioCount = portfolioDao.count(),
            holdingsCount = holdingDao.getAll().size,
            pricesCount = priceDao.getAll().size
        )
    }

    /**
     * Format byte size to human readable string.
     */
    private fun formatSize(bytes: Long): String {
        return when {
            bytes < 1024 -> "$bytes B"
            bytes < 1024 * 1024 -> "${bytes / 1024} KB"
            else -> "${bytes / (1024 * 1024)} MB"
        }
    }
}

/**
 * Cache statistics.
 */
data class CacheStats(
    val totalSize: Long,
    val portfolioCount: Int,
    val holdingsCount: Int,
    val pricesCount: Int
) {
    val formattedSize: String
        get() = when {
            totalSize < 1024 -> "$totalSize B"
            totalSize < 1024 * 1024 -> "${totalSize / 1024} KB"
            else -> "${totalSize / (1024 * 1024)} MB"
        }
}
