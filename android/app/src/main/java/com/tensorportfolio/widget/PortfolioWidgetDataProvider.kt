package com.tensorportfolio.widget

import android.content.Context
import android.content.SharedPreferences
import java.math.BigDecimal
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Provides data for the portfolio widget.
 *
 * Data is stored in SharedPreferences for quick access by the widget.
 * The main app updates this data periodically or when portfolio changes.
 */
object PortfolioWidgetDataProvider {

    private const val PREFS_NAME = "tensor_widget_prefs"
    private const val KEY_TOTAL_VALUE = "total_value"
    private const val KEY_DAY_CHANGE = "day_change"
    private const val KEY_DAY_CHANGE_PERCENT = "day_change_percent"
    private const val KEY_LAST_UPDATED = "last_updated"
    private const val KEY_HOLDINGS_COUNT = "holdings_count"
    private const val KEY_HOLDING_PREFIX = "holding_"

    /**
     * Load widget data from SharedPreferences
     */
    fun loadWidgetData(context: Context): PortfolioWidgetData {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

        val totalValue = prefs.getString(KEY_TOTAL_VALUE, "0")?.toBigDecimalOrNull() ?: BigDecimal.ZERO
        val dayChange = prefs.getString(KEY_DAY_CHANGE, "0")?.toBigDecimalOrNull() ?: BigDecimal.ZERO
        val dayChangePercent = prefs.getString(KEY_DAY_CHANGE_PERCENT, "0")?.toBigDecimalOrNull() ?: BigDecimal.ZERO
        val lastUpdated = prefs.getString(KEY_LAST_UPDATED, "Not updated") ?: "Not updated"

        // Load top holdings
        val holdingsCount = prefs.getInt(KEY_HOLDINGS_COUNT, 0)
        val holdings = mutableListOf<HoldingWidgetData>()

        for (i in 0 until minOf(holdingsCount, 5)) {
            val symbol = prefs.getString("${KEY_HOLDING_PREFIX}${i}_symbol", null) ?: continue
            val value = prefs.getString("${KEY_HOLDING_PREFIX}${i}_value", "0")?.toBigDecimalOrNull() ?: BigDecimal.ZERO
            val changePercent = prefs.getString("${KEY_HOLDING_PREFIX}${i}_change", "0")?.toBigDecimalOrNull() ?: BigDecimal.ZERO

            holdings.add(HoldingWidgetData(symbol, value, changePercent))
        }

        return PortfolioWidgetData(
            totalValue = totalValue,
            dayChange = dayChange,
            dayChangePercent = dayChangePercent,
            topHoldings = holdings,
            lastUpdated = lastUpdated
        )
    }

    /**
     * Save widget data to SharedPreferences.
     * Call this from the main app when portfolio data changes.
     */
    fun saveWidgetData(context: Context, data: PortfolioWidgetData) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

        prefs.edit().apply {
            putString(KEY_TOTAL_VALUE, data.totalValue.toPlainString())
            putString(KEY_DAY_CHANGE, data.dayChange.toPlainString())
            putString(KEY_DAY_CHANGE_PERCENT, data.dayChangePercent.toPlainString())
            putString(KEY_LAST_UPDATED, formatLastUpdated())
            putInt(KEY_HOLDINGS_COUNT, data.topHoldings.size)

            // Save top holdings
            data.topHoldings.forEachIndexed { index, holding ->
                putString("${KEY_HOLDING_PREFIX}${index}_symbol", holding.symbol)
                putString("${KEY_HOLDING_PREFIX}${index}_value", holding.value.toPlainString())
                putString("${KEY_HOLDING_PREFIX}${index}_change", holding.changePercent.toPlainString())
            }

            apply()
        }
    }

    /**
     * Update just the portfolio value (for quick updates)
     */
    fun updatePortfolioValue(
        context: Context,
        totalValue: BigDecimal,
        dayChange: BigDecimal,
        dayChangePercent: BigDecimal
    ) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

        prefs.edit().apply {
            putString(KEY_TOTAL_VALUE, totalValue.toPlainString())
            putString(KEY_DAY_CHANGE, dayChange.toPlainString())
            putString(KEY_DAY_CHANGE_PERCENT, dayChangePercent.toPlainString())
            putString(KEY_LAST_UPDATED, formatLastUpdated())
            apply()
        }
    }

    /**
     * Update top holdings
     */
    fun updateTopHoldings(context: Context, holdings: List<HoldingWidgetData>) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

        prefs.edit().apply {
            putInt(KEY_HOLDINGS_COUNT, holdings.size)

            holdings.forEachIndexed { index, holding ->
                putString("${KEY_HOLDING_PREFIX}${index}_symbol", holding.symbol)
                putString("${KEY_HOLDING_PREFIX}${index}_value", holding.value.toPlainString())
                putString("${KEY_HOLDING_PREFIX}${index}_change", holding.changePercent.toPlainString())
            }

            putString(KEY_LAST_UPDATED, formatLastUpdated())
            apply()
        }
    }

    /**
     * Clear all widget data (e.g., on logout)
     */
    fun clearWidgetData(context: Context) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        prefs.edit().clear().apply()
    }

    /**
     * Check if widget has data
     */
    fun hasData(context: Context): Boolean {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return prefs.contains(KEY_TOTAL_VALUE)
    }

    /**
     * Format the last updated timestamp
     */
    private fun formatLastUpdated(): String {
        val now = Date()
        val formatter = SimpleDateFormat("h:mm a", Locale.getDefault())
        return formatter.format(now)
    }
}
