package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedBroker
import kotlinx.coroutines.flow.Flow

@Dao
interface BrokerDao {
    @Query("SELECT * FROM brokers")
    suspend fun getAll(): List<CachedBroker>

    @Query("SELECT * FROM brokers")
    fun observeAll(): Flow<List<CachedBroker>>

    @Query("SELECT * FROM brokers WHERE isConnected = 1")
    suspend fun getConnected(): List<CachedBroker>

    @Query("SELECT * FROM brokers WHERE isConnected = 1")
    fun observeConnected(): Flow<List<CachedBroker>>

    @Query("SELECT * FROM brokers WHERE brokerType = :type")
    suspend fun getByType(type: String): CachedBroker?

    @Query("SELECT * FROM brokers WHERE brokerType = :type")
    fun observeByType(type: String): Flow<CachedBroker?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(broker: CachedBroker)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(brokers: List<CachedBroker>)

    @Update
    suspend fun update(broker: CachedBroker)

    @Query("UPDATE brokers SET isConnected = 0 WHERE brokerType = :type")
    suspend fun disconnect(type: String)

    @Query("UPDATE brokers SET lastSync = :lastSync, holdingsCount = :holdingsCount WHERE brokerType = :type")
    suspend fun updateSyncInfo(type: String, lastSync: String, holdingsCount: Int)

    @Delete
    suspend fun delete(broker: CachedBroker)

    @Query("DELETE FROM brokers WHERE brokerType = :type")
    suspend fun deleteByType(type: String)

    @Query("DELETE FROM brokers")
    suspend fun deleteAll()
}
