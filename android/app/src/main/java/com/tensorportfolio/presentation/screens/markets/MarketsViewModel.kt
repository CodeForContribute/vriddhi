package com.tensorportfolio.presentation.screens.markets

import androidx.compose.ui.graphics.Color
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.data.network.*
import com.tensorportfolio.domain.repositories.MarketsRepository
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal

// ==================== UI State Classes ====================

data class MarketsUiState(
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val errorMessage: String? = null,
    // Market Overview
    val marketStatus: MarketStatusData? = null,
    val indices: List<IndexQuoteData> = emptyList(),
    val topGainers: List<TopMoverData> = emptyList(),
    val topLosers: List<TopMoverData> = emptyList(),
    val fiiDiiActivity: List<FiiDiiData> = emptyList(),
    // Stocks
    val stockSearchQuery: String = "",
    val stockSearchResults: List<StockSearchResultData> = emptyList(),
    val isSearchingStocks: Boolean = false,
    val stocks: List<StockQuoteData> = emptyList(),
    val currentStockPage: Int = 1,
    val totalStockPages: Int = 1,
    val selectedStockDetail: StockDetailData? = null,
    // Mutual Funds
    val mutualFundSearchQuery: String = "",
    val mutualFundSearchResults: List<MutualFundSearchResultData> = emptyList(),
    val isSearchingMutualFunds: Boolean = false,
    val mutualFunds: List<MutualFundSearchResultData> = emptyList(),
    val currentMutualFundPage: Int = 1,
    val totalMutualFundPages: Int = 1,
    val selectedMutualFundDetail: MutualFundDetailData? = null,
    // Watchlists
    val watchlists: List<WatchlistData> = emptyList(),
    val selectedWatchlist: WatchlistData? = null,
    val isCreatingWatchlist: Boolean = false,
    val isAddingToWatchlist: Boolean = false
)

data class MarketStatusData(
    val market: String,
    val status: String,
    val statusColor: Color,
    val message: String?
)

data class IndexQuoteData(
    val symbol: String,
    val name: String,
    val lastPrice: BigDecimal,
    val change: BigDecimal,
    val changePercent: BigDecimal,
    val isPositive: Boolean
)

data class TopMoverData(
    val symbol: String,
    val name: String,
    val lastPrice: BigDecimal,
    val change: BigDecimal,
    val changePercent: BigDecimal,
    val volume: Long?
)

data class FiiDiiData(
    val date: String,
    val fiiNet: BigDecimal,
    val diiNet: BigDecimal,
    val isFiiPositive: Boolean,
    val isDiiPositive: Boolean
)

data class StockSearchResultData(
    val symbol: String,
    val name: String,
    val exchange: String?,
    val sector: String?
)

data class StockQuoteData(
    val symbol: String,
    val name: String,
    val lastPrice: BigDecimal,
    val change: BigDecimal,
    val changePercent: BigDecimal,
    val isPositive: Boolean,
    val volume: Long?,
    val sector: String?
)

data class StockDetailData(
    val symbol: String,
    val name: String,
    val lastPrice: BigDecimal?,
    val change: BigDecimal?,
    val changePercent: BigDecimal?,
    val isPositive: Boolean,
    val open: BigDecimal?,
    val high: BigDecimal?,
    val low: BigDecimal?,
    val volume: Long?,
    val week52High: BigDecimal?,
    val week52Low: BigDecimal?,
    val sector: String?,
    val industry: String?,
    val marketCapCategory: String?,
    val isFoEnabled: Boolean,
    val lotSize: Int
)

data class MutualFundSearchResultData(
    val schemeCode: String,
    val symbol: String,
    val name: String,
    val fundHouse: String?,
    val category: String?
)

data class MutualFundDetailData(
    val schemeCode: String,
    val name: String,
    val fundHouse: String?,
    val category: String?,
    val nav: BigDecimal?,
    val navDate: String?,
    val navChange: BigDecimal?,
    val navChangePercent: BigDecimal?,
    val returns1m: BigDecimal?,
    val returns3m: BigDecimal?,
    val returns6m: BigDecimal?,
    val returns1y: BigDecimal?,
    val returns3y: BigDecimal?,
    val returns5y: BigDecimal?
)

data class WatchlistData(
    val id: String,
    val name: String,
    val description: String?,
    val isDefault: Boolean,
    val itemCount: Int,
    val items: List<WatchlistItemData>
)

data class WatchlistItemData(
    val id: String,
    val symbol: String,
    val itemType: String,
    val name: String?,
    val lastPrice: BigDecimal?,
    val change: BigDecimal?,
    val changePercent: BigDecimal?,
    val isPositive: Boolean,
    val notes: String?,
    val alertPriceAbove: BigDecimal?,
    val alertPriceBelow: BigDecimal?
)

