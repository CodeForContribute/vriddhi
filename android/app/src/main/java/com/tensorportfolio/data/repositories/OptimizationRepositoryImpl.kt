package com.tensorportfolio.data.repositories

import android.content.SharedPreferences
import com.squareup.moshi.Moshi
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.OptimizationResultResponse
import com.tensorportfolio.data.network.OptimizationStatusResponse
import com.tensorportfolio.domain.repositories.OptimizationRepository
import com.tensorportfolio.presentation.screens.optimize.OptimizationConfig
import java.time.Duration
import java.time.Instant

class OptimizationRepositoryImpl(
    private val apiService: ApiService,
    private val moshi: Moshi,
    private val sharedPreferences: SharedPreferences
) : OptimizationRepository {

    companion object {
        private const val CACHE_KEY_PREFIX = "optimization_result_"
        private const val CACHE_TIMESTAMP_PREFIX = "optimization_timestamp_"
        private val CACHE_MAX_AGE = Duration.ofHours(24)
    }

    override suspend fun runOptimization(
        portfolioId: String,
        config: OptimizationConfig
    ): Result<String> {
        return try {
            val response = apiService.runOptimization(
                portfolioId = portfolioId,
                riskAversion = config.riskAversion,
                taxAwareness = config.taxAwareness
            )
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!.jobId)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to start optimization"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getOptimizationStatus(jobId: String): Result<OptimizationStatusResponse> {
        return try {
            val response = apiService.getOptimizationStatus(jobId)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get status"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getOptimizationResult(jobId: String): Result<OptimizationResultResponse> {
        return try {
            val response = apiService.getOptimizationResult(jobId)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get result"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getCachedResult(portfolioId: String): OptimizationResultResponse? {
        val cacheKey = "$CACHE_KEY_PREFIX$portfolioId"
        val timestampKey = "$CACHE_TIMESTAMP_PREFIX$portfolioId"

        val cachedJson = sharedPreferences.getString(cacheKey, null) ?: return null
        val cachedTimestamp = sharedPreferences.getLong(timestampKey, 0)

        // Check if cache is expired
        val cacheAge = Duration.between(Instant.ofEpochMilli(cachedTimestamp), Instant.now())
        if (cacheAge > CACHE_MAX_AGE) {
            // Cache expired, clear it
            clearCachedResult(portfolioId)
            return null
        }

        return try {
            val adapter = moshi.adapter(OptimizationResultResponse::class.java)
            adapter.fromJson(cachedJson)
        } catch (e: Exception) {
            null
        }
    }

    override suspend fun cacheResult(portfolioId: String, result: OptimizationResultResponse) {
        val cacheKey = "$CACHE_KEY_PREFIX$portfolioId"
        val timestampKey = "$CACHE_TIMESTAMP_PREFIX$portfolioId"

        try {
            val adapter = moshi.adapter(OptimizationResultResponse::class.java)
            val json = adapter.toJson(result)

            sharedPreferences.edit()
                .putString(cacheKey, json)
                .putLong(timestampKey, Instant.now().toEpochMilli())
                .apply()
        } catch (e: Exception) {
            // Silently fail cache write
        }
    }

    override suspend fun clearCachedResult(portfolioId: String) {
        val cacheKey = "$CACHE_KEY_PREFIX$portfolioId"
        val timestampKey = "$CACHE_TIMESTAMP_PREFIX$portfolioId"

        sharedPreferences.edit()
            .remove(cacheKey)
            .remove(timestampKey)
            .apply()
    }
}
