package com.tensorportfolio.data.local.database.dao

import androidx.room.*
import com.tensorportfolio.data.local.database.entities.CachedMarketRegime
import kotlinx.coroutines.flow.Flow

@Dao
interface MarketDataDao {
    @Query("SELECT * FROM market_regime WHERE id = 1")
    suspend fun getMarketRegime(): CachedMarketRegime?

    @Query("SELECT * FROM market_regime WHERE id = 1")
    fun observeMarketRegime(): Flow<CachedMarketRegime?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertMarketRegime(regime: CachedMarketRegime)

    @Query("DELETE FROM market_regime")
    suspend fun clearMarketRegime()
}
