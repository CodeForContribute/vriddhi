package com.tensorportfolio.data.sync

import android.content.Context
import android.util.Log
import androidx.work.*
import java.util.concurrent.TimeUnit

/**
 * WorkManager worker that performs background sync operations.
 * Handles syncing pending operations and refreshing cached data.
 */
class SyncWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    companion object {
        private const val TAG = "SyncWorker"
        const val WORK_NAME = "tensor_portfolio_sync"
        const val WORK_NAME_PERIODIC = "tensor_portfolio_periodic_sync"

        // Input data keys
        const val KEY_SYNC_TYPE = "sync_type"
        const val KEY_PORTFOLIO_ID = "portfolio_id"

        // Sync types
        const val SYNC_TYPE_FULL = "full"
        const val SYNC_TYPE_PENDING = "pending"
        const val SYNC_TYPE_PRICES = "prices"

        /**
         * Schedule a one-time sync.
         */
        fun scheduleOneTime(
            context: Context,
            syncType: String = SYNC_TYPE_FULL,
            portfolioId: String? = null
        ) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(androidx.work.NetworkType.CONNECTED)
                .build()

            val inputData = Data.Builder()
                .putString(KEY_SYNC_TYPE, syncType)
                .apply {
                    portfolioId?.let { putString(KEY_PORTFOLIO_ID, it) }
                }
                .build()

            val workRequest = OneTimeWorkRequestBuilder<SyncWorker>()
                .setConstraints(constraints)
                .setInputData(inputData)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    WorkRequest.MIN_BACKOFF_MILLIS,
                    TimeUnit.MILLISECONDS
                )
                .build()

            WorkManager.getInstance(context)
                .enqueueUniqueWork(
                    WORK_NAME,
                    ExistingWorkPolicy.REPLACE,
                    workRequest
                )
        }

        /**
         * Schedule periodic sync.
         */
        fun schedulePeriodicSync(
            context: Context,
            intervalMinutes: Long = 15
        ) {
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(androidx.work.NetworkType.CONNECTED)
                .setRequiresBatteryNotLow(true)
                .build()

            val workRequest = PeriodicWorkRequestBuilder<SyncWorker>(
                intervalMinutes, TimeUnit.MINUTES
            )
                .setConstraints(constraints)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    WorkRequest.MIN_BACKOFF_MILLIS,
                    TimeUnit.MILLISECONDS
                )
                .build()

            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(
                    WORK_NAME_PERIODIC,
                    ExistingPeriodicWorkPolicy.KEEP,
                    workRequest
                )
        }

        /**
         * Cancel all sync work.
         */
        fun cancelAll(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(WORK_NAME)
            WorkManager.getInstance(context).cancelUniqueWork(WORK_NAME_PERIODIC)
        }

        /**
         * Trigger an immediate sync (convenience method).
         * Schedules a one-time sync for pending operations.
         */
        fun triggerImmediateSync(context: Context) {
            scheduleOneTime(context, SYNC_TYPE_PENDING)
        }
    }

    override suspend fun doWork(): Result {
        val syncType = inputData.getString(KEY_SYNC_TYPE) ?: SYNC_TYPE_FULL
        val portfolioId = inputData.getString(KEY_PORTFOLIO_ID)

        Log.d(TAG, "Starting sync work: type=$syncType, portfolioId=$portfolioId")

        return try {
            // Get SyncManager from Koin
            val syncManager = org.koin.java.KoinJavaComponent.get<SyncManager>(SyncManager::class.java)

            when (syncType) {
                SYNC_TYPE_PENDING -> {
                    // Process only pending sync operations
                    val result = syncManager.processPendingSyncs()
                    Log.d(TAG, "Pending sync completed: ${result.successful}/${result.totalProcessed} successful")
                }

                SYNC_TYPE_PRICES -> {
                    // Refresh prices only
                    syncManager.refreshPrices()
                    Log.d(TAG, "Price sync completed")
                }

                SYNC_TYPE_FULL -> {
                    // Full sync: pending operations + refresh all data
                    syncManager.processPendingSyncs()
                    syncManager.refreshPortfolios()
                    syncManager.refreshAllHoldings()
                    syncManager.refreshPrices()
                    Log.d(TAG, "Full sync completed")
                }
            }

            Result.success()
        } catch (e: Exception) {
            Log.e(TAG, "Sync work failed", e)

            // Retry if not a permanent failure
            if (runAttemptCount < 3) {
                Result.retry()
            } else {
                Result.failure()
            }
        }
    }
}
