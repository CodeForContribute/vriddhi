package com.tensorportfolio.data.local.database.entities

import androidx.room.Entity
import androidx.room.PrimaryKey
import java.time.Instant

@Entity(tableName = "notifications")
data class CachedNotification(
    @PrimaryKey
    val id: String,
    val title: String,
    val body: String,
    val notificationType: String,
    val isRead: Boolean = false,
    val createdAt: Instant,
    val data: String? = null // JSON string
)
