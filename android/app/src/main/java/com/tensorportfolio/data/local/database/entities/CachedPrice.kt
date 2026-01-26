package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.math.BigDecimal
import java.time.Instant

@Entity(tableName = "prices")
data class CachedPrice(
    @PrimaryKey
    val symbol: String,
    val currentPrice: BigDecimal,
    val dayChange: BigDecimal? = null,
    val dayChangePercent: BigDecimal? = null,
    val bidPrice: BigDecimal? = null,
    val askPrice: BigDecimal? = null,
    val dayHigh: BigDecimal? = null,
    val dayLow: BigDecimal? = null,
    val volume: Long? = null,
    val cachedAt: Instant = Instant.now()
)
