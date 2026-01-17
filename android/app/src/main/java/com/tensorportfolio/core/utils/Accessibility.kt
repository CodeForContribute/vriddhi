package com.tensorportfolio.core.utils

import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Locale

/**
 * Accessibility utilities for Tensor Portfolio Android app.
 *
 * This file provides helper functions and modifiers for improving
 * accessibility support across the app, including:
 * - Content descriptions for screen readers
 * - State descriptions for dynamic content
 * - Semantic grouping for related UI elements
 * - Readable currency and percentage formatting
 */
object Accessibility {

    // MARK: - Content Description Helpers

    /**
     * Formats a currency value for screen reader announcement.
     * Uses full words instead of symbols for clarity.
     *
     * Example: ₹12,50,000 -> "12 lakh 50 thousand rupees"
     */
    fun formatCurrencyForAccessibility(amount: BigDecimal): String {
        val value = amount.toDouble()
        return when {
            kotlin.math.abs(value) >= 10000000 -> {
                val crores = value / 10000000
                "${String.format("%.2f", crores)} crore rupees"
            }
            kotlin.math.abs(value) >= 100000 -> {
                val lakhs = value / 100000
                "${String.format("%.2f", lakhs)} lakh rupees"
            }
            kotlin.math.abs(value) >= 1000 -> {
                val thousands = value / 1000
                "${String.format("%.1f", thousands)} thousand rupees"
            }
            else -> {
                "${amount.toInt()} rupees"
            }
        }
    }

    /**
     * Formats P&L (Profit & Loss) for screen reader announcement.
     * Clearly indicates profit or loss.
     */
    fun formatPnLForAccessibility(amount: BigDecimal, percent: BigDecimal?): String {
        val profitLoss = if (amount >= BigDecimal.ZERO) "profit" else "loss"
        val amountText = formatCurrencyForAccessibility(amount.abs())
        val percentText = percent?.let { ", ${it.abs()}%" } ?: ""

        return "$amountText $profitLoss$percentText"
    }

    /**
     * Formats percentage change for screen reader.
     */
    fun formatPercentageForAccessibility(percent: Double): String {
        val direction = when {
            percent > 0 -> "up"
            percent < 0 -> "down"
            else -> "unchanged"
        }
        return if (percent != 0.0) {
            "$direction ${String.format("%.2f", kotlin.math.abs(percent))} percent"
        } else {
            "unchanged"
        }
    }

    /**
     * Creates accessible description for a holding card.
     */
    fun holdingCardDescription(
        symbol: String,
        name: String?,
        value: BigDecimal,
        changePercent: BigDecimal
    ): String {
        val displayName = name ?: symbol
        val valueText = formatCurrencyForAccessibility(value)
        val changeText = formatPercentageForAccessibility(changePercent.toDouble())

        return "$displayName, worth $valueText, $changeText today"
    }

    /**
     * Creates accessible description for market regime.
     */
    fun marketRegimeDescription(regime: String, displayName: String): String {
        return "Market regime: $displayName ($regime)"
    }

    /**
     * Creates accessible description for risk metrics.
     */
    fun riskMetricDescription(metricName: String, value: Double, explanation: String? = null): String {
        val explanationText = explanation?.let { ". $it" } ?: ""
        return "$metricName: ${String.format("%.2f", value)}$explanationText"
    }

    // MARK: - Modifier Extensions

    /**
     * Adds content description for accessibility.
     */
    fun Modifier.accessibilityDescription(description: String): Modifier {
        return this.semantics {
            contentDescription = description
        }
    }

    /**
     * Marks element as a heading for accessibility navigation.
     */
    fun Modifier.accessibilityHeading(): Modifier {
        return this.semantics {
            heading()
        }
    }

    /**
     * Adds state description for dynamic content.
     */
    fun Modifier.accessibilityState(state: String): Modifier {
        return this.semantics {
            stateDescription = state
        }
    }

    // MARK: - Screen-Specific Descriptions

