package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate

@Entity(
    tableName = "tax_lots",
    indices = [Index("holdingId"), Index("portfolioId")]
)
data class CachedTaxLot(
    @PrimaryKey
    val id: String,
    val holdingId: String,
    val portfolioId: String,
    val purchaseDate: LocalDate,
    val purchasePrice: BigDecimal,
    val quantity: BigDecimal,
    val remainingQuantity: BigDecimal,
    val costBasis: BigDecimal,
    val costPerUnit: BigDecimal,
    val currentValue: BigDecimal? = null,
    val unrealizedPnl: BigDecimal? = null,
    val holdingPeriodDays: Int,
    val taxType: String, // "stcg" or "ltcg"
    val isClosed: Boolean = false,
    val cachedAt: Instant = Instant.now()
)
