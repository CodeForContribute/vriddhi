package com.tensorportfolio.presentation.screens.portfolio

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.core.utils.ValidationUtils
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.repositories.OfflineSyncedException
import com.tensorportfolio.domain.repositories.BrokerRepository
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.time.LocalDate
import java.time.format.DateTimeFormatter

data class AddHoldingUiState(
    val symbol: String = "",
    val symbolError: String? = null,
    val quantity: BigDecimal = BigDecimal.ONE,
    val purchasePriceText: String = "",
    val purchasePrice: BigDecimal = BigDecimal.ZERO,
    val purchasePriceError: String? = null,
    val purchaseDate: LocalDate = LocalDate.now(),
    val exchange: String = "NSE",
    val currentPrice: BigDecimal? = null,
    val isLoadingQuote: Boolean = false,
    val isSubmitting: Boolean = false,
    val isSuccess: Boolean = false,
    val errorMessage: String? = null,
    // CSV import state
    val isImportingCSV: Boolean = false,
    val csvImportSuccess: String? = null
) {
    val isFormValid: Boolean
        get() = symbol.isNotBlank() &&
                symbolError == null &&
                quantity > BigDecimal.ZERO &&
                purchasePrice > BigDecimal.ZERO &&
                purchasePriceError == null

    val purchaseDateFormatted: String
        get() = purchaseDate.format(DateTimeFormatter.ISO_LOCAL_DATE) // YYYY-MM-DD
}

class AddHoldingViewModel(
    private val portfolioRepository: PortfolioRepository,
    private val brokerRepository: BrokerRepository,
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

    fun updatePurchasePrice(priceText: String) {
        val cleanText = priceText.filter { it.isDigit() || it == '.' }
        val parsedPrice = cleanText.toBigDecimalOrNull() ?: BigDecimal.ZERO

        val error = when {
            cleanText.isNotEmpty() && parsedPrice <= BigDecimal.ZERO -> "Enter a valid price"
            parsedPrice > BigDecimal(10000000) -> "Price seems too high"
            else -> null
        }

        _uiState.update {
            it.copy(
                purchasePriceText = cleanText,
                purchasePrice = parsedPrice,
                purchasePriceError = error
            )
        }
    }

    fun updatePurchaseDate(date: LocalDate) {
        _uiState.update { it.copy(purchaseDate = date) }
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
                purchasePrice = _uiState.value.purchasePrice,
                purchaseDate = _uiState.value.purchaseDateFormatted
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

    /**
     * Import holdings from CSV file content.
     */
    fun importCSV(csvContent: String) {
        // Validate CSV content
        val validationError = ValidationUtils.validateCSVContent(csvContent)
        if (validationError != null) {
            _uiState.update { it.copy(errorMessage = validationError) }
            return
        }

        val portfolioId = sharedPreferences.getString(
            Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID,
            null
        )

        if (portfolioId == null) {
            _uiState.update { it.copy(errorMessage = "No active portfolio found") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isImportingCSV = true, errorMessage = null) }

            brokerRepository.importGrowwCSV(portfolioId, csvContent).fold(
                onSuccess = { response ->
                    _uiState.update {
                        it.copy(
                            isImportingCSV = false,
                            csvImportSuccess = "Imported ${response.holdingsImported} holdings successfully"
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isImportingCSV = false,
                            errorMessage = error.message ?: "Failed to import CSV"
                        )
                    }
                }
            )
        }
    }

    fun clearCsvImportSuccess() {
        _uiState.update { it.copy(csvImportSuccess = null) }
    }
}
