package com.tensorportfolio.presentation.screens.dashboard

import android.content.SharedPreferences
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.time.format.DateTimeFormatter

data class DashboardUiState(
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val errorMessage: String? = null,
    val portfolios: List<Portfolio> = emptyList(),
    val selectedPortfolioId: String? = null,
    val portfolioSummary: PortfolioSummaryData? = null,
    val marketRegime: MarketRegimeData? = null,
    val topHoldings: List<Holding> = emptyList(),
    val recentNotifications: List<AppNotificationData> = emptyList()
)

class DashboardViewModel(
    private val portfolioRepository: PortfolioRepository,
    private val sharedPreferences: SharedPreferences,
    private val apiService: ApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    init {
        val savedPortfolioId = sharedPreferences.getString(
            Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID,
            null
        )
        _uiState.update { it.copy(selectedPortfolioId = savedPortfolioId) }
    }

    fun loadDashboard() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            // Load portfolios first
            loadPortfolios()

            // Load data in parallel
            val summaryJob = async { loadPortfolioSummary() }
            val regimeJob = async { loadMarketRegime() }
            val holdingsJob = async { loadTopHoldings() }
            val notificationsJob = async { loadRecentNotifications() }

            summaryJob.await()
            regimeJob.await()
            holdingsJob.await()
            notificationsJob.await()

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(isRefreshing = true) }
            loadDashboard()
            _uiState.update { it.copy(isRefreshing = false) }
        }
    }

    fun selectPortfolio(portfolioId: String) {
        _uiState.update { it.copy(selectedPortfolioId = portfolioId) }
        sharedPreferences.edit()
            .putString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, portfolioId)
            .apply()

        viewModelScope.launch {
            loadPortfolioSummary()
            loadTopHoldings()
        }
    }

    private suspend fun loadPortfolios() {
        val result = portfolioRepository.getPortfolios()
        result.fold(
            onSuccess = { portfolios ->
                _uiState.update { state ->
                    val selectedId = state.selectedPortfolioId ?: portfolios.firstOrNull()?.id
                    state.copy(
                        portfolios = portfolios,
                        selectedPortfolioId = selectedId,
                        errorMessage = null
                    )
                }
            },
            onFailure = { error ->
                _uiState.update { it.copy(errorMessage = error.message ?: "Failed to load portfolios") }
            }
        )
    }

    private suspend fun loadPortfolioSummary() {
        val portfolioId = _uiState.value.selectedPortfolioId ?: return

        val result = portfolioRepository.getPortfolioSummary(portfolioId)
        result.fold(
            onSuccess = { response ->
                val summary = PortfolioSummaryData(
                    totalValue = response.totalValue,
                    totalPnl = response.totalPnL,
                    totalPnlPercent = response.totalPnLPercent,
                    dayPnl = response.dayPnL,
                    dayPnlPercent = response.dayPnLPercent,
                    holdingsCount = response.holdingsCount,
                    investedValue = response.totalInvested,
                    currentValue = response.totalValue,
                    topGainer = response.topGainer?.let {
                        HoldingSummaryData(it.symbol, it.pnlPercent)
                    },
                    topLoser = response.topLoser?.let {
                        HoldingSummaryData(it.symbol, it.pnlPercent)
                    }
                )
                _uiState.update { it.copy(portfolioSummary = summary) }
            },
            onFailure = { error ->
                // Non-critical: don't overwrite existing error, just log
                if (_uiState.value.errorMessage == null) {
                    _uiState.update { it.copy(errorMessage = error.message ?: "Failed to load summary") }
                }
            }
        )
    }

    private suspend fun loadMarketRegime() {
        val result = portfolioRepository.getMarketRegime()
        result.fold(
            onSuccess = { response ->
                val color = when (response.regime) {
                    "bull_low_vol" -> Color(0xFF22C55E)  // Green
                    "bull_high_vol" -> Color(0xFFF97316) // Orange
                    "bear_low_vol" -> Color(0xFFEAB308)  // Yellow
                    "bear_high_vol" -> Color(0xFFF97316) // Orange
                    "crisis" -> Color(0xFFEF4444)        // Red
                    else -> Color(0xFF6B7280)            // Gray
                }

                val regime = MarketRegimeData(
                    regime = response.regime,
                    displayName = response.regimeDisplay,
                    color = color,
                    confidence = response.confidence,
                    niftyValue = response.niftyValue,
                    niftyChange = response.niftyChangePercent,
                    indiaVix = response.indiaVix
                )
                _uiState.update { it.copy(marketRegime = regime) }
            },
            onFailure = {
                // Market regime is non-critical, leave null if fails
            }
        )
    }

    private suspend fun loadTopHoldings() {
        val portfolioId = _uiState.value.selectedPortfolioId ?: return

        val result = portfolioRepository.getHoldings(portfolioId)
        result.fold(
            onSuccess = { holdings ->
                val topHoldings = holdings
                    .sortedByDescending { (it.currentPrice ?: BigDecimal.ZERO) * it.quantity }
                    .take(5)
                _uiState.update { it.copy(topHoldings = topHoldings) }
            },
            onFailure = { error ->
                // Holdings are important, show error if not already shown
                if (_uiState.value.errorMessage == null) {
                    _uiState.update { it.copy(errorMessage = error.message ?: "Failed to load holdings") }
                }
            }
        )
    }

    private suspend fun loadRecentNotifications() {
        try {
            val response = apiService.getNotifications(page = 1, pageSize = 5, unreadOnly = false)
            if (response.isSuccessful) {
                response.body()?.let { notificationList ->
                    val notifications = notificationList.notifications.map { notification ->
                        AppNotificationData(
                            id = notification.id,
                            title = notification.title,
                            body = notification.body,
                            type = notification.notificationType,
                            isRead = notification.isRead,
                            createdAt = notification.createdAt.atZone(java.time.ZoneId.systemDefault())
                                .format(DateTimeFormatter.ofPattern("MMM dd, HH:mm"))
                        )
                    }
                    _uiState.update { it.copy(recentNotifications = notifications) }
                }
            }
        } catch (e: Exception) {
            // If notification loading fails, leave the list empty
            // This is non-critical so we don't show an error
            _uiState.update { it.copy(recentNotifications = emptyList()) }
        }
    }
}
