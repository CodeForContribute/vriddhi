package com.tensorportfolio.domain.repositories

import com.tensorportfolio.data.network.*
import java.math.BigDecimal

/**
 * Repository interface for market data operations.
 *
 * Provides access to market status, indices, stocks, mutual funds,
 * and watchlist management.
 */
interface MarketsRepository {

    // ==================== Market Overview ====================

    /**
     * Get current market status (open/closed/pre-open).
     */
    suspend fun getMarketStatus(): Result<MarketStatusResponse>

    /**
     * Get major market indices (NIFTY 50, SENSEX, etc.).
     */
    suspend fun getIndices(): Result<List<IndexQuote>>

    /**
     * Get top gainers or losers.
     *
     * @param moverType "gainers" or "losers"
     * @param index Index to filter by (e.g., "NIFTY50")
     * @param limit Number of results (max 50)
     */
    suspend fun getTopMovers(
        moverType: String = "gainers",
        index: String = "NIFTY50",
        limit: Int = 10
    ): Result<List<TopMover>>

    /**
     * Get FII/DII activity data.
     *
     * @param days Number of days of history (1-365)
     */
    suspend fun getFiiDiiActivity(days: Int = 30): Result<List<FiiDiiActivity>>

    // ==================== Stocks ====================

    /**
     * Browse stocks with filtering and pagination.
     *
     * @param index Filter by index (NIFTY50, NIFTY100, etc.)
     * @param sector Filter by sector
     * @param marketCap Filter by market cap (large, mid, small)
     * @param page Page number (1-indexed)
     * @param pageSize Items per page (max 100)
     */
    suspend fun getStocks(
        index: String? = null,
        sector: String? = null,
        marketCap: String? = null,
        page: Int = 1,
        pageSize: Int = 20
    ): Result<PaginatedStocksResponse>

    /**
     * Search stocks by symbol or name.
     *
     * @param query Search query
     * @param limit Number of results (max 50)
     */
    suspend fun searchStocks(query: String, limit: Int = 10): Result<List<StockSearchResult>>

    /**
     * Get detailed information for a stock.
     *
     * @param symbol Stock symbol
     */
    suspend fun getStockDetail(symbol: String): Result<StockDetail>

    /**
     * Get live quote for a stock.
     *
     * @param symbol Stock symbol
     */
    suspend fun getStockQuote(symbol: String): Result<StockQuoteResponse>

    /**
     * Get historical price data for a stock.
     *
     * @param symbol Stock symbol
     * @param fromDate Start date (YYYY-MM-DD)
     * @param toDate End date (YYYY-MM-DD)
     * @param period Period shorthand (1W, 1M, 3M, 6M, 1Y, 5Y, MAX)
     */
    suspend fun getStockHistorical(
        symbol: String,
        fromDate: String? = null,
        toDate: String? = null,
        period: String = "1M"
    ): Result<List<HistoricalPrice>>

    // ==================== Mutual Funds ====================

    /**
     * Browse mutual funds with filtering and pagination.
     *
     * @param category Fund category filter
     * @param fundHouse Fund house filter
     * @param page Page number (1-indexed)
     * @param pageSize Items per page (max 100)
     */
    suspend fun getMutualFunds(
        category: String? = null,
        fundHouse: String? = null,
        page: Int = 1,
        pageSize: Int = 20
    ): Result<PaginatedMutualFundsResponse>

    /**
     * Search mutual funds by name or scheme code.
     *
     * @param query Search query
     * @param limit Number of results (max 50)
     */
    suspend fun searchMutualFunds(query: String, limit: Int = 10): Result<List<MutualFundSearchResult>>

    /**
     * Get detailed information for a mutual fund.
     *
     * @param schemeCode AMFI scheme code or symbol
     */
    suspend fun getMutualFundDetail(schemeCode: String): Result<MutualFundDetail>

    /**
     * Get historical NAV data for a mutual fund.
     *
     * @param schemeCode AMFI scheme code or symbol
     * @param fromDate Start date (YYYY-MM-DD)
     * @param toDate End date (YYYY-MM-DD)
     * @param period Period shorthand (1M, 3M, 6M, 1Y, 3Y, 5Y, MAX)
     */
    suspend fun getMutualFundHistorical(
        schemeCode: String,
        fromDate: String? = null,
        toDate: String? = null,
        period: String = "1Y"
    ): Result<List<HistoricalNav>>

    // ==================== Watchlists ====================

    /**
     * Get all watchlists for the current user.
     */
    suspend fun getWatchlists(): Result<List<WatchlistResponse>>

    /**
     * Create a new watchlist.
     *
     * @param name Watchlist name
     * @param description Optional description
     * @param isDefault Whether this is the default watchlist
     */
    suspend fun createWatchlist(
        name: String,
        description: String? = null,
        isDefault: Boolean = false
    ): Result<WatchlistResponse>

    /**
     * Get a specific watchlist with all items and their current prices.
     *
     * @param watchlistId Watchlist ID
     */
    suspend fun getWatchlist(watchlistId: String): Result<WatchlistResponse>

    /**
     * Update a watchlist.
     *
     * @param watchlistId Watchlist ID
     * @param name New name (optional)
     * @param description New description (optional)
     * @param isDefault Set as default (optional)
     */
    suspend fun updateWatchlist(
        watchlistId: String,
        name: String? = null,
        description: String? = null,
        isDefault: Boolean? = null
    ): Result<WatchlistResponse>

    /**
     * Delete a watchlist.
     *
     * @param watchlistId Watchlist ID
     */
    suspend fun deleteWatchlist(watchlistId: String): Result<Unit>

    /**
     * Add an item to a watchlist.
     *
     * @param watchlistId Watchlist ID
     * @param symbol Security symbol
     * @param itemType Item type (stock, mutual_fund, etf, index)
     * @param schemeCode Scheme code for mutual funds
     * @param notes Optional notes
     * @param alertPriceAbove Alert when price goes above this value
     * @param alertPriceBelow Alert when price goes below this value
     */
    suspend fun addWatchlistItem(
        watchlistId: String,
        symbol: String,
        itemType: String = "stock",
        schemeCode: String? = null,
        notes: String? = null,
        alertPriceAbove: BigDecimal? = null,
        alertPriceBelow: BigDecimal? = null
    ): Result<WatchlistItemResponse>

    /**
     * Remove an item from a watchlist.
     *
     * @param watchlistId Watchlist ID
     * @param itemId Item ID to remove
     */
    suspend fun removeWatchlistItem(watchlistId: String, itemId: String): Result<Unit>

    // ==================== Cache Management ====================

    /**
     * Force refresh indices from network.
     */
    suspend fun refreshIndices(): Result<List<IndexQuote>>

    /**
     * Force refresh watchlists from network.
     */
    suspend fun refreshWatchlists(): Result<List<WatchlistResponse>>

    /**
     * Clear all cached market data.
     */
    suspend fun clearCache()
}
