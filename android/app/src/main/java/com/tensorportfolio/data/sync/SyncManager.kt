package com.tensorportfolio.data.sync

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import com.squareup.moshi.Moshi
import android.util.Log
import com.tensorportfolio.data.local.database.dao.HoldingDao
import com.tensorportfolio.data.local.database.dao.PortfolioDao
import com.tensorportfolio.data.local.database.dao.PriceDao
import com.tensorportfolio.data.local.database.dao.SyncDao
import com.tensorportfolio.data.local.database.entities.CachedPrice
import com.tensorportfolio.data.local.database.entities.PendingSync
import com.tensorportfolio.data.local.database.mappers.toCached
import com.tensorportfolio.data.local.database.mappers.toCachedHoldings
import com.tensorportfolio.data.local.database.mappers.toCachedPortfolios
import com.tensorportfolio.data.network.AddHoldingRequest
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.CreatePortfolioRequest
import com.tensorportfolio.data.network.UpdateHoldingRequest
import com.tensorportfolio.domain.entities.TradeExecuteRequest
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.time.Duration
import java.time.Instant

/**
 * Manages offline sync operations.
 * Queues operations when offline and syncs them when connectivity is restored.
 */
class SyncManager(
    private val context: Context,
    private val syncDao: SyncDao,
    private val apiService: ApiService,
    private val moshi: Moshi,
    private val holdingDao: HoldingDao,
    private val portfolioDao: PortfolioDao,
    private val priceDao: PriceDao
) {
    companion object {
        private const val TAG = "SyncManager"

        /**
         * Maximum age in minutes for a trade execution to be processed.
         * Trades queued longer than this will be rejected due to TOTP expiry.
         * TOTP codes typically expire after 30 seconds, so we use 5 minutes
         * as a generous buffer while still ensuring reasonable freshness.
         */
        private const val TRADE_MAX_AGE_MINUTES = 5L

        /**
         * Operation types for sync.
         */
        const val OP_CREATE_HOLDING = "create_holding"
        const val OP_UPDATE_HOLDING = "update_holding"
        const val OP_DELETE_HOLDING = "delete_holding"
        const val OP_CREATE_PORTFOLIO = "create_portfolio"
        const val OP_UPDATE_NOTIFICATION = "update_notification"
        const val OP_EXECUTE_TRADE = "execute_trade"
    }

    private val coroutineScope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var periodicSyncJob: Job? = null
    private var networkCallback: ConnectivityManager.NetworkCallback? = null

    private val _isSyncing = MutableStateFlow(false)
    val isSyncing: StateFlow<Boolean> = _isSyncing.asStateFlow()

    /**
     * Queue a sync operation to be executed when online.
     */
    suspend fun queueSync(
        operationType: String,
        entityType: String,
        entityId: String?,
        payload: Any
    ): Long {
        val jsonAdapter = moshi.adapter(Any::class.java)
        val payloadJson = jsonAdapter.toJson(payload)

        val pendingSync = PendingSync(
            operationType = operationType,
            entityType = entityType,
            entityId = entityId,
            payload = payloadJson,
            status = "pending",
            createdAt = Instant.now()
        )

        return syncDao.insert(pendingSync)
    }

    /**
     * Queue a trade execution for offline processing.
     *
     * IMPORTANT: Trade executions have a maximum age limit due to TOTP expiry.
     * If the trade cannot be executed within [TRADE_MAX_AGE_MINUTES] minutes,
     * it will be rejected as expired.
     *
     * @param request The trade execution request
     * @return Result indicating success or failure reason
     */
    suspend fun queueTradeExecution(request: TradeExecuteRequest): TradeQueueResult {
        // Check if we're online - if so, execute immediately
        if (isNetworkAvailable()) {
            return try {
                val response = apiService.executeTrade(request)
                if (response.isSuccessful && response.body() != null) {
                    TradeQueueResult.ExecutedImmediately(response.body()!!)
                } else {
                    // Failed, but network is available - don't queue as it may be a validation error
                    TradeQueueResult.Failed(
                        response.errorBody()?.string() ?: "Trade execution failed"
                    )
                }
            } catch (e: Exception) {
                // Network error while online - queue for retry
                val syncId = queueSync(
                    operationType = OP_EXECUTE_TRADE,
                    entityType = "trade",
                    entityId = null,
                    payload = request
                )
                TradeQueueResult.Queued(syncId)
            }
        }

        // Offline - queue the trade
        val syncId = queueSync(
            operationType = OP_EXECUTE_TRADE,
            entityType = "trade",
            entityId = null,
            payload = request
        )
        return TradeQueueResult.Queued(syncId)
    }

    /**
     * Check if a queued trade is still valid (not expired due to TOTP timeout).
     *
     * @param createdAt The timestamp when the trade was queued
     * @return true if the trade is still valid, false if expired
     */
    private fun isTradeStillValid(createdAt: Instant): Boolean {
        val maxAge = Duration.ofMinutes(TRADE_MAX_AGE_MINUTES)
        val age = Duration.between(createdAt, Instant.now())
        return age < maxAge
    }

    /**
     * Process all pending sync operations.
     */
    suspend fun processPendingSyncs(): SyncResult {
        if (_isSyncing.value) return SyncResult(0, 0, 0)

        _isSyncing.value = true

        var successCount = 0
        var failureCount = 0

        try {
            val pendingSyncs = syncDao.getPendingSyncs()

            for (sync in pendingSyncs) {
                try {
                    syncDao.updateStatus(sync.id, "syncing", Instant.now())

                    val success = when (sync.operationType) {
                        OP_CREATE_HOLDING -> processCreateHolding(sync)
                        OP_UPDATE_HOLDING -> processUpdateHolding(sync)
                        OP_DELETE_HOLDING -> processDeleteHolding(sync)
                        OP_CREATE_PORTFOLIO -> processCreatePortfolio(sync)
                        OP_UPDATE_NOTIFICATION -> processUpdateNotification(sync)
                        OP_EXECUTE_TRADE -> processExecuteTrade(sync)
                        else -> false
                    }

                    if (success) {
                        syncDao.updateStatus(sync.id, "completed", Instant.now())
                        successCount++
                    } else {
                        syncDao.markFailed(sync.id, "Operation failed", Instant.now())
                        failureCount++
                    }
                } catch (e: Exception) {
                    syncDao.markFailed(sync.id, e.message ?: "Unknown error", Instant.now())
                    failureCount++
                }
            }

            // Process retryable syncs
            val retryableSyncs = syncDao.getRetryableSyncs()
            for (sync in retryableSyncs) {
                try {
                    syncDao.updateStatus(sync.id, "syncing", Instant.now())
                    val success = processSync(sync)

                    if (success) {
                        syncDao.updateStatus(sync.id, "completed", Instant.now())
                        successCount++
                    } else {
                        syncDao.markFailed(sync.id, "Retry failed", Instant.now())
                        failureCount++
                    }
                } catch (e: Exception) {
                    syncDao.markFailed(sync.id, e.message ?: "Unknown error", Instant.now())
                    failureCount++
                }
            }

            // Clean up completed syncs
            syncDao.deleteCompleted()
        } finally {
            _isSyncing.value = false
        }

        return SyncResult(
            totalProcessed = successCount + failureCount,
            successful = successCount,
            failed = failureCount
        )
    }

    private suspend fun processSync(sync: PendingSync): Boolean {
        return when (sync.operationType) {
            OP_CREATE_HOLDING -> processCreateHolding(sync)
            OP_UPDATE_HOLDING -> processUpdateHolding(sync)
            OP_DELETE_HOLDING -> processDeleteHolding(sync)
            OP_CREATE_PORTFOLIO -> processCreatePortfolio(sync)
            OP_UPDATE_NOTIFICATION -> processUpdateNotification(sync)
            OP_EXECUTE_TRADE -> processExecuteTrade(sync)
            else -> false
        }
    }

    private suspend fun processCreateHolding(sync: PendingSync): Boolean {
        return try {
            val request = moshi.adapter(AddHoldingRequest::class.java).fromJson(sync.payload)
                ?: return false
            val portfolioId = sync.entityId ?: return false

            val response = apiService.addHolding(portfolioId, request)
            if (response.isSuccessful && response.body() != null) {
                val addResponse = response.body()!!
                // Convert AddHoldingResponse to Holding and save to local DB
                val holding = com.tensorportfolio.domain.entities.Holding(
                    id = addResponse.id,
                    portfolioId = addResponse.portfolioId,
                    symbol = addResponse.symbol,
                    quantity = addResponse.quantity,
                    averageCost = addResponse.costPerUnit
                )
                holdingDao.insert(holding.toCached(portfolioId))
                // Remove the temp holding if it exists
                val tempId = "${portfolioId}_${request.symbol}_temp"
                holdingDao.deleteById(tempId)
                true
            } else {
                false
            }
        } catch (e: Exception) {
            false
        }
    }

    private suspend fun processUpdateHolding(sync: PendingSync): Boolean {
        return try {
            val request = moshi.adapter(UpdateHoldingRequest::class.java).fromJson(sync.payload)
                ?: return false
            val holdingId = sync.entityId ?: return false

            val response = apiService.updateHolding(holdingId, request)
            if (response.isSuccessful && response.body() != null) {
                val holding = response.body()!!
                // Update local DB
                holdingDao.getById(holdingId)?.let { cached ->
                    holdingDao.insert(holding.toCached(cached.portfolioId))
                }
                true
            } else {
                false
            }
        } catch (e: Exception) {
            false
        }
    }

    private suspend fun processDeleteHolding(sync: PendingSync): Boolean {
        return try {
            val holdingId = sync.entityId ?: return false

            val response = apiService.deleteHolding(holdingId)
            if (response.isSuccessful) {
                // Ensure deleted from local DB
                holdingDao.deleteById(holdingId)
                true
            } else {
                false
            }
        } catch (e: Exception) {
            false
        }
    }

    private suspend fun processCreatePortfolio(sync: PendingSync): Boolean {
        return try {
            val request = moshi.adapter(CreatePortfolioRequest::class.java).fromJson(sync.payload)
                ?: return false

            val response = apiService.createPortfolio(request)
            if (response.isSuccessful && response.body() != null) {
                val portfolio = response.body()!!
                portfolioDao.insert(portfolio.toCached())
                true
            } else {
                false
            }
        } catch (e: Exception) {
            false
        }
    }

    private suspend fun processUpdateNotification(sync: PendingSync): Boolean {
        return try {
            val notificationId = sync.entityId ?: return false
            val response = apiService.markNotificationRead(notificationId)
            response.isSuccessful
        } catch (e: Exception) {
            false
        }
    }

    /**
     * Process a queued trade execution.
     *
     * Checks for TOTP expiry before executing. If the trade was queued
     * more than [TRADE_MAX_AGE_MINUTES] minutes ago, it will be marked as
     * expired and not executed.
     */
    private suspend fun processExecuteTrade(sync: PendingSync): Boolean {
        // Check if trade has expired due to TOTP timeout
        if (!isTradeStillValid(sync.createdAt)) {
            // Trade expired - mark as failed with specific error
            syncDao.markFailed(
                sync.id,
                "Trade expired: TOTP window exceeded (queued ${TRADE_MAX_AGE_MINUTES}+ minutes ago)",
                Instant.now()
            )
            return false
        }

        return try {
            val request = moshi.adapter(TradeExecuteRequest::class.java).fromJson(sync.payload)
                ?: return false

            val response = apiService.executeTrade(request)
            if (response.isSuccessful && response.body() != null) {
                // Trade executed successfully
                true
            } else {
                // Trade failed - extract error message
                val errorBody = response.errorBody()?.string()
                syncDao.markFailed(
                    sync.id,
                    "Trade failed: ${errorBody ?: "Unknown error (${response.code()})"}",
                    Instant.now()
                )
                false
            }
        } catch (e: Exception) {
            false
        }
    }

    /**
     * Observe pending sync count.
     */
    fun observePendingCount(): Flow<Int> {
        return syncDao.observePendingCount()
    }

    /**
     * Schedule periodic sync using coroutines.
     */
    fun schedulePeriodicSync(intervalMinutes: Long = 15) {
        periodicSyncJob?.cancel()
        periodicSyncJob = coroutineScope.launch {
            while (isActive) {
                delay(Duration.ofMinutes(intervalMinutes).toMillis())
                if (isNetworkAvailable()) {
                    processPendingSyncs()
                }
            }
        }
    }

    /**
     * Cancel scheduled periodic sync.
     */
    fun cancelPeriodicSync() {
        periodicSyncJob?.cancel()
        periodicSyncJob = null
    }

    /**
     * Request immediate sync.
     */
    fun requestImmediateSync() {
        coroutineScope.launch {
            if (isNetworkAvailable()) {
                processPendingSyncs()
            }
        }
    }

    /**
     * Register network callback to sync when connectivity is restored.
     */
    fun registerNetworkCallback() {
        val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE)
            as? ConnectivityManager ?: return

        val networkRequest = NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .addCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
            .build()

        networkCallback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                // Network available, trigger sync
                requestImmediateSync()
            }
        }

        connectivityManager.registerNetworkCallback(networkRequest, networkCallback!!)
    }

    /**
     * Unregister network callback.
     */
    fun unregisterNetworkCallback() {
        networkCallback?.let { callback ->
            val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE)
                as? ConnectivityManager
            connectivityManager?.unregisterNetworkCallback(callback)
        }
        networkCallback = null
    }

    /**
     * Check if network is available.
     */
    private fun isNetworkAvailable(): Boolean {
        val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE)
            as? ConnectivityManager ?: return false

        val network = connectivityManager.activeNetwork ?: return false
        val capabilities = connectivityManager.getNetworkCapabilities(network) ?: return false

        return capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
                capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }

    /**
     * Clear all pending syncs (useful on logout).
     */
    suspend fun clearPendingSyncs() {
        syncDao.deleteAll()
    }

    // ==================== Data Refresh Methods ====================

    /**
     * Refresh all portfolios from the server.
     */
    suspend fun refreshPortfolios() {
        Log.d(TAG, "Refreshing portfolios from server")
        try {
            val response = apiService.getPortfolios()
            if (response.isSuccessful && response.body() != null) {
                val portfolios = response.body()!!
                val cachedPortfolios = portfolios.toCachedPortfolios()
                portfolioDao.insertAll(cachedPortfolios)
                Log.d(TAG, "Refreshed ${cachedPortfolios.size} portfolios")
            } else {
                Log.w(TAG, "Failed to refresh portfolios: ${response.code()}")
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error refreshing portfolios", e)
            throw e
        }
    }

    /**
     * Refresh a specific portfolio from the server.
     */
    suspend fun refreshPortfolio(portfolioId: String) {
        Log.d(TAG, "Refreshing portfolio: $portfolioId")
        try {
            val response = apiService.getPortfolio(portfolioId)
            if (response.isSuccessful && response.body() != null) {
                val portfolio = response.body()!!
                portfolioDao.insert(portfolio.toCached())
                Log.d(TAG, "Refreshed portfolio: $portfolioId")
            } else {
                Log.w(TAG, "Failed to refresh portfolio: ${response.code()}")
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error refreshing portfolio", e)
            throw e
        }
    }

    /**
     * Refresh holdings for all portfolios.
     */
    suspend fun refreshAllHoldings() {
        Log.d(TAG, "Refreshing all holdings")
        try {
            val portfolios = portfolioDao.getAll()
            for (portfolio in portfolios) {
                refreshHoldings(portfolio.id)
            }
            Log.d(TAG, "Refreshed holdings for ${portfolios.size} portfolios")
        } catch (e: Exception) {
            Log.e(TAG, "Error refreshing all holdings", e)
            throw e
        }
    }

    /**
     * Refresh holdings for a specific portfolio.
     */
    suspend fun refreshHoldings(portfolioId: String) {
        Log.d(TAG, "Refreshing holdings for portfolio: $portfolioId")
        try {
            val response = apiService.getHoldings(portfolioId)
            if (response.isSuccessful && response.body() != null) {
                val holdings = response.body()!!
                val cachedHoldings = holdings.toCachedHoldings(portfolioId)
                holdingDao.deleteByPortfolio(portfolioId)
                holdingDao.insertAll(cachedHoldings)
                Log.d(TAG, "Refreshed ${cachedHoldings.size} holdings for portfolio: $portfolioId")
            } else {
                Log.w(TAG, "Failed to refresh holdings: ${response.code()}")
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error refreshing holdings", e)
            throw e
        }
    }

    /**
     * Refresh prices for all holdings.
     */
    suspend fun refreshPrices() {
        Log.d(TAG, "Refreshing prices")
        try {
            // Get all unique symbols from holdings
            val holdings = holdingDao.getAll()
            val symbols = holdings.map { it.symbol }.distinct()

            Log.d(TAG, "Fetching prices for ${symbols.size} symbols")

            // Fetch prices for each symbol (API doesn't have batch endpoint)
            for (symbol in symbols) {
                try {
                    val response = apiService.getQuote(symbol)
                    if (response.isSuccessful && response.body() != null) {
                        val quote = response.body()!!
                        val cachedPrice = CachedPrice(
                            symbol = quote.symbol,
                            currentPrice = quote.currentPrice,
                            dayChange = quote.dayChange,
                            dayChangePercent = quote.dayChangePercent,
                            bidPrice = quote.bidPrice,
                            askPrice = quote.askPrice,
                            dayHigh = quote.dayHigh,
                            dayLow = quote.dayLow,
                            volume = quote.volume,
                            cachedAt = Instant.now()
                        )
                        priceDao.insert(cachedPrice)
                    }
                } catch (e: Exception) {
                    Log.w(TAG, "Failed to fetch price for $symbol: ${e.message}")
                    // Continue with other symbols
                }
            }

            Log.d(TAG, "Refreshed prices")
        } catch (e: Exception) {
            Log.e(TAG, "Error refreshing prices", e)
            throw e
        }
    }

    /**
     * Clean up resources.
     */
    fun cleanup() {
        cancelPeriodicSync()
        unregisterNetworkCallback()
        coroutineScope.cancel()
    }
}

/**
 * Result of a sync operation.
 */
data class SyncResult(
    val totalProcessed: Int,
    val successful: Int,
    val failed: Int
)

/**
 * Result of queueing a trade execution.
 */
sealed class TradeQueueResult {
    /**
     * Trade was executed immediately (device was online).
     */
    data class ExecutedImmediately(
        val response: com.tensorportfolio.domain.entities.TradeExecuteResponse
    ) : TradeQueueResult()

    /**
     * Trade was queued for later execution (device was offline).
     * @param syncId The ID of the queued sync operation
     */
    data class Queued(val syncId: Long) : TradeQueueResult()

    /**
     * Trade failed and was not queued (e.g., validation error while online).
     * @param error The error message
     */
    data class Failed(val error: String) : TradeQueueResult()

    /**
     * Trade was rejected because it expired (TOTP timeout).
     */
    data class Expired(val message: String = "Trade expired due to TOTP timeout") : TradeQueueResult()
}
