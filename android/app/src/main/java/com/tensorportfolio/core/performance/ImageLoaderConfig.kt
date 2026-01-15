package com.tensorportfolio.core.performance

import android.content.Context
import coil.ImageLoader
import coil.disk.DiskCache
import coil.memory.MemoryCache
import coil.request.CachePolicy
import coil.util.DebugLogger
import com.tensorportfolio.BuildConfig
import okhttp3.OkHttpClient
import java.io.File

/**
 * Optimized image loader configuration using Coil.
 * Provides efficient caching for stock logos, broker icons, and chart images.
 */
object ImageLoaderConfig {

    private const val MEMORY_CACHE_PERCENT = 0.25 // 25% of app memory
    private const val DISK_CACHE_SIZE = 100L * 1024 * 1024 // 100 MB
    private const val DISK_CACHE_DIR = "image_cache"

    /**
     * Creates an optimized ImageLoader with memory and disk caching
     */
    fun createImageLoader(context: Context, okHttpClient: OkHttpClient? = null): ImageLoader {
        return ImageLoader.Builder(context)
            .memoryCache {
                MemoryCache.Builder(context)
                    .maxSizePercent(MEMORY_CACHE_PERCENT)
                    .build()
            }
            .diskCache {
                DiskCache.Builder()
                    .directory(File(context.cacheDir, DISK_CACHE_DIR))
                    .maxSizeBytes(DISK_CACHE_SIZE)
                    .build()
            }
            .respectCacheHeaders(true)
            .networkCachePolicy(CachePolicy.ENABLED)
            .diskCachePolicy(CachePolicy.ENABLED)
            .memoryCachePolicy(CachePolicy.ENABLED)
            .crossfade(true)
            .crossfade(200)
            .apply {
                okHttpClient?.let { okHttpClient(it) }
                if (BuildConfig.DEBUG) {
                    logger(DebugLogger())
                }
            }
            .build()
    }

    /**
     * Stock logo URL builder
     */
    object StockLogos {
        private const val BASE_URL = "https://assets.tensorportfolio.com/logos"

        fun getLogoUrl(symbol: String, exchange: String = "NSE"): String {
            return "$BASE_URL/${exchange.lowercase()}/${symbol.lowercase()}.png"
        }

        fun getFallbackUrl(): String {
            return "$BASE_URL/default_stock.png"
        }
    }

    /**
     * Broker logo URL builder
     */
    object BrokerLogos {
        private const val BASE_URL = "https://assets.tensorportfolio.com/brokers"

        fun getLogoUrl(broker: String): String {
            return "$BASE_URL/${broker.lowercase()}.png"
        }

        fun getBrokerLogo(brokerType: String): String = when (brokerType.lowercase()) {
            "zerodha" -> "$BASE_URL/zerodha.png"
            "upstox" -> "$BASE_URL/upstox.png"
            "groww" -> "$BASE_URL/groww.png"
            else -> "$BASE_URL/default_broker.png"
        }
    }
}

/**
 * Extension functions for common image loading scenarios
 */
object ImageLoadingPresets {
    // Small thumbnail (list items)
    const val THUMBNAIL_SIZE = 48

    // Medium icon (cards, headers)
    const val ICON_SIZE = 64

    // Large image (detail screens)
    const val LARGE_SIZE = 128

    // Chart image dimensions
    const val CHART_WIDTH = 400
    const val CHART_HEIGHT = 200
}
