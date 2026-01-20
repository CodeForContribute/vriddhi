package com.tensorportfolio.presentation.screens.optimize

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.RecommendationItem
import com.tensorportfolio.domain.repositories.OptimizationRepository
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

data class OptimizationConfig(
    val riskAversion: Double = 1.0,
    val taxAwareness: Boolean = true,
    val rebalanceThreshold: Double = 0.05,
    val maxTurnover: Double = 0.25
)

enum class OptimizationStatus {
    IDLE,
    RUNNING,
    COMPLETED,
    FAILED
}

data class OptimizationResult(
    val expectedReturn: Double,
    val expectedVolatility: Double,
    val sharpeRatio: Double,
    val recommendations: List<Recommendation>
)

data class Recommendation(
    val symbol: String,
    val currentWeight: Double,
    val targetWeight: Double,
    val action: String,
    val quantity: Int
)

data class OptimizationUiState(
    val config: OptimizationConfig = OptimizationConfig(),
    val selectedPortfolioId: String? = null,
    val status: OptimizationStatus? = null,
    val progress: Int = 0,
    val result: OptimizationResult? = null,
    val errorMessage: String? = null
)

class OptimizationViewModel(
    private val optimizationRepository: OptimizationRepository,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(OptimizationUiState())
    val uiState: StateFlow<OptimizationUiState> = _uiState.asStateFlow()

    private var jobId: String? = null

    fun loadPortfolio() {
        val portfolioId = sharedPreferences.getString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, null)
        _uiState.update { it.copy(selectedPortfolioId = portfolioId) }

        // Try to load cached result
        portfolioId?.let { loadCachedResult(it) }
    }

    private fun loadCachedResult(portfolioId: String) {
        viewModelScope.launch {
            val cachedResult = optimizationRepository.getCachedResult(portfolioId)
            if (cachedResult != null) {
                val result = OptimizationResult(
                    expectedReturn = cachedResult.expectedReturn,
                    expectedVolatility = cachedResult.expectedVolatility,
                    sharpeRatio = cachedResult.sharpeRatio,
                    recommendations = cachedResult.recommendations.map { rec ->
                        Recommendation(
                            symbol = rec.symbol,
                            currentWeight = rec.currentWeight,
                            targetWeight = rec.targetWeight,
                            action = rec.action,
                            quantity = rec.quantity
                        )
                    }
                )
                _uiState.update {
                    it.copy(
                        result = result,
                        status = OptimizationStatus.COMPLETED
                    )
                }
            }
        }
    }

    fun updateConfig(config: OptimizationConfig) {
        _uiState.update { it.copy(config = config) }
    }

    fun runOptimization() {
        val portfolioId = _uiState.value.selectedPortfolioId ?: return

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    status = OptimizationStatus.RUNNING,
                    progress = 0,
                    result = null,
                    errorMessage = null
                )
            }

            val config = _uiState.value.config
            optimizationRepository.runOptimization(portfolioId, config).fold(
                onSuccess = { newJobId ->
                    jobId = newJobId
                    pollStatus(portfolioId)
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            status = OptimizationStatus.FAILED,
                            errorMessage = error.message ?: "Failed to start optimization"
                        )
                    }
                }
            )
        }
    }

    private suspend fun pollStatus(portfolioId: String) {
        val currentJobId = jobId ?: return

        while (_uiState.value.status == OptimizationStatus.RUNNING) {
            delay(2000) // 2 seconds

            optimizationRepository.getOptimizationStatus(currentJobId).fold(
                onSuccess = { statusResponse ->
                    _uiState.update {
                        it.copy(progress = statusResponse.progress ?: 0)
                    }

                    when (statusResponse.status) {
                        "completed" -> {
                            fetchResult(portfolioId)
                            _uiState.update { it.copy(status = OptimizationStatus.COMPLETED) }
                        }
                        "failed" -> {
                            _uiState.update {
                                it.copy(
                                    status = OptimizationStatus.FAILED,
                                    errorMessage = "Optimization failed. Please try again."
                                )
                            }
                        }
                    }
                },
                onFailure = {
                    // Continue polling on error
                }
            )
        }
    }

    private suspend fun fetchResult(portfolioId: String) {
        val currentJobId = jobId ?: return

        optimizationRepository.getOptimizationResult(currentJobId).fold(
            onSuccess = { resultResponse ->
                // Cache the result
                optimizationRepository.cacheResult(portfolioId, resultResponse)

                val result = OptimizationResult(
                    expectedReturn = resultResponse.expectedReturn,
                    expectedVolatility = resultResponse.expectedVolatility,
                    sharpeRatio = resultResponse.sharpeRatio,
                    recommendations = resultResponse.recommendations.map { rec ->
                        Recommendation(
                            symbol = rec.symbol,
                            currentWeight = rec.currentWeight,
                            targetWeight = rec.targetWeight,
                            action = rec.action,
                            quantity = rec.quantity
                        )
                    }
                )

                _uiState.update { it.copy(result = result) }
            },
            onFailure = { error ->
                _uiState.update {
                    it.copy(errorMessage = error.message ?: "Failed to fetch result")
                }
            }
        )
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }
}
