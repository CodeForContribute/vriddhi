package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.time.Instant

@Entity(tableName = "brokers")
data class CachedBroker(
    @PrimaryKey
    val id: String,
    val brokerType: String, // zerodha, upstox, groww
    val isConnected: Boolean = false,
    val brokerUserId: String? = null,
    val brokerUserName: String? = null,
    val connectedAt: String? = null,
    val expiresAt: String? = null,
    val lastSync: String? = null,
    val holdingsCount: Int = 0,
    val cachedAt: Instant = Instant.now()
)
