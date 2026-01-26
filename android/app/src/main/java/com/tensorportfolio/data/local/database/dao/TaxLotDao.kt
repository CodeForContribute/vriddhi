package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedTaxLot
import kotlinx.coroutines.flow.Flow

@Dao
interface TaxLotDao {
    @Query("SELECT * FROM tax_lots WHERE holdingId = :holdingId AND isClosed = 0 ORDER BY purchaseDate ASC")
    suspend fun getOpenLotsByHolding(holdingId: String): List<CachedTaxLot>

    @Query("SELECT * FROM tax_lots WHERE holdingId = :holdingId ORDER BY purchaseDate ASC")
    suspend fun getAllByHolding(holdingId: String): List<CachedTaxLot>

    @Query("SELECT * FROM tax_lots WHERE holdingId = :holdingId AND isClosed = 0 ORDER BY purchaseDate ASC")
    fun observeOpenLotsByHolding(holdingId: String): Flow<List<CachedTaxLot>>

    @Query("SELECT * FROM tax_lots WHERE portfolioId = :portfolioId AND isClosed = 0")
    suspend fun getOpenLotsByPortfolio(portfolioId: String): List<CachedTaxLot>

    @Query("SELECT * FROM tax_lots WHERE portfolioId = :portfolioId AND isClosed = 0")
    fun observeOpenLotsByPortfolio(portfolioId: String): Flow<List<CachedTaxLot>>

    @Query("SELECT * FROM tax_lots WHERE id = :id")
    suspend fun getById(id: String): CachedTaxLot?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(taxLot: CachedTaxLot)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(taxLots: List<CachedTaxLot>)

    @Update
    suspend fun update(taxLot: CachedTaxLot)

    @Delete
    suspend fun delete(taxLot: CachedTaxLot)

    @Query("DELETE FROM tax_lots WHERE holdingId = :holdingId")
    suspend fun deleteByHolding(holdingId: String)

    @Query("DELETE FROM tax_lots WHERE portfolioId = :portfolioId")
    suspend fun deleteByPortfolio(portfolioId: String)

    @Query("DELETE FROM tax_lots")
    suspend fun deleteAll()

    @Query("SELECT SUM(unrealizedPnl) FROM tax_lots WHERE portfolioId = :portfolioId AND isClosed = 0 AND taxType = :taxType")
    suspend fun getUnrealizedGainsByType(portfolioId: String, taxType: String): java.math.BigDecimal?
}
