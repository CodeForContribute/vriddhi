package com.tensorportfolio.presentation.screens.trade

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.domain.entities.OrderRequest
import com.tensorportfolio.domain.entities.TradeExecuteRequest
import com.tensorportfolio.domain.entities.TradePreviewRequest
import com.tensorportfolio.domain.entities.Holding
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

data class TradeUiState(
    val symbol: String = "",
    val side: TradeSide = TradeSide.BUY,
    val orderType: OrderType = OrderType.MARKET,
    val quantity: String = "1",
    val limitPrice: String = "",
    val currentPrice: BigDecimal? = null,
    val dayChange: BigDecimal? = null,
    val dayChangePercent: BigDecimal? = null,
    val maxQuantity: BigDecimal? = null,
    val preview: TradePreviewData? = null,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val connectedBroker: String? = null
) {
    val isValidOrder: Boolean
        get() {
            val qty = quantity.toIntOrNull() ?: return false
            if (qty <= 0) return false

            if (orderType == OrderType.LIMIT) {
                val price = limitPrice.toBigDecimalOrNull() ?: return false
                if (price <= BigDecimal.ZERO) return false
            }

            maxQuantity?.let { max ->
                if (BigDecimal(qty) > max) return false
            }

            return true
        }
}

class TradeViewModel(
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(TradeUiState())
    val uiState: StateFlow<TradeUiState> = _uiState.asStateFlow()

    private var portfolioId: String? = null

    fun initialize(symbol: String, side: TradeSide, holding: Holding?) {
        portfolioId = sharedPreferences.getString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, null)

        _uiState.update {
            it.copy(
                symbol = symbol,
                side = side,
                currentPrice = holding?.currentPrice,
                dayChange = holding?.dayChange,
                dayChangePercent = holding?.dayChangePercent,
                maxQuantity = if (side == TradeSide.SELL) holding?.quantity else null
            )
        }

        // Load quote if not provided
        if (holding?.currentPrice == null) {
            loadQuote()
        }

        // Load connected broker
        loadConnectedBroker()
    }

    private fun loadConnectedBroker() {
        viewModelScope.launch {
            try {
                val response = apiService.getConnectedBrokers()
                if (response.isSuccessful) {
                    response.body()?.let { brokerList ->
                        // Find the first connected broker
                        val activeBroker = brokerList.firstOrNull { it.isConnected }
                        _uiState.update {
                            it.copy(connectedBroker = activeBroker?.brokerType)
                        }
                    }
                }
            } catch (e: Exception) {
                // If we can't get connected broker, leave it null
                // Trade execution will show an error if no broker is connected
            }
        }
    }

    private fun loadQuote() {
        val symbol = _uiState.value.symbol
        if (symbol.isBlank()) return

        viewModelScope.launch {
            try {
                val response = apiService.getQuote(symbol)
                if (response.isSuccessful) {
                    response.body()?.let { quote ->
                        _uiState.update {
                            it.copy(
                                currentPrice = quote.currentPrice,
                                dayChange = quote.dayChange,
                                dayChangePercent = quote.dayChangePercent
                            )
                        }
                    }
                }
            } catch (e: Exception) {
                // Quote fetch failed - price will remain null
                // User can still proceed with limit orders
            }
        }
    }

    fun setOrderType(type: OrderType) {
        _uiState.update {
            it.copy(
                orderType = type,
                preview = null // Clear preview when order type changes
            )
        }
    }

    fun setQuantity(quantity: String) {
        _uiState.update {
            it.copy(
                quantity = quantity,
                preview = null // Clear preview when quantity changes
            )
        }
    }

    fun setLimitPrice(price: String) {
        _uiState.update {
            it.copy(
                limitPrice = price,
                preview = null // Clear preview when price changes
            )
        }
    }

    fun previewTrade() {
        val state = _uiState.value
        if (!state.isValidOrder) return

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val request = TradePreviewRequest(
                    symbol = state.symbol,
                    side = state.side.name.lowercase(),
                    quantity = state.quantity.toIntOrNull() ?: 0,
                    orderType = state.orderType.name.lowercase(),
                    price = if (state.orderType == OrderType.LIMIT)
                        state.limitPrice.toBigDecimalOrNull() else null
                )

                val response = apiService.previewTrade(request)
                if (response.isSuccessful) {
                    response.body()?.let { result ->
                        val preview = TradePreviewData(
                            tradeValue = result.tradeValue,
                            brokerage = result.charges.brokerage,
                            stt = result.charges.stt,
                            exchangeCharges = result.charges.exchangeCharges,
                            gst = result.charges.gst,
                            stampDuty = result.charges.stampDuty,
                            sebiFees = result.charges.sebiFees,
                            totalCharges = result.charges.totalCharges,
                            totalAmount = result.totalAmount,
                            taxImpact = result.taxImpact?.let { tax ->
                                TaxImpactData(
                                    taxType = tax.taxType,
                                    taxTypeDisplay = tax.taxTypeDisplay,
                                    gainAmount = tax.gainAmount,
                                    estimatedTax = tax.estimatedTax,
                                    holdingPeriodDays = tax.holdingPeriodDays
                                )
                            }
                        )
                        _uiState.update { it.copy(isLoading = false, preview = preview) }
                    } ?: run {
                        _uiState.update {
                            it.copy(
                                isLoading = false,
                                errorMessage = "Failed to preview trade"
                            )
                        }
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to preview trade"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun executeTrade(totpCode: String, onResult: (Boolean) -> Unit) {
        val state = _uiState.value
        val currentPortfolioId = portfolioId
        if (state.preview == null || currentPortfolioId == null) {
            onResult(false)
            return
        }

        // Ensure we have a connected broker
        val broker = state.connectedBroker
        if (broker == null) {
            _uiState.update {
                it.copy(errorMessage = "No broker connected. Please connect a broker first.")
            }
            onResult(false)
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val order = OrderRequest(
                    symbol = state.symbol,
                    side = state.side.name.lowercase(),
                    quantity = state.quantity.toIntOrNull() ?: 0,
                    orderType = state.orderType.name.lowercase(),
                    price = if (state.orderType == OrderType.LIMIT)
                        state.limitPrice.toBigDecimalOrNull() else null
                )

                val request = TradeExecuteRequest(
                    portfolioId = currentPortfolioId,
                    broker = broker,
                    orders = listOf(order),
                    totpCode = totpCode
                )

                val response = apiService.executeTrade(request)
                if (response.isSuccessful) {
                    response.body()?.let { result ->
                        if (result.successfulOrders > 0) {
                            _uiState.update { it.copy(isLoading = false) }
                            onResult(true)
                        } else {
                            _uiState.update {
                                it.copy(
                                    isLoading = false,
                                    errorMessage = "Trade execution failed"
                                )
                            }
                            onResult(false)
                        }
                    } ?: run {
                        _uiState.update {
                            it.copy(
                                isLoading = false,
                                errorMessage = "Trade execution failed"
                            )
                        }
                        onResult(false)
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Trade execution failed"
                        )
                    }
                    onResult(false)
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
                onResult(false)
            }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }
}
