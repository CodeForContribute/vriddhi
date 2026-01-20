package com.tensorportfolio.presentation.screens.portfolio

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.repositories.OfflineSyncedException
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

data class AddHoldingUiState(
    val symbol: String = "",
    val symbolError: String? = null,
    val quantity: BigDecimal = BigDecimal.ONE,
    val averageCostText: String = "",
    val averageCost: BigDecimal = BigDecimal.ZERO,
    val averageCostError: String? = null,
    val exchange: String = "NSE",
    val currentPrice: BigDecimal? = null,
    val isLoadingQuote: Boolean = false,
    val isSubmitting: Boolean = false,
    val isSuccess: Boolean = false,
    val errorMessage: String? = null
) {
    val isFormValid: Boolean
        get() = symbol.isNotBlank() &&
                symbolError == null &&
                quantity > BigDecimal.ZERO &&
                averageCost > BigDecimal.ZERO &&
                averageCostError == null
}

class AddHoldingViewModel(
    private val portfolioRepository: PortfolioRepository,
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(AddHoldingUiState())
    val uiState: StateFlow<AddHoldingUiState> = _uiState.asStateFlow()

    private var quoteJob: Job? = null

    fun updateSymbol(symbol: String) {
        val cleanSymbol = symbol.uppercase().trim()
        _uiState.update {
            it.copy(
                symbol = cleanSymbol,
                symbolError = null,
                currentPrice = null
            )
        }

        // Debounce quote fetching
        quoteJob?.cancel()
        if (cleanSymbol.length >= 2) {
            quoteJob = viewModelScope.launch {
                delay(500) // Debounce 500ms
                fetchQuote(cleanSymbol)
            }
        }
    }

    private suspend fun fetchQuote(symbol: String) {
        _uiState.update { it.copy(isLoadingQuote = true) }
        try {
            val response = apiService.getQuote(symbol)
            if (response.isSuccessful) {
                response.body()?.let { quote ->
                    _uiState.update {
                        it.copy(
                            isLoadingQuote = false,
                            currentPrice = quote.currentPrice,
                            symbolError = null
                        )
                    }
                } ?: run {
                    _uiState.update {
                        it.copy(
                            isLoadingQuote = false,
                            currentPrice = null,
                            symbolError = "Symbol not found"
                        )
                    }
                }
            } else {
                _uiState.update {
                    it.copy(
                        isLoadingQuote = false,
                        currentPrice = null,
                        symbolError = "Symbol not found"
                    )
                }
            }
        } catch (e: Exception) {
            _uiState.update {
                it.copy(
                    isLoadingQuote = false,
                    currentPrice = null
                )
            }
        }
    }

    fun updateQuantity(quantity: BigDecimal) {
        _uiState.update { it.copy(quantity = quantity) }
    }

    fun updateAverageCost(costText: String) {
        val cleanText = costText.filter { it.isDigit() || it == '.' }
        val parsedCost = cleanText.toBigDecimalOrNull() ?: BigDecimal.ZERO

        val error = when {
            cleanText.isNotEmpty() && parsedCost <= BigDecimal.ZERO -> "Enter a valid cost"
            parsedCost > BigDecimal(10000000) -> "Cost seems too high"
            else -> null
        }

        _uiState.update {
            it.copy(
                averageCostText = cleanText,
                averageCost = parsedCost,
                averageCostError = error
            )
        }
    }

    fun updateExchange(exchange: String) {
        _uiState.update { it.copy(exchange = exchange) }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun submitHolding() {
        if (!_uiState.value.isFormValid) return

        val portfolioId = sharedPreferences.getString(
            Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID,
            null
        )

        if (portfolioId == null) {
            _uiState.update { it.copy(errorMessage = "No active portfolio found") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null) }

            val result = portfolioRepository.addHolding(
                portfolioId = portfolioId,
                symbol = _uiState.value.symbol,
                exchange = _uiState.value.exchange,
                quantity = _uiState.value.quantity,
                averageCost = _uiState.value.averageCost
            )

            result.fold(
                onSuccess = {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            isSuccess = true
                        )
                    }
                },
                onFailure = { error ->
                    when (error) {
                        is OfflineSyncedException -> {
                            // Holding was saved locally and queued for sync
                            _uiState.update {
                                it.copy(
                                    isSubmitting = false,
                                    isSuccess = true,
                                    errorMessage = "Saved offline. Will sync when online."
                                )
                            }
                        }
                        else -> {
                            _uiState.update {
                                it.copy(
                                    isSubmitting = false,
                                    errorMessage = error.message ?: "Failed to add holding"
                                )
                            }
                        }
                    }
                }
            )
        }
    }
}
