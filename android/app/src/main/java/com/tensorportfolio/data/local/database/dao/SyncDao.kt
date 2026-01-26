package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.PendingSync
import kotlinx.coroutines.flow.Flow
import java.time.Instant

@Dao
interface SyncDao {
    @Query("SELECT * FROM pending_syncs WHERE status = 'pending' ORDER BY createdAt ASC")
    suspend fun getPendingSyncs(): List<PendingSync>

    @Query("SELECT * FROM pending_syncs WHERE status = 'pending' ORDER BY createdAt ASC")
    fun observePendingSyncs(): Flow<List<PendingSync>>

    @Query("SELECT * FROM pending_syncs WHERE status = 'failed' AND retryCount < maxRetries ORDER BY createdAt ASC")
    suspend fun getRetryableSyncs(): List<PendingSync>

    @Query("SELECT * FROM pending_syncs WHERE id = :id")
    suspend fun getById(id: Long): PendingSync?

    @Query("SELECT COUNT(*) FROM pending_syncs WHERE status = 'pending'")
    suspend fun getPendingCount(): Int

    @Query("SELECT COUNT(*) FROM pending_syncs WHERE status = 'pending'")
    fun observePendingCount(): Flow<Int>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(sync: PendingSync): Long

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(syncs: List<PendingSync>)

    @Update
    suspend fun update(sync: PendingSync)

    @Query("UPDATE pending_syncs SET status = :status, lastAttemptAt = :attemptAt WHERE id = :id")
    suspend fun updateStatus(id: Long, status: String, attemptAt: Instant)

    @Query("UPDATE pending_syncs SET status = 'failed', errorMessage = :error, retryCount = retryCount + 1, lastAttemptAt = :attemptAt WHERE id = :id")
    suspend fun markFailed(id: Long, error: String, attemptAt: Instant)

    @Delete
    suspend fun delete(sync: PendingSync)

    @Query("DELETE FROM pending_syncs WHERE id = :id")
    suspend fun deleteById(id: Long)

    @Query("DELETE FROM pending_syncs WHERE status = 'completed'")
    suspend fun deleteCompleted()

    @Query("DELETE FROM pending_syncs")
    suspend fun deleteAll()
}
