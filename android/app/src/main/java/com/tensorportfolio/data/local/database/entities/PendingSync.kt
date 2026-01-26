package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.time.Instant

@Entity(tableName = "pending_syncs")
data class PendingSync(
    @PrimaryKey(autoGenerate = true)
    val id: Long = 0,
    val operationType: String, // create_holding, update_holding, delete_holding, etc.
    val entityType: String, // holding, portfolio, notification, trade
    val entityId: String? = null,
    val payload: String, // JSON payload
    val status: String = "pending", // pending, syncing, completed, failed
    val retryCount: Int = 0,
    val maxRetries: Int = 3,
    val errorMessage: String? = null,
    val createdAt: Instant = Instant.now(),
    val lastAttemptAt: Instant? = null
)
