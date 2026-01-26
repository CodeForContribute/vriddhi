package com.tensorportfolio.data.network.interceptors

import android.util.Log
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException
import kotlin.math.min
import kotlin.math.pow

/**
 * Interceptor that implements exponential backoff retry for network errors.
 * Does not retry on HTTP errors (those should be handled by the caller).
 */
class RetryInterceptor(
    private val maxRetries: Int = 3,
    private val initialDelayMs: Long = 1000,
    private val maxDelayMs: Long = 10000
) : Interceptor {

    companion object {
        private const val TAG = "RetryInterceptor"
    }

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        var lastException: IOException? = null
        var retryCount = 0

        while (retryCount <= maxRetries) {
            try {
                val response = chain.proceed(request)

                // Don't retry on successful responses or client errors
                if (response.isSuccessful || response.code in 400..499) {
                    return response
                }

                // Retry on server errors (5xx) except for some specific ones
                if (response.code in 500..599) {
                    response.close()

                    if (retryCount < maxRetries) {
                        val delay = calculateDelay(retryCount)
                        Log.d(TAG, "Server error ${response.code}, retrying in ${delay}ms (attempt ${retryCount + 1}/$maxRetries)")
                        Thread.sleep(delay)
                        retryCount++
                        continue
                    }
                }

                return response

            } catch (e: IOException) {
                lastException = e

                if (retryCount < maxRetries) {
                    val delay = calculateDelay(retryCount)
                    Log.d(TAG, "Network error, retrying in ${delay}ms (attempt ${retryCount + 1}/$maxRetries): ${e.message}")
                    try {
                        Thread.sleep(delay)
                    } catch (ie: InterruptedException) {
                        Thread.currentThread().interrupt()
                        throw IOException("Retry interrupted", ie)
                    }
                    retryCount++
                } else {
                    Log.e(TAG, "Max retries ($maxRetries) exceeded", e)
                    throw e
                }
            }
        }

        throw lastException ?: IOException("Unknown error after $maxRetries retries")
    }

    /**
     * Calculate exponential backoff delay with jitter.
     */
    private fun calculateDelay(retryCount: Int): Long {
        val exponentialDelay = (initialDelayMs * 2.0.pow(retryCount.toDouble())).toLong()
        val delayWithJitter = exponentialDelay + (Math.random() * initialDelayMs).toLong()
        return min(delayWithJitter, maxDelayMs)
    }
}