    object Dashboard {
        fun portfolioSummary(totalValue: BigDecimal, dayPnL: BigDecimal, dayPnLPercent: BigDecimal): String {
            val valueText = formatCurrencyForAccessibility(totalValue)
            val pnlText = formatPnLForAccessibility(dayPnL, dayPnLPercent)
            return "Portfolio summary. Total value $valueText. Today's $pnlText"
        }

        fun quickActionButton(actionName: String): String {
            return "Quick action: $actionName. Double tap to activate"
        }
    }

    object Portfolio {
        fun holdingsList(count: Int): String {
            return "Holdings list with $count stocks"
        }

        fun sortButton(currentSort: String): String {
            return "Sort holdings. Currently sorted by $currentSort. Double tap to change"
        }

        fun addHoldingButton(): String {
            return "Add new holding. Double tap to add a stock to your portfolio"
        }
    }

    object Trade {
        fun tradePreview(
            symbol: String,
            side: String,
            quantity: Int,
            totalAmount: BigDecimal
        ): String {
            val action = if (side == "buy") "buying" else "selling"
            val amountText = formatCurrencyForAccessibility(totalAmount)
            return "Trade preview: $action $quantity shares of $symbol for $amountText"
        }

        fun executeButton(requires2FA: Boolean): String {
            return if (requires2FA) {
                "Execute trade. Requires 2-factor authentication"
            } else {
                "Execute trade"
            }
        }
    }

    object Analytics {
        fun riskMetricsSection(): String {
            return "Risk metrics section. Contains portfolio risk analysis"
        }

        fun taxSummary(stcg: BigDecimal, ltcg: BigDecimal): String {
            val stcgText = formatCurrencyForAccessibility(stcg)
            val ltcgText = formatCurrencyForAccessibility(ltcg)
            return "Tax summary. Short term capital gains: $stcgText. Long term capital gains: $ltcgText"
        }

        fun harvestOpportunity(symbol: String, savings: BigDecimal): String {
            val savingsText = formatCurrencyForAccessibility(savings)
            return "Tax loss harvesting opportunity. $symbol can save $savingsText in taxes"
        }
    }

    object Settings {
        fun brokerConnection(broker: String, isConnected: Boolean): String {
            val status = if (isConnected) "connected" else "not connected"
            return "$broker broker, $status"
        }

        fun securitySetting(setting: String, isEnabled: Boolean): String {
            val status = if (isEnabled) "enabled" else "disabled"
            return "$setting is $status"
        }

        fun themeToggle(isDarkMode: Boolean): String {
            val mode = if (isDarkMode) "dark mode" else "light mode"
            return "Theme: $mode. Double tap to toggle"
        }
    }

    object Auth {
        fun pinInput(filledDigits: Int, totalDigits: Int): String {
            return "$filledDigits of $totalDigits digits entered"
        }

        fun biometricPrompt(): String {
            return "Authenticate with biometrics. Use fingerprint or face recognition to continue"
        }

        fun loginButton(isLoading: Boolean): String {
            return if (isLoading) "Logging in, please wait" else "Login button"
        }
    }

    object Widget {
        fun portfolioWidget(value: BigDecimal, dayPnL: BigDecimal, dayPnLPercent: BigDecimal): String {
            val valueText = formatCurrencyForAccessibility(value)
            val pnlText = formatPnLForAccessibility(dayPnL, dayPnLPercent)
            return "Portfolio widget. Value: $valueText. Today: $pnlText. Tap to open app"
        }
    }
}

// MARK: - Extension Functions

/**
 * Extension to add accessible content description to any Modifier.
 */
fun Modifier.portfolioAccessibility(
    totalValue: BigDecimal,
    dayPnL: BigDecimal,
    dayPnLPercent: BigDecimal
): Modifier {
    return this.semantics {
        contentDescription = Accessibility.Dashboard.portfolioSummary(totalValue, dayPnL, dayPnLPercent)
    }
}

/**
 * Extension for holding card accessibility.
 */
fun Modifier.holdingAccessibility(
    symbol: String,
    name: String?,
    value: BigDecimal,
    changePercent: BigDecimal
): Modifier {
    return this.semantics {
        contentDescription = Accessibility.holdingCardDescription(symbol, name, value, changePercent)
    }
}
