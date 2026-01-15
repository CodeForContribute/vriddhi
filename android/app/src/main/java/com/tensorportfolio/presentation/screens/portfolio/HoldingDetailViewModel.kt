package com.tensorportfolio.presentation.screens.portfolio

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.domain.entities.TaxLot
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.time.LocalDate
import java.time.temporal.ChronoUnit

data class HoldingDetailUiState(
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val taxLots: List<TaxLot> = emptyList(),
    val portfolioWeight: BigDecimal? = null,
    val avgHoldingPeriod: String? = null,
    val dayPnl: BigDecimal? = null
)

class HoldingDetailViewModel(
    private val portfolioRepository: PortfolioRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(HoldingDetailUiState())
    val uiState: StateFlow<HoldingDetailUiState> = _uiState.asStateFlow()

    fun loadHoldingDetails(holdingId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            loadTaxLots(holdingId)
            loadMetrics(holdingId)

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    private suspend fun loadTaxLots(holdingId: String) {
        val result = portfolioRepository.getTaxLots(holdingId)
        result.fold(
            onSuccess = { taxLots ->
                _uiState.update { it.copy(taxLots = taxLots) }

                // Calculate average holding period
                if (taxLots.isNotEmpty()) {
                    val totalDays = taxLots.mapNotNull { lot ->
                        lot.purchaseDate?.let { date ->
                            ChronoUnit.DAYS.between(date, LocalDate.now()).toInt()
                        }
                    }.sum()

                    val avgDays = totalDays / maxOf(1, taxLots.size)
                    val avgHoldingPeriod = when {
                        avgDays > 365 -> String.format("%.1f years", avgDays / 365.0)
                        avgDays > 30 -> "${avgDays / 30} months"
                        else -> "$avgDays days"
                    }
                    _uiState.update { it.copy(avgHoldingPeriod = avgHoldingPeriod) }
                }
            },
            onFailure = { error ->
                _uiState.update {
                    it.copy(errorMessage = error.message ?: "Failed to load tax lots")
                }
            }
        )
    }

    private suspend fun loadMetrics(holdingId: String) {
        // TODO: Load portfolio weight from API
        // For now, set a placeholder
        _uiState.update { it.copy(portfolioWeight = BigDecimal("10.5")) }
    }
}