// ==================== ViewModel ====================

class MarketsViewModel(
    private val marketsRepository: MarketsRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(MarketsUiState())
    val uiState: StateFlow<MarketsUiState> = _uiState.asStateFlow()

    init {
        loadMarketOverview()
    }

    // ==================== Market Overview ====================

    fun loadMarketOverview() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            // Load all market overview data in parallel
            val statusJob = async { loadMarketStatus() }
            val indicesJob = async { loadIndices() }
            val gainersJob = async { loadTopMovers("gainers") }
            val losersJob = async { loadTopMovers("losers") }
            val fiiDiiJob = async { loadFiiDiiActivity() }

            statusJob.await()
            indicesJob.await()
            gainersJob.await()
            losersJob.await()
            fiiDiiJob.await()

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun refresh() {
        viewModelScope.launch {
            _uiState.update { it.copy(isRefreshing = true) }
            loadMarketOverview()
            _uiState.update { it.copy(isRefreshing = false) }
        }
    }

    private suspend fun loadMarketStatus() {
        marketsRepository.getMarketStatus().fold(
            onSuccess = { response ->
                val statusColor = when (response.status) {
                    "open" -> Color(0xFF22C55E)       // Green
                    "pre_open" -> Color(0xFFFBBF24)   // Yellow
                    "post_close" -> Color(0xFF6B7280) // Gray
                    else -> Color(0xFFEF4444)         // Red for closed
                }
                val data = MarketStatusData(
                    market = response.market,
                    status = response.status.replace("_", " ").uppercase(),
                    statusColor = statusColor,
                    message = response.message
                )
                _uiState.update { it.copy(marketStatus = data) }
            },
            onFailure = { /* Non-critical, ignore */ }
        )
    }

    private suspend fun loadIndices() {
        marketsRepository.getIndices().fold(
            onSuccess = { indices ->
                val data = indices.map { index ->
                    IndexQuoteData(
                        symbol = index.symbol,
                        name = index.name,
                        lastPrice = index.lastPrice,
                        change = index.change,
                        changePercent = index.changePercent,
                        isPositive = index.change >= BigDecimal.ZERO
                    )
                }
                _uiState.update { it.copy(indices = data) }
            },
            onFailure = { error ->
                _uiState.update { it.copy(errorMessage = error.message ?: "Failed to load indices") }
            }
        )
    }

    private suspend fun loadTopMovers(type: String) {
        marketsRepository.getTopMovers(moverType = type, limit = 10).fold(
            onSuccess = { movers ->
                val data = movers.map { mover ->
                    TopMoverData(
                        symbol = mover.symbol,
                        name = mover.name,
                        lastPrice = mover.lastPrice,
                        change = mover.change,
                        changePercent = mover.changePercent,
                        volume = mover.volume
                    )
                }
                _uiState.update { state ->
                    if (type == "gainers") {
                        state.copy(topGainers = data)
                    } else {
                        state.copy(topLosers = data)
                    }
                }
            },
            onFailure = { /* Non-critical */ }
        )
    }

    private suspend fun loadFiiDiiActivity() {
        marketsRepository.getFiiDiiActivity(days = 7).fold(
            onSuccess = { activity ->
                val data = activity.map { fiiDii ->
                    FiiDiiData(
                        date = fiiDii.date,
                        fiiNet = fiiDii.fiiNet,
                        diiNet = fiiDii.diiNet,
                        isFiiPositive = fiiDii.fiiNet >= BigDecimal.ZERO,
                        isDiiPositive = fiiDii.diiNet >= BigDecimal.ZERO
                    )
                }
                _uiState.update { it.copy(fiiDiiActivity = data) }
            },
            onFailure = { /* Non-critical */ }
        )
    }

    // ==================== Stocks ====================

    fun searchStocks(query: String) {
        _uiState.update { it.copy(stockSearchQuery = query) }

        if (query.length < 2) {
            _uiState.update { it.copy(stockSearchResults = emptyList()) }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSearchingStocks = true) }

            marketsRepository.searchStocks(query, limit = 15).fold(
                onSuccess = { results ->
                    val data = results.map { stock ->
                        StockSearchResultData(
                            symbol = stock.symbol,
                            name = stock.name,
                            exchange = stock.exchange,
                            sector = stock.sector
                        )
                    }
                    _uiState.update { it.copy(stockSearchResults = data) }
                },
                onFailure = { /* Ignore search failures */ }
            )

            _uiState.update { it.copy(isSearchingStocks = false) }
        }
    }

    fun clearStockSearch() {
        _uiState.update { it.copy(stockSearchQuery = "", stockSearchResults = emptyList()) }
    }

    fun loadStocks(
        index: String? = null,
        sector: String? = null,
        marketCap: String? = null,
        page: Int = 1
    ) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            marketsRepository.getStocks(index, sector, marketCap, page).fold(
                onSuccess = { response ->
                    val data = response.items.map { stock ->
                        StockQuoteData(
                            symbol = stock.symbol,
                            name = stock.name,
                            lastPrice = stock.lastPrice,
                            change = stock.change,
                            changePercent = stock.changePercent,
                            isPositive = stock.change >= BigDecimal.ZERO,
                            volume = stock.volume,
                            sector = stock.sector
                        )
                    }
                    _uiState.update {
                        it.copy(
                            stocks = data,
                            currentStockPage = response.page,
                            totalStockPages = response.totalPages
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun loadStockDetail(symbol: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, selectedStockDetail = null) }

            marketsRepository.getStockDetail(symbol).fold(
                onSuccess = { detail ->
                    val data = StockDetailData(
                        symbol = detail.symbol,
                        name = detail.name,
                        lastPrice = detail.lastPrice,
                        change = detail.change,
                        changePercent = detail.changePercent,
                        isPositive = (detail.change ?: BigDecimal.ZERO) >= BigDecimal.ZERO,
                        open = detail.open,
                        high = detail.high,
                        low = detail.low,
                        volume = detail.volume,
                        week52High = detail.week52High,
                        week52Low = detail.week52Low,
                        sector = detail.sector,
                        industry = detail.industry,
                        marketCapCategory = detail.marketCapCategory,
                        isFoEnabled = detail.isFoEnabled,
                        lotSize = detail.lotSize
                    )
                    _uiState.update { it.copy(selectedStockDetail = data) }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun clearStockDetail() {
        _uiState.update { it.copy(selectedStockDetail = null) }
    }

    // ==================== Mutual Funds ====================

    fun searchMutualFunds(query: String) {
        _uiState.update { it.copy(mutualFundSearchQuery = query) }

        if (query.length < 2) {
            _uiState.update { it.copy(mutualFundSearchResults = emptyList()) }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSearchingMutualFunds = true) }

            marketsRepository.searchMutualFunds(query, limit = 15).fold(
                onSuccess = { results ->
                    val data = results.map { fund ->
                        MutualFundSearchResultData(
                            schemeCode = fund.schemeCode,
                            symbol = fund.symbol,
                            name = fund.name,
                            fundHouse = fund.fundHouse,
                            category = fund.category
                        )
                    }
                    _uiState.update { it.copy(mutualFundSearchResults = data) }
                },
                onFailure = { /* Ignore search failures */ }
            )

            _uiState.update { it.copy(isSearchingMutualFunds = false) }
        }
    }

    fun clearMutualFundSearch() {
        _uiState.update { it.copy(mutualFundSearchQuery = "", mutualFundSearchResults = emptyList()) }
    }

    fun loadMutualFunds(
        category: String? = null,
        fundHouse: String? = null,
        page: Int = 1
    ) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            marketsRepository.getMutualFunds(category, fundHouse, page).fold(
                onSuccess = { response ->
                    val data = response.items.map { fund ->
                        MutualFundSearchResultData(
                            schemeCode = fund.schemeCode,
                            symbol = fund.symbol,
                            name = fund.name,
                            fundHouse = fund.fundHouse,
                            category = fund.category
                        )
                    }
                    _uiState.update {
                        it.copy(
                            mutualFunds = data,
                            currentMutualFundPage = response.page,
                            totalMutualFundPages = response.totalPages
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun loadMutualFundDetail(schemeCode: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, selectedMutualFundDetail = null) }

            marketsRepository.getMutualFundDetail(schemeCode).fold(
                onSuccess = { detail ->
                    val data = MutualFundDetailData(
                        schemeCode = detail.schemeCode,
                        name = detail.name,
                        fundHouse = detail.fundHouse,
                        category = detail.category,
                        nav = detail.nav,
                        navDate = detail.navDate,
                        navChange = detail.navChange,
                        navChangePercent = detail.navChangePercent,
                        returns1m = detail.returns1m,
                        returns3m = detail.returns3m,
                        returns6m = detail.returns6m,
                        returns1y = detail.returns1y,
                        returns3y = detail.returns3y,
                        returns5y = detail.returns5y
                    )
                    _uiState.update { it.copy(selectedMutualFundDetail = data) }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun clearMutualFundDetail() {
        _uiState.update { it.copy(selectedMutualFundDetail = null) }
    }

    // ==================== Watchlists ====================

    fun loadWatchlists() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            marketsRepository.getWatchlists().fold(
                onSuccess = { watchlists ->
                    val data = watchlists.map { watchlist ->
                        WatchlistData(
                            id = watchlist.id,
                            name = watchlist.name,
                            description = watchlist.description,
                            isDefault = watchlist.isDefault,
                            itemCount = watchlist.itemCount,
                            items = watchlist.items.map { item ->
                                WatchlistItemData(
                                    id = item.id,
                                    symbol = item.symbol,
                                    itemType = item.itemType,
                                    name = item.name,
                                    lastPrice = item.lastPrice,
                                    change = item.change,
                                    changePercent = item.changePercent,
                                    isPositive = (item.change ?: BigDecimal.ZERO) >= BigDecimal.ZERO,
                                    notes = item.notes,
                                    alertPriceAbove = item.alertPriceAbove,
                                    alertPriceBelow = item.alertPriceBelow
                                )
                            }
                        )
                    }
                    _uiState.update { it.copy(watchlists = data) }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun loadWatchlist(watchlistId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, selectedWatchlist = null) }

            marketsRepository.getWatchlist(watchlistId).fold(
                onSuccess = { watchlist ->
                    val data = WatchlistData(
                        id = watchlist.id,
                        name = watchlist.name,
                        description = watchlist.description,
                        isDefault = watchlist.isDefault,
                        itemCount = watchlist.itemCount,
                        items = watchlist.items.map { item ->
                            WatchlistItemData(
                                id = item.id,
                                symbol = item.symbol,
                                itemType = item.itemType,
                                name = item.name,
                                lastPrice = item.lastPrice,
                                change = item.change,
                                changePercent = item.changePercent,
                                isPositive = (item.change ?: BigDecimal.ZERO) >= BigDecimal.ZERO,
                                notes = item.notes,
                                alertPriceAbove = item.alertPriceAbove,
                                alertPriceBelow = item.alertPriceBelow
                            )
                        }
                    )
                    _uiState.update { it.copy(selectedWatchlist = data) }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun createWatchlist(name: String, description: String? = null, isDefault: Boolean = false) {
        viewModelScope.launch {
            _uiState.update { it.copy(isCreatingWatchlist = true) }

            marketsRepository.createWatchlist(name, description, isDefault).fold(
                onSuccess = {
                    loadWatchlists() // Refresh the list
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isCreatingWatchlist = false) }
        }
    }

    fun deleteWatchlist(watchlistId: String) {
        viewModelScope.launch {
            marketsRepository.deleteWatchlist(watchlistId).fold(
                onSuccess = {
                    loadWatchlists() // Refresh the list
                    if (_uiState.value.selectedWatchlist?.id == watchlistId) {
                        _uiState.update { it.copy(selectedWatchlist = null) }
                    }
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )
        }
    }

    fun addToWatchlist(
        watchlistId: String,
        symbol: String,
        itemType: String = "stock",
        schemeCode: String? = null,
        notes: String? = null,
        alertPriceAbove: BigDecimal? = null,
        alertPriceBelow: BigDecimal? = null
    ) {
        viewModelScope.launch {
            _uiState.update { it.copy(isAddingToWatchlist = true) }

            marketsRepository.addWatchlistItem(
                watchlistId = watchlistId,
                symbol = symbol,
                itemType = itemType,
                schemeCode = schemeCode,
                notes = notes,
                alertPriceAbove = alertPriceAbove,
                alertPriceBelow = alertPriceBelow
            ).fold(
                onSuccess = {
                    // Refresh the specific watchlist if selected
                    if (_uiState.value.selectedWatchlist?.id == watchlistId) {
                        loadWatchlist(watchlistId)
                    }
                    loadWatchlists() // Refresh counts
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )

            _uiState.update { it.copy(isAddingToWatchlist = false) }
        }
    }

    fun removeFromWatchlist(watchlistId: String, itemId: String) {
        viewModelScope.launch {
            marketsRepository.removeWatchlistItem(watchlistId, itemId).fold(
                onSuccess = {
                    // Refresh the specific watchlist if selected
                    if (_uiState.value.selectedWatchlist?.id == watchlistId) {
                        loadWatchlist(watchlistId)
                    }
                    loadWatchlists() // Refresh counts
                },
                onFailure = { error ->
                    _uiState.update { it.copy(errorMessage = error.message) }
                }
            )
        }
    }

    fun clearSelectedWatchlist() {
        _uiState.update { it.copy(selectedWatchlist = null) }
    }

    // ==================== Utility ====================

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }
}
