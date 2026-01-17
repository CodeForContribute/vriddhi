package com.tensorportfolio.data.repositories

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import java.time.Duration
import java.time.Instant

/**
 * Configuration for cache behavior.
 */
data class CacheConfig(
    /**
     * Maximum age for cache data to be considered fresh.
     * If data is older than this, we should fetch from network.
     */
    val maxAge: Duration = Duration.ofMinutes(5),

    /**
     * Duration during which stale cache can be served while revalidating.
     * This enables the "stale-while-revalidate" pattern.
     */
    val staleWhileRevalidate: Duration = Duration.ofMinutes(30),

    /**
     * Whether to serve stale cache on network failure.
     */
    val serveStaleOnError: Boolean = true
)

/**
 * Result of a cache-first operation.
 */
sealed class CacheResult<T> {
    data class Fresh<T>(val data: T) : CacheResult<T>()
    data class Stale<T>(val data: T, val isRevalidating: Boolean = false) : CacheResult<T>()
    data class Error<T>(val error: Throwable, val staleData: T? = null) : CacheResult<T>()
}

/**
 * Implements the cache-first strategy with stale-while-revalidate support.
 *
 * Flow:
 * 1. Check if cached data exists and is fresh -> return cached
 * 2. If cached data is stale but within stale window -> return stale + revalidate in background
 * 3. If no cache or expired -> fetch from network, cache, and return
 * 4. On network error + stale cache available -> return stale cache
 *
 * @param getCached Function to retrieve cached data
 * @param getFromNetwork Function to fetch data from network
 * @param saveToCache Function to save data to cache
 * @param getCacheTimestamp Function to get the timestamp when data was cached
 * @param config Cache configuration
 */
suspend fun <T> cacheFirst(
    getCached: suspend () -> T?,
    getFromNetwork: suspend () -> T,
    saveToCache: suspend (T) -> Unit,
    getCacheTimestamp: suspend () -> Instant?,
    config: CacheConfig = CacheConfig()
): Result<T> {
    val cachedData = getCached()
    val cacheTimestamp = getCacheTimestamp()
    val now = Instant.now()

    // Check if cache is fresh
    if (cachedData != null && cacheTimestamp != null) {
        val cacheAge = Duration.between(cacheTimestamp, now)

        if (cacheAge < config.maxAge) {
            // Cache is fresh, return it
            return Result.success(cachedData)
        }

        // Cache is stale but within stale-while-revalidate window
        if (cacheAge < config.maxAge.plus(config.staleWhileRevalidate)) {
            // Try to revalidate from network
            return try {
                val networkData = getFromNetwork()
                saveToCache(networkData)
                Result.success(networkData)
            } catch (e: Exception) {
                // Network failed, serve stale cache if allowed
                if (config.serveStaleOnError) {
                    Result.success(cachedData)
                } else {
                    Result.failure(e)
                }
            }
        }
    }

    // No valid cache, must fetch from network
    return try {
        val networkData = getFromNetwork()
        saveToCache(networkData)
        Result.success(networkData)
    } catch (e: Exception) {
        // Network failed, try to serve stale cache as last resort
        if (config.serveStaleOnError && cachedData != null) {
            Result.success(cachedData)
        } else {
            Result.failure(e)
        }
    }
}

/**
 * Cache-first strategy that emits as a Flow.
 * Emits cached data first (if available), then network data.
 */
fun <T> cacheFirstFlow(
    getCached: suspend () -> T?,
    getFromNetwork: suspend () -> T,
    saveToCache: suspend (T) -> Unit,
    getCacheTimestamp: suspend () -> Instant?,
    config: CacheConfig = CacheConfig()
): Flow<CacheResult<T>> = flow {
    val cachedData = getCached()
    val cacheTimestamp = getCacheTimestamp()
    val now = Instant.now()

    // Emit cached data first if available
    if (cachedData != null && cacheTimestamp != null) {
        val cacheAge = Duration.between(cacheTimestamp, now)
        val isFresh = cacheAge < config.maxAge

        if (isFresh) {
            emit(CacheResult.Fresh(cachedData))
            return@flow
        } else {
            // Emit stale data while we revalidate
            emit(CacheResult.Stale(cachedData, isRevalidating = true))
        }
    }

    // Fetch from network
    try {
        val networkData = getFromNetwork()
        saveToCache(networkData)
        emit(CacheResult.Fresh(networkData))
    } catch (e: Exception) {
        if (cachedData != null && config.serveStaleOnError) {
            emit(CacheResult.Stale(cachedData, isRevalidating = false))
        } else {
            emit(CacheResult.Error(e, cachedData))
        }
    }
}

/**
 * Simple cache-first for when you just want the data without the complexity.
 * Returns cached data immediately if available, then fetches from network.
 */
suspend fun <T> simpleCacheFirst(
    getCached: suspend () -> T?,
    getFromNetwork: suspend () -> T,
    saveToCache: suspend (T) -> Unit
): Result<T> {
    // Check cache first
    val cachedData = getCached()
    if (cachedData != null) {
        return Result.success(cachedData)
    }

    // Fetch from network
    return try {
        val networkData = getFromNetwork()
        saveToCache(networkData)
        Result.success(networkData)
    } catch (e: Exception) {
        Result.failure(e)
    }
}
