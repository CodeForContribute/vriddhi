package com.tensorportfolio.presentation.screens.portfolio

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

data class PortfolioUiState(
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val selectedPortfolio: Portfolio? = null,
    val holdings: List<Holding> = emptyList(),
    val totalValue: BigDecimal = BigDecimal.ZERO,
    val totalPnl: BigDecimal = BigDecimal.ZERO,
    val dayPnl: BigDecimal = BigDecimal.ZERO
)

class PortfolioViewModel(
    private val portfolioRepository: PortfolioRepository,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(PortfolioUiState())
    val uiState: StateFlow<PortfolioUiState> = _uiState.asStateFlow()

    fun loadPortfolio() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            // Get active portfolio ID
            val portfolioId = sharedPreferences.getString(
                Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID,
                null
            )

            if (portfolioId == null) {
                // Load portfolios and select first one
                loadPortfoliosList()
            } else {
                loadPortfolioDetails(portfolioId)
            }
        }
    }

    private suspend fun loadPortfoliosList() {
        val result = portfolioRepository.getPortfolios()
        result.fold(
            onSuccess = { portfolios ->
                portfolios.firstOrNull()?.let { portfolio ->
                    sharedPreferences.edit()
                        .putString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, portfolio.id)
                        .apply()
                    loadPortfolioDetails(portfolio.id)
                } ?: run {
                    _uiState.update { it.copy(isLoading = false) }
                }
            },
            onFailure = { error ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = error.message ?: "Failed to load portfolios"
                    )
                }
            }
        )
    }

    private suspend fun loadPortfolioDetails(portfolioId: String) {
        // Load portfolio
        val portfolioResult = portfolioRepository.getPortfolio(portfolioId)
        portfolioResult.fold(
            onSuccess = { portfolio ->
                _uiState.update { it.copy(selectedPortfolio = portfolio) }
            },
            onFailure = { error ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = error.message ?: "Failed to load portfolio"
                    )
                }
                return
            }
        )

        // Load holdings
        val holdingsResult = portfolioRepository.getHoldings(portfolioId)
        holdingsResult.fold(
            onSuccess = { holdings ->
                val totalValue = holdings.sumOf { holding ->
                    (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
                }
                val investedValue = holdings.sumOf { holding ->
                    holding.averageCost * holding.quantity
                }
                val totalPnl = totalValue - investedValue
                val dayPnl = holdings.sumOf { holding ->
                    (holding.dayChange ?: BigDecimal.ZERO) * holding.quantity
                }

                _uiState.update {
                    it.copy(
                        isLoading = false,
                        holdings = holdings,
                        totalValue = totalValue,
                        totalPnl = totalPnl,
                        dayPnl = dayPnl
                    )
                }
            },
            onFailure = { error ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = error.message ?: "Failed to load holdings"
                    )
                }
            }
        )
    }

    fun refresh() {
        loadPortfolio()
    }
}
