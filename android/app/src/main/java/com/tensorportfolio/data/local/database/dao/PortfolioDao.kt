package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedPortfolio
import kotlinx.coroutines.flow.Flow
import java.math.BigDecimal
import java.time.Instant

@Dao
interface PortfolioDao {
    @Query("SELECT * FROM portfolios ORDER BY createdAt DESC")
    suspend fun getAll(): List<CachedPortfolio>

    @Query("SELECT * FROM portfolios ORDER BY createdAt DESC")
    fun observeAll(): Flow<List<CachedPortfolio>>

    @Query("SELECT * FROM portfolios WHERE id = :id")
    suspend fun getById(id: String): CachedPortfolio?

    @Query("SELECT * FROM portfolios WHERE id = :id")
    fun observeById(id: String): Flow<CachedPortfolio?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(portfolio: CachedPortfolio)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(portfolios: List<CachedPortfolio>)

    @Update
    suspend fun update(portfolio: CachedPortfolio)

    @Query("""
        UPDATE portfolios SET
            totalValue = :totalValue,
            totalInvested = :totalInvested,
            totalPnl = :totalPnl,
            totalPnlPercent = :totalPnlPercent,
            dayPnl = :dayPnl,
            dayPnlPercent = :dayPnlPercent,
            holdingsCount = :holdingsCount,
            cachedAt = :cachedAt
        WHERE id = :portfolioId
    """)
    suspend fun updateSummary(
        portfolioId: String,
        totalValue: BigDecimal?,
        totalInvested: BigDecimal?,
        totalPnl: BigDecimal?,
        totalPnlPercent: BigDecimal?,
        dayPnl: BigDecimal?,
        dayPnlPercent: BigDecimal?,
        holdingsCount: Int?,
        cachedAt: Instant
    )

    @Delete
    suspend fun delete(portfolio: CachedPortfolio)

    @Query("DELETE FROM portfolios WHERE id = :id")
    suspend fun deleteById(id: String)

    @Query("DELETE FROM portfolios")
    suspend fun deleteAll()

    @Query("UPDATE portfolios SET isStale = 1")
    suspend fun markAllStale()

    @Query("SELECT COUNT(*) FROM portfolios")
    suspend fun count(): Int
}
