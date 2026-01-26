package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDateTime

@Entity(tableName = "market_regime")
data class CachedMarketRegime(
    @PrimaryKey
    val id: Int = 1, // Single row table
    val regime: String,
    val regimeDisplay: String,
    val confidence: BigDecimal,
    val probabilities: Map<String, BigDecimal>,
    val niftyReturn1M: BigDecimal? = null,
    val niftyVolatility: BigDecimal? = null,
    val fiiNetFlow: BigDecimal? = null,
    val indiaVix: BigDecimal? = null,
    val updatedAt: LocalDateTime = LocalDateTime.now(),
    val cachedAt: Instant = Instant.now()
)
