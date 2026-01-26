package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDateTime

@Entity(
    tableName = "holdings",
    foreignKeys = [
        ForeignKey(
            entity = CachedPortfolio::class,
            parentColumns = ["id"],
            childColumns = ["portfolioId"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [Index("portfolioId")]
)
data class CachedHolding(
    @PrimaryKey
    val id: String,
    val portfolioId: String,
    val securityId: String,
    val symbol: String,
    val name: String,
    val quantity: BigDecimal,
    val averageCost: BigDecimal,
    val totalCostBasis: BigDecimal,
    val currentPrice: BigDecimal? = null,
    val currentValue: BigDecimal? = null,
    val unrealizedPnl: BigDecimal? = null,
    val unrealizedPnlPercent: BigDecimal? = null,
    val currentWeight: BigDecimal? = null,
    val targetWeight: BigDecimal? = null,
    val sector: String? = null,
    val updatedAt: LocalDateTime = LocalDateTime.now(),
    val cachedAt: Instant = Instant.now()
)
