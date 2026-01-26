package com.tensorportfolio.data.network.interceptors

import android.util.Log
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException
import kotlin.math.min

/**
 * Interceptor that handles HTTP 429 (Too Many Requests) responses.
 * Respects the Retry-After header and waits before retrying.
 */
class RateLimitInterceptor(
    private val maxRetries: Int = 3,
    private val defaultRetryAfterMs: Long = 1000
) : Interceptor {

    companion object {
        private const val TAG = "RateLimitInterceptor"
        private const val HTTP_TOO_MANY_REQUESTS = 429
        private const val RETRY_AFTER_HEADER = "Retry-After"
        private const val MAX_RETRY_AFTER_MS = 60000L // 60 seconds max wait
    }

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        var response = chain.proceed(request)
        var retryCount = 0

        while (response.code == HTTP_TOO_MANY_REQUESTS && retryCount < maxRetries) {
            val retryAfter = parseRetryAfter(response)
            response.close()

            Log.d(TAG, "Rate limited, waiting ${retryAfter}ms before retry (attempt ${retryCount + 1}/$maxRetries)")

            try {
                Thread.sleep(retryAfter)
            } catch (e: InterruptedException) {
                Thread.currentThread().interrupt()
                throw IOException("Rate limit retry interrupted", e)
            }

            retryCount++
            response = chain.proceed(request)
        }

        return response
    }

    /**
     * Parse the Retry-After header.
     * Can be either seconds (integer) or HTTP-date format.
     */
    private fun parseRetryAfter(response: Response): Long {
        val retryAfterHeader = response.header(RETRY_AFTER_HEADER)

        if (retryAfterHeader == null) {
            return defaultRetryAfterMs
        }

        return try {
            // Try to parse as seconds
            val seconds = retryAfterHeader.toLongOrNull()
            if (seconds != null) {
                min(seconds * 1000, MAX_RETRY_AFTER_MS)
            } else {
                // Could be HTTP-date format, use default
                defaultRetryAfterMs
            }
        } catch (e: Exception) {
            Log.w(TAG, "Could not parse Retry-After header: $retryAfterHeader", e)
            defaultRetryAfterMs
        }
    }
}
