package com.tensorportfolio.presentation.screens.analytics

import android.content.SharedPreferences
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

data class RiskMetrics(
    val var95: Double,
    val cvar95: Double,
    val volatility: Double,
    val beta: Double,
    val sharpeRatio: Double,
    val maxDrawdown: Double,
    val riskScore: Float = 0f  // 0-100 score for the risk gauge
)

data class FactorExposure(
    val factor: String,
    val value: Double
)

enum class StressSeverity {
    LOW, MEDIUM, HIGH
}

data class StressTestResult(
    val scenario: String,
    val description: String,
    val impact: Double,
    val estimatedPnL: BigDecimal,
    val severity: StressSeverity
)

data class RiskBucket(
    val label: String,
    val percentage: Double,
    val color: Color
)

data class RiskAnalyticsUiState(
    val isLoading: Boolean = false,
    val riskMetrics: RiskMetrics? = null,
    val factorExposures: List<FactorExposure> = emptyList(),
    val stressTestResults: List<StressTestResult> = emptyList(),
    val riskDistribution: List<RiskBucket> = emptyList(),
    val errorMessage: String? = null
)

class RiskAnalyticsViewModel(
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(RiskAnalyticsUiState())
    val uiState: StateFlow<RiskAnalyticsUiState> = _uiState.asStateFlow()

    fun loadAnalytics() {
        val portfolioId = sharedPreferences.getString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, null)
            ?: return

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            // Load data in parallel
            val metricsDeferred = async { loadRiskMetrics(portfolioId) }
            val exposuresDeferred = async { loadFactorExposures(portfolioId) }
            val stressTestsDeferred = async { loadStressTests() }

            metricsDeferred.await()
            exposuresDeferred.await()
            stressTestsDeferred.await()

            // Generate risk distribution
            generateRiskDistribution()

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    private suspend fun loadRiskMetrics(portfolioId: String) {
        try {
            val response = apiService.getRiskMetrics(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    // Calculate risk score based on various metrics (0-100 scale)
                    val riskScore = calculateRiskScore(
                        var95 = data.var95,
                        volatility = data.volatility,
                        beta = data.beta,
                        maxDrawdown = data.maxDrawdown ?: 0.15
                    )
                    val metrics = RiskMetrics(
                        var95 = data.var95,
                        cvar95 = data.cvar95,
                        volatility = data.volatility,
                        beta = data.beta,
                        sharpeRatio = data.sharpeRatio,
                        maxDrawdown = data.maxDrawdown ?: 0.15,
                        riskScore = riskScore
                    )
                    _uiState.update { it.copy(riskMetrics = metrics) }
                }
            }
        } catch (e: Exception) {
            // Log error
        }
    }

    private fun calculateRiskScore(var95: Double, volatility: Double, beta: Double, maxDrawdown: Double): Float {
        // Risk score calculation: higher values = higher risk
        // VaR contribution (0-30 points): VaR of 5% = 30 points
        val varScore = (var95 * 100 / 5.0 * 30).coerceIn(0.0, 30.0)

        // Volatility contribution (0-30 points): 30% volatility = 30 points
        val volScore = (volatility * 100 / 30.0 * 30).coerceIn(0.0, 30.0)

        // Beta contribution (0-20 points): beta of 1.5 = 20 points
        val betaScore = ((beta - 0.5) / 1.0 * 20).coerceIn(0.0, 20.0)

        // Max drawdown contribution (0-20 points): 30% drawdown = 20 points
        val drawdownScore = (maxDrawdown * 100 / 30.0 * 20).coerceIn(0.0, 20.0)

        return (varScore + volScore + betaScore + drawdownScore).toFloat().coerceIn(0f, 100f)
    }

    private suspend fun loadFactorExposures(portfolioId: String) {
        try {
            val response = apiService.getFactorExposures(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    val exposures = data.exposures.map { (key, value) ->
                        FactorExposure(
                            factor = key.replace("_", " ").replaceFirstChar { it.uppercase() },
                            value = value
                        )
                    }.sortedBy { it.factor }
                    _uiState.update { it.copy(factorExposures = exposures) }
                }
            }
        } catch (e: Exception) {
            // Log error
        }
    }

    private suspend fun loadStressTests() {
        // Generate sample stress test scenarios
        val portfolioValue = BigDecimal("1000000") // Sample value

        val results = listOf(
            StressTestResult(
                scenario = "Market Crash (-20%)",
                description = "Global market downturn similar to 2020",
                impact = -0.22,
                estimatedPnL = portfolioValue.multiply(BigDecimal("-0.22")),
                severity = StressSeverity.HIGH
            ),
            StressTestResult(
                scenario = "Rate Hike (+100bps)",
                description = "RBI raises rates by 100 basis points",
                impact = -0.08,
                estimatedPnL = portfolioValue.multiply(BigDecimal("-0.08")),
                severity = StressSeverity.MEDIUM
            ),
            StressTestResult(
                scenario = "Rupee Depreciation (-10%)",
                description = "INR weakens against USD",
                impact = -0.05,
                estimatedPnL = portfolioValue.multiply(BigDecimal("-0.05")),
                severity = StressSeverity.LOW
            ),
            StressTestResult(
                scenario = "Sector Rotation",
                description = "Rotation from growth to value",
                impact = -0.12,
                estimatedPnL = portfolioValue.multiply(BigDecimal("-0.12")),
                severity = StressSeverity.MEDIUM
            ),
            StressTestResult(
                scenario = "VIX Spike (+50%)",
                description = "Volatility increases significantly",
                impact = -0.15,
                estimatedPnL = portfolioValue.multiply(BigDecimal("-0.15")),
                severity = StressSeverity.HIGH
            )
        )

        _uiState.update { it.copy(stressTestResults = results) }
    }

    private fun generateRiskDistribution() {
        val distribution = listOf(
            RiskBucket(
                label = "Low Risk",
                percentage = 0.35,
                color = Color(0xFF4CAF50)
            ),
            RiskBucket(
                label = "Medium Risk",
                percentage = 0.45,
                color = Color(0xFFFF9800)
            ),
            RiskBucket(
                label = "High Risk",
                percentage = 0.20,
                color = Color(0xFFF44336)
            )
        )

        _uiState.update { it.copy(riskDistribution = distribution) }
    }
}

// API Response Types
data class RiskMetricsResponse(
    val portfolioId: String,
    val var95: Double,
    val cvar95: Double,
    val volatility: Double,
    val beta: Double,
    val sharpeRatio: Double,
    val maxDrawdown: Double?
)

data class FactorExposuresResponse(
    val portfolioId: String,
    val exposures: Map<String, Double>
)
