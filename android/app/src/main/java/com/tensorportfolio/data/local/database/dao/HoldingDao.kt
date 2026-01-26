package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedHolding
import kotlinx.coroutines.flow.Flow

@Dao
interface HoldingDao {
    @Query("SELECT * FROM holdings")
    suspend fun getAll(): List<CachedHolding>

    @Query("SELECT * FROM holdings WHERE portfolioId = :portfolioId ORDER BY currentValue DESC")
    suspend fun getByPortfolio(portfolioId: String): List<CachedHolding>

    @Query("SELECT * FROM holdings WHERE portfolioId = :portfolioId ORDER BY currentValue DESC")
    fun observeByPortfolio(portfolioId: String): Flow<List<CachedHolding>>

    @Query("SELECT * FROM holdings WHERE id = :id")
    suspend fun getById(id: String): CachedHolding?

    @Query("SELECT * FROM holdings WHERE id = :id")
    fun observeById(id: String): Flow<CachedHolding?>

    @Query("SELECT * FROM holdings WHERE symbol = :symbol")
    suspend fun getBySymbol(symbol: String): List<CachedHolding>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(holding: CachedHolding)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(holdings: List<CachedHolding>)

    @Update
    suspend fun update(holding: CachedHolding)

    @Delete
    suspend fun delete(holding: CachedHolding)

    @Query("DELETE FROM holdings WHERE id = :id")
    suspend fun deleteById(id: String)

    @Query("DELETE FROM holdings WHERE portfolioId = :portfolioId")
    suspend fun deleteByPortfolio(portfolioId: String)

    @Query("DELETE FROM holdings")
    suspend fun deleteAll()

    @Query("SELECT COUNT(*) FROM holdings WHERE portfolioId = :portfolioId")
    suspend fun countByPortfolio(portfolioId: String): Int
}
