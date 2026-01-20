package com.tensorportfolio.domain.repositories

import com.tensorportfolio.data.network.OptimizationResultResponse
import com.tensorportfolio.data.network.OptimizationStatusResponse
import com.tensorportfolio.presentation.screens.optimize.OptimizationConfig

/**
 * Repository interface for portfolio optimization operations.
 */
interface OptimizationRepository {
    /**
     * Run portfolio optimization with the given configuration.
     * Returns the job ID for tracking the optimization progress.
     */
    suspend fun runOptimization(
        portfolioId: String,
        config: OptimizationConfig
    ): Result<String>

    /**
     * Get the status of a running optimization job.
     */
    suspend fun getOptimizationStatus(jobId: String): Result<OptimizationStatusResponse>

    /**
     * Get the result of a completed optimization job.
     */
    suspend fun getOptimizationResult(jobId: String): Result<OptimizationResultResponse>

    /**
     * Get cached optimization result for a portfolio.
     * Returns null if no cached result is available or if it's expired.
     */
    suspend fun getCachedResult(portfolioId: String): OptimizationResultResponse?

    /**
     * Save optimization result to cache.
     */
    suspend fun cacheResult(portfolioId: String, result: OptimizationResultResponse)

    /**
     * Clear cached result for a portfolio.
     */
    suspend fun clearCachedResult(portfolioId: String)
}
