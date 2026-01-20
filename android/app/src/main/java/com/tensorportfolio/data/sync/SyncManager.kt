package com.tensorportfolio.data.sync

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import com.squareup.moshi.Moshi
import com.tensorportfolio.data.local.database.dao.HoldingDao
import com.tensorportfolio.data.local.database.dao.PortfolioDao
import com.tensorportfolio.data.local.database.dao.SyncDao
import com.tensorportfolio.data.local.database.entities.PendingSync
import com.tensorportfolio.data.local.database.mappers.toCached
import com.tensorportfolio.data.local.database.mappers.toCachedPortfolios
import com.tensorportfolio.data.network.AddHoldingRequest
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.CreatePortfolioRequest
import com.tensorportfolio.data.network.UpdateHoldingRequest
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
    private val portfolioDao: PortfolioDao
) {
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
                        "create_holding" -> processCreateHolding(sync)
                        "update_holding" -> processUpdateHolding(sync)
                        "delete_holding" -> processDeleteHolding(sync)
                        "create_portfolio" -> processCreatePortfolio(sync)
                        "update_notification" -> processUpdateNotification(sync)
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
            "create_holding" -> processCreateHolding(sync)
            "update_holding" -> processUpdateHolding(sync)
            "delete_holding" -> processDeleteHolding(sync)
            "create_portfolio" -> processCreatePortfolio(sync)
            "update_notification" -> processUpdateNotification(sync)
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
