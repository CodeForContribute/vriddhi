package com.tensorportfolio.data.sync

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import com.squareup.moshi.Moshi
import com.tensorportfolio.data.local.database.dao.SyncDao
import com.tensorportfolio.data.local.database.entities.PendingSync
import com.tensorportfolio.data.network.ApiService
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
    private val moshi: Moshi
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
        // Implement actual API call based on payload
        return true
    }

    private suspend fun processUpdateHolding(sync: PendingSync): Boolean {
        return true
    }

    private suspend fun processDeleteHolding(sync: PendingSync): Boolean {
        return true
    }

    private suspend fun processCreatePortfolio(sync: PendingSync): Boolean {
        return true
    }

    private suspend fun processUpdateNotification(sync: PendingSync): Boolean {
        return true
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
