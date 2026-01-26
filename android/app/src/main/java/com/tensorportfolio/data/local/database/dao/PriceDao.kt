package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedPrice
import kotlinx.coroutines.flow.Flow

@Dao
interface PriceDao {
    @Query("SELECT * FROM prices")
    suspend fun getAll(): List<CachedPrice>

    @Query("SELECT * FROM prices WHERE symbol = :symbol")
    suspend fun getBySymbol(symbol: String): CachedPrice?

    @Query("SELECT * FROM prices WHERE symbol = :symbol")
    fun observeBySymbol(symbol: String): Flow<CachedPrice?>

    @Query("SELECT * FROM prices WHERE symbol IN (:symbols)")
    suspend fun getBySymbols(symbols: List<String>): List<CachedPrice>

    @Query("SELECT * FROM prices WHERE symbol IN (:symbols)")
    fun observeBySymbols(symbols: List<String>): Flow<List<CachedPrice>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(price: CachedPrice)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(prices: List<CachedPrice>)

    @Update
    suspend fun update(price: CachedPrice)

    @Delete
    suspend fun delete(price: CachedPrice)

    @Query("DELETE FROM prices WHERE symbol = :symbol")
    suspend fun deleteBySymbol(symbol: String)

    @Query("DELETE FROM prices")
    suspend fun deleteAll()

    @Query("DELETE FROM prices WHERE cachedAt < :olderThan")
    suspend fun deleteOlderThan(olderThan: java.time.Instant)
}
