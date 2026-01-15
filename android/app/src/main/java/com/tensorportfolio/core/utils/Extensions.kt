package com.tensorportfolio.core.utils

import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit

/**
 * Format a BigDecimal as Indian currency (with ₹ symbol and Indian number grouping)
 * Indian format: 1,00,000 (lakhs) instead of 100,000
 */
fun BigDecimal.formatIndianCurrency(compact: Boolean = false): String {
    val absValue = this.abs().toDouble()
    val sign = if (this < BigDecimal.ZERO) "-" else ""

    if (compact) {
        return when {
            absValue >= 10_000_000 -> "${sign}₹${String.format("%.2f", absValue / 10_000_000)} Cr"
            absValue >= 100_000 -> "${sign}₹${String.format("%.2f", absValue / 100_000)} L"
            absValue >= 1000 -> "${sign}₹${String.format("%.2f", absValue / 1000)} K"
            else -> formatIndianCurrency(false)
        }
    }

    // Indian number format: ##,##,##,###.##
    val formatter = DecimalFormat("#,##,##,###.##")
    return "${sign}₹${formatter.format(absValue)}"
}

/**
 * Format a BigDecimal as a percentage with sign
 */
fun BigDecimal.formatPercent(): String {
    val sign = if (this >= BigDecimal.ZERO) "+" else ""
    return "${sign}${this.setScale(2, RoundingMode.HALF_UP)}%"
}

/**
 * Format a BigDecimal as a quantity (remove trailing zeros)
 */
fun BigDecimal.formatQuantity(): String {
    return this.stripTrailingZeros().toPlainString()
}

/**
 * Format a BigDecimal with specified decimal places
 */
fun BigDecimal.formatDecimal(decimalPlaces: Int = 2): String {
    return this.setScale(decimalPlaces, RoundingMode.HALF_UP).toPlainString()
}

/**
 * Convert timestamp to relative time string (e.g., "2 hours ago")
 */
fun Long.toRelativeTime(): String {
    val now = Instant.now()
    val time = Instant.ofEpochMilli(this)
    val minutes = ChronoUnit.MINUTES.between(time, now)
    val hours = ChronoUnit.HOURS.between(time, now)
    val days = ChronoUnit.DAYS.between(time, now)

    return when {
        minutes < 1 -> "Just now"
        minutes < 60 -> "${minutes}m ago"
        hours < 24 -> "${hours}h ago"
        days < 7 -> "${days}d ago"
        days < 30 -> "${days / 7}w ago"
        days < 365 -> "${days / 30}mo ago"
        else -> "${days / 365}y ago"
    }
}

/**
 * Convert LocalDateTime to relative time string
 */
fun LocalDateTime.toRelativeTime(): String {
    val now = LocalDateTime.now()
    val minutes = ChronoUnit.MINUTES.between(this, now)
    val hours = ChronoUnit.HOURS.between(this, now)
    val days = ChronoUnit.DAYS.between(this, now)

    return when {
        minutes < 1 -> "Just now"
        minutes < 60 -> "${minutes}m ago"
        hours < 24 -> "${hours}h ago"
        days < 7 -> "${days}d ago"
        days < 30 -> "${days / 7}w ago"
        days < 365 -> "${days / 30}mo ago"
        else -> "${days / 365}y ago"
    }
}

/**
 * Format LocalDateTime as date string
 */
fun LocalDateTime.formatDate(): String {
    return this.format(DateTimeFormatter.ofPattern("dd/MM/yyyy"))
}

/**
 * Format LocalDateTime as date and time string
 */
fun LocalDateTime.formatDateTime(): String {
    return this.format(DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm"))
}

/**
 * Convert epoch millis to LocalDateTime
 */
fun Long.toLocalDateTime(): LocalDateTime {
    return LocalDateTime.ofInstant(
        Instant.ofEpochMilli(this),
        ZoneId.systemDefault()
    )
}

/**
 * Validate PAN number format
 */
fun String.isValidPan(): Boolean {
    val panRegex = Regex("^[A-Z]{5}[0-9]{4}[A-Z]{1}$")
    return panRegex.matches(this.uppercase().trim())
}

/**
 * Validate Indian mobile number format
 */
fun String.isValidIndianPhone(): Boolean {
    val phoneRegex = Regex("^(\\+91)?[6-9]\\d{9}$")
    return phoneRegex.matches(this.replace(" ", "").replace("-", ""))
}

/**
 * Validate email format
 */
fun String.isValidEmail(): Boolean {
    val emailRegex = Regex("^[A-Za-z0-9+_.-]+@[A-Za-z0-9.-]+$")
    return emailRegex.matches(this.trim())
}

/**
 * Mask PAN number for display
 */
fun String.maskPan(): String {
    if (this.length != 10) return this
    return "${this.take(2)}${"*".repeat(6)}${this.takeLast(2)}"
}

/**
 * Mask phone number for display
 */
fun String.maskPhone(): String {
    val cleaned = this.replace(Regex("[^0-9]"), "")
    if (cleaned.length < 10) return this
    return "${"*".repeat(cleaned.length - 4)}${cleaned.takeLast(4)}"
}

/**
 * Mask email for display
 */
fun String.maskEmail(): String {
    val parts = this.split("@")
    if (parts.size != 2) return this
    val username = parts[0]
    val domain = parts[1]
    val maskedUsername = if (username.length > 3) {
        "${username.take(2)}${"*".repeat(username.length - 2)}"
    } else {
        "${"*".repeat(username.length)}"
    }
    return "$maskedUsername@$domain"
}
