package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDateTime

@Entity(tableName = "portfolios")
data class CachedPortfolio(
    @PrimaryKey
    val id: String,
    val userId: String,
    val name: String,
    val description: String? = null,
    val riskTolerance: String,
    val isActive: Boolean = true,
    val createdAt: LocalDateTime,
    val updatedAt: LocalDateTime,
    // Summary data
    val totalValue: BigDecimal? = null,
    val totalInvested: BigDecimal? = null,
    val totalPnl: BigDecimal? = null,
    val totalPnlPercent: BigDecimal? = null,
    val dayPnl: BigDecimal? = null,
    val dayPnlPercent: BigDecimal? = null,
    val holdingsCount: Int? = null,
    // Cache metadata
    val cachedAt: Instant = Instant.now(),
    val isStale: Boolean = false
)
