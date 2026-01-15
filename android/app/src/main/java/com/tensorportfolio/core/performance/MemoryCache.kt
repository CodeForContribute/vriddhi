package com.tensorportfolio.core.performance

import android.util.LruCache
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.concurrent.TimeUnit

/**
 * Generic in-memory cache with TTL support.
 * Used for caching API responses, computed values, and other expensive operations.
 */
class MemoryCache<K, V>(
    maxSize: Int = DEFAULT_MAX_SIZE,
    private val defaultTtlMs: Long = DEFAULT_TTL_MS
) {
    private val cache = LruCache<K, CacheEntry<V>>(maxSize)
    private val mutex = Mutex()

    data class CacheEntry<V>(
        val value: V,
        val expiresAt: Long
    ) {
        fun isExpired(): Boolean = System.currentTimeMillis() > expiresAt
    }

    suspend fun get(key: K): V? = mutex.withLock {
        val entry = cache.get(key) ?: return@withLock null
        if (entry.isExpired()) {
            cache.remove(key)
            return@withLock null
        }
        entry.value
    }

    suspend fun put(key: K, value: V, ttlMs: Long = defaultTtlMs) = mutex.withLock {
        val expiresAt = System.currentTimeMillis() + ttlMs
        cache.put(key, CacheEntry(value, expiresAt))
    }

    suspend fun remove(key: K) = mutex.withLock {
        cache.remove(key)
    }

    suspend fun clear() = mutex.withLock {
        cache.evictAll()
    }

    suspend fun getOrPut(key: K, ttlMs: Long = defaultTtlMs, defaultValue: suspend () -> V): V {
        get(key)?.let { return it }
        val value = defaultValue()
        put(key, value, ttlMs)
        return value
    }

    companion object {
        const val DEFAULT_MAX_SIZE = 100
        val DEFAULT_TTL_MS = TimeUnit.MINUTES.toMillis(5)

        // Common TTL values
        val TTL_SHORT = TimeUnit.MINUTES.toMillis(1)
        val TTL_MEDIUM = TimeUnit.MINUTES.toMillis(5)
        val TTL_LONG = TimeUnit.MINUTES.toMillis(15)
        val TTL_VERY_LONG = TimeUnit.HOURS.toMillis(1)
    }
}

/**
 * Singleton caches for common use cases
 */
object AppCaches {
    // Portfolio data cache (refreshes frequently during market hours)
    val portfolioCache = MemoryCache<String, Any>(
        maxSize = 50,
        defaultTtlMs = MemoryCache.TTL_SHORT
    )

    // Market data cache (prices, indices)
    val marketDataCache = MemoryCache<String, Any>(
        maxSize = 200,
        defaultTtlMs = MemoryCache.TTL_SHORT
    )

    // User preferences cache
    val preferencesCache = MemoryCache<String, Any>(
        maxSize = 50,
        defaultTtlMs = MemoryCache.TTL_VERY_LONG
    )

    // Static data cache (broker info, tax rates)
    val staticDataCache = MemoryCache<String, Any>(
        maxSize = 100,
        defaultTtlMs = MemoryCache.TTL_VERY_LONG
    )

    // Analytics cache (risk metrics, factor exposures)
    val analyticsCache = MemoryCache<String, Any>(
        maxSize = 50,
        defaultTtlMs = MemoryCache.TTL_MEDIUM
    )

    /**
     * Clear all caches (useful on logout)
     */
    suspend fun clearAll() {
        portfolioCache.clear()
        marketDataCache.clear()
        preferencesCache.clear()
        staticDataCache.clear()
        analyticsCache.clear()
    }

    /**
     * Clear user-specific caches (portfolio, analytics)
     */
    suspend fun clearUserData() {
        portfolioCache.clear()
        analyticsCache.clear()
    }
}

/**
 * Cache key builders for consistent key generation
 */
object CacheKeys {
    // Portfolio
    fun portfolioList(userId: String) = "portfolio_list_$userId"
    fun portfolioDetail(portfolioId: String) = "portfolio_detail_$portfolioId"
    fun portfolioSummary(portfolioId: String) = "portfolio_summary_$portfolioId"
    fun holdings(portfolioId: String) = "holdings_$portfolioId"
    fun holdingDetail(holdingId: String) = "holding_$holdingId"

    // Market
    fun stockPrice(symbol: String) = "price_$symbol"
    fun marketRegime() = "market_regime"
    fun indices() = "market_indices"

    // Analytics
    fun riskMetrics(portfolioId: String) = "risk_$portfolioId"
    fun factorExposures(portfolioId: String) = "factors_$portfolioId"
    fun taxSummary(portfolioId: String) = "tax_$portfolioId"

    // User
    fun userProfile(userId: String) = "user_$userId"
    fun kycStatus(userId: String) = "kyc_$userId"
    fun connectedBrokers(userId: String) = "brokers_$userId"
}
