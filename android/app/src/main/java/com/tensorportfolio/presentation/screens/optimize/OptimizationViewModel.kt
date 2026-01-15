package com.tensorportfolio.presentation.screens.optimize

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.RecommendationItem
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
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(OptimizationUiState())
    val uiState: StateFlow<OptimizationUiState> = _uiState.asStateFlow()

    private var jobId: String? = null

    fun loadPortfolio() {
        val portfolioId = sharedPreferences.getString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, null)
        _uiState.update { it.copy(selectedPortfolioId = portfolioId) }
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

            try {
                // Start optimization
                val config = _uiState.value.config
                val response = apiService.runOptimization(
                    portfolioId = portfolioId,
                    riskAversion = config.riskAversion,
                    taxAwareness = config.taxAwareness
                )

                if (response.isSuccessful && response.body() != null) {
                    jobId = response.body()!!.jobId
                    pollStatus()
                } else {
                    _uiState.update {
                        it.copy(
                            status = OptimizationStatus.FAILED,
                            errorMessage = "Failed to start optimization"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        status = OptimizationStatus.FAILED,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    private suspend fun pollStatus() {
        val currentJobId = jobId ?: return

        while (_uiState.value.status == OptimizationStatus.RUNNING) {
            delay(2000) // 2 seconds

            try {
                val response = apiService.getOptimizationStatus(currentJobId)
                if (response.isSuccessful && response.body() != null) {
                    val statusResponse = response.body()!!

                    _uiState.update {
                        it.copy(progress = statusResponse.progress ?: 0)
                    }

                    when (statusResponse.status) {
                        "completed" -> {
                            fetchResult()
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
                }
            } catch (e: Exception) {
                // Continue polling
            }
        }
    }

    private suspend fun fetchResult() {
        val currentJobId = jobId ?: return

        try {
            val response = apiService.getOptimizationResult(currentJobId)
            if (response.isSuccessful && response.body() != null) {
                val resultResponse = response.body()!!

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
            }
        } catch (e: Exception) {
            _uiState.update {
                it.copy(errorMessage = e.message ?: "Failed to fetch result")
            }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }
}
