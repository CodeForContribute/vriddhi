package com.tensorportfolio.widget

import android.content.Context
import android.content.Intent
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.doublePreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.glance.*
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.*
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.lazy.LazyColumn
import androidx.glance.appwidget.lazy.items
import androidx.glance.appwidget.provideContent
import androidx.glance.appwidget.state.updateAppWidgetState
import androidx.glance.layout.*
import androidx.glance.state.GlanceStateDefinition
import androidx.glance.state.PreferencesGlanceStateDefinition
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.tensorportfolio.presentation.MainActivity
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.text.NumberFormat
import java.util.*

// MARK: - Widget Data

object WidgetKeys {
    val PORTFOLIO_VALUE = doublePreferencesKey("portfolio_value")
    val DAY_PNL = doublePreferencesKey("day_pnl")
    val DAY_PNL_PERCENT = doublePreferencesKey("day_pnl_percent")
    val MARKET_REGIME = stringPreferencesKey("market_regime")
    val TOP_HOLDINGS = stringPreferencesKey("top_holdings")
    val LAST_UPDATED = stringPreferencesKey("last_updated")
}

@Serializable
data class WidgetHolding(
    val symbol: String,
    val value: Double,
    val changePercent: Double
)

enum class WidgetMarketRegime(
    val apiValue: String,
    val displayName: String,
    val colorValue: Long
) {
    BULL_LOW_VOL("bull_low_vol", "Bull - Low Vol", 0xFF22C55E),
    BULL_HIGH_VOL("bull_high_vol", "Bull - High Vol", 0xFFF59E0B),
    BEAR_LOW_VOL("bear_low_vol", "Bear - Low Vol", 0xFFEAB308),
    BEAR_HIGH_VOL("bear_high_vol", "Bear - High Vol", 0xFFF97316),
    CRISIS("crisis", "Crisis", 0xFFEF4444);

    companion object {
        fun fromApiValue(value: String): WidgetMarketRegime {
            return entries.find { it.apiValue == value } ?: BULL_LOW_VOL
        }
    }
}

// MARK: - Widget Receiver

class PortfolioWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = PortfolioWidget()
}

// MARK: - Widget Implementation

class PortfolioWidget : GlanceAppWidget() {

    override val stateDefinition: GlanceStateDefinition<*> = PreferencesGlanceStateDefinition

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        provideContent {
            PortfolioWidgetContent()
        }
    }
}

@Composable
private fun PortfolioWidgetContent() {
    val prefs = currentState<androidx.datastore.preferences.core.Preferences>()
    val size = LocalSize.current

    val portfolioValue = prefs[WidgetKeys.PORTFOLIO_VALUE] ?: 0.0
    val dayPnL = prefs[WidgetKeys.DAY_PNL] ?: 0.0
    val dayPnLPercent = prefs[WidgetKeys.DAY_PNL_PERCENT] ?: 0.0
    val regimeString = prefs[WidgetKeys.MARKET_REGIME] ?: "bull_low_vol"
    val holdingsJson = prefs[WidgetKeys.TOP_HOLDINGS] ?: "[]"
    val lastUpdated = prefs[WidgetKeys.LAST_UPDATED] ?: ""

    val regime = WidgetMarketRegime.fromApiValue(regimeString)
    val holdings = try {
        Json.decodeFromString<List<WidgetHolding>>(holdingsJson)
    } catch (e: Exception) {
        emptyList()
    }

    GlanceTheme {
        when {
            size.width >= 250.dp && size.height >= 250.dp -> {
                LargeWidget(portfolioValue, dayPnL, dayPnLPercent, regime, holdings, lastUpdated)
            }
            size.width >= 200.dp -> {
                MediumWidget(portfolioValue, dayPnL, dayPnLPercent, regime, holdings)
            }
            else -> {
                SmallWidget(portfolioValue, dayPnL, dayPnLPercent, regime)
            }
        }
    }
}

// MARK: - Small Widget

@Composable
private fun SmallWidget(
    portfolioValue: Double,
    dayPnL: Double,
    dayPnLPercent: Double,
    regime: WidgetMarketRegime
) {
    val pnlColor = if (dayPnL >= 0) ColorProvider(Color(0xFF22C55E)) else ColorProvider(Color(0xFFEF4444))

    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(GlanceTheme.colors.surface)
            .padding(12.dp)
            .clickable(actionRunCallback<OpenAppAction>())
    ) {
        Column(
            modifier = GlanceModifier.fillMaxSize(),
            verticalAlignment = Alignment.Vertical.Top
        ) {
            // Header
            Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                Image(
                    provider = ImageProvider(android.R.drawable.ic_menu_sort_by_size),
                    contentDescription = "Portfolio",
                    modifier = GlanceModifier.size(16.dp)
                )
                Spacer(modifier = GlanceModifier.width(4.dp))
                Text(
                    text = "Portfolio",
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurfaceVariant,
                        fontSize = 12.sp
                    )
                )
            }

            Spacer(modifier = GlanceModifier.height(8.dp))

            // Portfolio Value
            Text(
                text = formatIndianCurrency(portfolioValue),
                style = TextStyle(
                    color = GlanceTheme.colors.onSurface,
                    fontSize = 18.sp,
                    fontWeight = FontWeight.Bold
                )
            )

            Spacer(modifier = GlanceModifier.height(4.dp))

            // Day P&L
            Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                Text(
                    text = if (dayPnL >= 0) "▲" else "▼",
                    style = TextStyle(color = pnlColor, fontSize = 10.sp)
                )
                Spacer(modifier = GlanceModifier.width(4.dp))
                Text(
                    text = formatIndianCurrency(kotlin.math.abs(dayPnL)),
                    style = TextStyle(color = pnlColor, fontSize = 12.sp)
                )
                Spacer(modifier = GlanceModifier.width(4.dp))
                Text(
                    text = "(${String.format("%.2f", dayPnLPercent)}%)",
                    style = TextStyle(color = pnlColor, fontSize = 10.sp)
                )
            }

            Spacer(modifier = GlanceModifier.defaultWeight())

            // Market Regime
            Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                Box(
                    modifier = GlanceModifier
                        .size(8.dp)
                        .background(ColorProvider(Color(regime.colorValue)))
                        .cornerRadius(4.dp)
                ) {}
                Spacer(modifier = GlanceModifier.width(4.dp))
                Text(
                    text = regime.displayName,
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurfaceVariant,
                        fontSize = 10.sp
                    )
                )
            }
        }
    }
}

// MARK: - Medium Widget

@Composable
private fun MediumWidget(
    portfolioValue: Double,
    dayPnL: Double,
    dayPnLPercent: Double,
    regime: WidgetMarketRegime,
    holdings: List<WidgetHolding>
) {
    val pnlColor = if (dayPnL >= 0) ColorProvider(Color(0xFF22C55E)) else ColorProvider(Color(0xFFEF4444))

    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(GlanceTheme.colors.surface)
            .padding(12.dp)
            .clickable(actionRunCallback<OpenAppAction>())
    ) {
        Row(modifier = GlanceModifier.fillMaxSize()) {
            // Left - Portfolio Summary
            Column(
                modifier = GlanceModifier.defaultWeight(),
                verticalAlignment = Alignment.Vertical.Top
            ) {
                Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Image(
                        provider = ImageProvider(android.R.drawable.ic_menu_sort_by_size),
                        contentDescription = "Portfolio",
                        modifier = GlanceModifier.size(20.dp)
                    )
                    Spacer(modifier = GlanceModifier.width(8.dp))
                    Text(
                        text = "Tensor Portfolio",
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurface,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.Medium
                        )
                    )
                }

                Spacer(modifier = GlanceModifier.height(8.dp))

                Text(
                    text = formatIndianCurrency(portfolioValue),
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurface,
                        fontSize = 20.sp,
                        fontWeight = FontWeight.Bold
                    )
                )

                Spacer(modifier = GlanceModifier.height(4.dp))

                Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Text(
                        text = if (dayPnL >= 0) "▲" else "▼",
                        style = TextStyle(color = pnlColor, fontSize = 12.sp)
                    )
                    Spacer(modifier = GlanceModifier.width(4.dp))
                    Text(
                        text = "${formatIndianCurrency(kotlin.math.abs(dayPnL))} (${String.format("%.2f", dayPnLPercent)}%)",
                        style = TextStyle(color = pnlColor, fontSize = 12.sp)
                    )
                }

                Spacer(modifier = GlanceModifier.defaultWeight())

                Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Box(
                        modifier = GlanceModifier
                            .size(8.dp)
                            .background(ColorProvider(Color(regime.colorValue)))
                            .cornerRadius(4.dp)
                    ) {}
                    Spacer(modifier = GlanceModifier.width(4.dp))
                    Text(
                        text = regime.displayName,
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurfaceVariant,
                            fontSize = 10.sp
                        )
                    )
                }
            }

            Spacer(modifier = GlanceModifier.width(12.dp))

            // Right - Top Holdings
            Column(
                modifier = GlanceModifier.defaultWeight(),
                verticalAlignment = Alignment.Vertical.Top
            ) {
                Text(
                    text = "Top Holdings",
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurfaceVariant,
                        fontSize = 11.sp
                    )
                )

                Spacer(modifier = GlanceModifier.height(8.dp))

                holdings.take(3).forEach { holding ->
                    val holdingPnlColor = if (holding.changePercent >= 0)
                        ColorProvider(Color(0xFF22C55E)) else ColorProvider(Color(0xFFEF4444))

                    Row(
                        modifier = GlanceModifier.fillMaxWidth().padding(vertical = 2.dp),
                        horizontalAlignment = Alignment.Horizontal.Start
                    ) {
                        Text(
                            text = holding.symbol,
                            style = TextStyle(
                                color = GlanceTheme.colors.onSurface,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium
                            ),
                            modifier = GlanceModifier.defaultWeight()
                        )
                        Text(
                            text = "${if (holding.changePercent >= 0) "+" else ""}${String.format("%.1f", holding.changePercent)}%",
                            style = TextStyle(color = holdingPnlColor, fontSize = 11.sp)
                        )
                    }
                }
            }
        }
    }
}

// MARK: - Large Widget

@Composable
private fun LargeWidget(
    portfolioValue: Double,
    dayPnL: Double,
    dayPnLPercent: Double,
    regime: WidgetMarketRegime,
    holdings: List<WidgetHolding>,
    lastUpdated: String
) {
    val pnlColor = if (dayPnL >= 0) ColorProvider(Color(0xFF22C55E)) else ColorProvider(Color(0xFFEF4444))

    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(GlanceTheme.colors.surface)
            .padding(16.dp)
            .clickable(actionRunCallback<OpenAppAction>())
    ) {
        Column(modifier = GlanceModifier.fillMaxSize()) {
            // Header
            Row(
                modifier = GlanceModifier.fillMaxWidth(),
                horizontalAlignment = Alignment.Horizontal.Start,
                verticalAlignment = Alignment.Vertical.CenterVertically
            ) {
                Image(
                    provider = ImageProvider(android.R.drawable.ic_menu_sort_by_size),
                    contentDescription = "Portfolio",
                    modifier = GlanceModifier.size(24.dp)
                )
                Spacer(modifier = GlanceModifier.width(8.dp))
                Text(
                    text = "Tensor Portfolio",
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurface,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold
                    )
                )
                Spacer(modifier = GlanceModifier.defaultWeight())
                Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                    Box(
                        modifier = GlanceModifier
                            .size(10.dp)
                            .background(ColorProvider(Color(regime.colorValue)))
                            .cornerRadius(5.dp)
                    ) {}
                    Spacer(modifier = GlanceModifier.width(4.dp))
                    Text(
                        text = regime.displayName,
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurfaceVariant,
                            fontSize = 12.sp
                        )
                    )
                }
            }

            Spacer(modifier = GlanceModifier.height(12.dp))

            // Portfolio Summary
            Row(
                modifier = GlanceModifier.fillMaxWidth(),
                horizontalAlignment = Alignment.Horizontal.Start
            ) {
                Column(modifier = GlanceModifier.defaultWeight()) {
                    Text(
                        text = "Total Value",
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurfaceVariant,
                            fontSize = 12.sp
                        )
                    )
                    Text(
                        text = formatIndianCurrency(portfolioValue),
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurface,
                            fontSize = 24.sp,
                            fontWeight = FontWeight.Bold
                        )
                    )
                }

                Column(horizontalAlignment = Alignment.Horizontal.End) {
                    Text(
                        text = "Today's P&L",
                        style = TextStyle(
                            color = GlanceTheme.colors.onSurfaceVariant,
                            fontSize = 12.sp
                        )
                    )
                    Row(verticalAlignment = Alignment.Vertical.CenterVertically) {
                        Text(
                            text = if (dayPnL >= 0) "▲" else "▼",
                            style = TextStyle(color = pnlColor, fontSize = 14.sp)
                        )
                        Text(
                            text = formatIndianCurrency(kotlin.math.abs(dayPnL)),
                            style = TextStyle(
                                color = pnlColor,
                                fontSize = 18.sp,
                                fontWeight = FontWeight.Bold
                            )
                        )
                    }
                    Text(
                        text = "(${String.format("%.2f", dayPnLPercent)}%)",
                        style = TextStyle(color = pnlColor, fontSize = 12.sp)
                    )
                }
            }

            Spacer(modifier = GlanceModifier.height(12.dp))

            // Holdings Header
            Text(
                text = "Top Holdings",
                style = TextStyle(
                    color = GlanceTheme.colors.onSurface,
                    fontSize = 14.sp,
                    fontWeight = FontWeight.Medium
                )
            )

            Spacer(modifier = GlanceModifier.height(8.dp))

            // Holdings List
            Column(modifier = GlanceModifier.defaultWeight()) {
                holdings.forEach { holding ->
                    val holdingPnlColor = if (holding.changePercent >= 0)
                        ColorProvider(Color(0xFF22C55E)) else ColorProvider(Color(0xFFEF4444))

                    Row(
                        modifier = GlanceModifier.fillMaxWidth().padding(vertical = 4.dp),
                        verticalAlignment = Alignment.Vertical.CenterVertically
                    ) {
                        Column(modifier = GlanceModifier.defaultWeight()) {
                            Text(
                                text = holding.symbol,
                                style = TextStyle(
                                    color = GlanceTheme.colors.onSurface,
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Medium
                                )
                            )
                            Text(
                                text = formatIndianCurrency(holding.value),
                                style = TextStyle(
                                    color = GlanceTheme.colors.onSurfaceVariant,
                                    fontSize = 12.sp
                                )
                            )
                        }
                        Text(
                            text = "${if (holding.changePercent >= 0) "+" else ""}${String.format("%.2f", holding.changePercent)}%",
                            style = TextStyle(
                                color = holdingPnlColor,
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Medium
                            )
                        )
                    }
                }
            }

            // Last Updated
            if (lastUpdated.isNotEmpty()) {
                Text(
                    text = "Updated $lastUpdated",
                    style = TextStyle(
                        color = GlanceTheme.colors.onSurfaceVariant,
                        fontSize = 10.sp
                    )
                )
            }
        }
    }
}

// MARK: - Helper Functions

private fun formatIndianCurrency(amount: Double): String {
    return when {
        kotlin.math.abs(amount) >= 10000000 -> "₹${String.format("%.2f", amount / 10000000)} Cr"
        kotlin.math.abs(amount) >= 100000 -> "₹${String.format("%.2f", amount / 100000)} L"
        else -> {
            val formatter = NumberFormat.getCurrencyInstance(Locale("en", "IN"))
            formatter.maximumFractionDigits = 0
            formatter.format(amount)
        }
    }
}

// MARK: - Actions

class OpenAppAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters
    ) {
        val intent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        context.startActivity(intent)
    }
}

class RefreshWidgetAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters
    ) {
        // Trigger widget refresh
        PortfolioWidget().update(context, glanceId)
    }
}

// MARK: - Widget Update Helper

object PortfolioWidgetUpdater {
    suspend fun updateWidget(
        context: Context,
        portfolioValue: Double,
        dayPnL: Double,
        dayPnLPercent: Double,
        marketRegime: String,
        topHoldings: List<WidgetHolding>
    ) {
        val glanceIds = GlanceAppWidgetManager(context).getGlanceIds(PortfolioWidget::class.java)

        glanceIds.forEach { glanceId ->
            updateAppWidgetState(context, PreferencesGlanceStateDefinition, glanceId) { prefs ->
                prefs.toMutablePreferences().apply {
                    this[WidgetKeys.PORTFOLIO_VALUE] = portfolioValue
                    this[WidgetKeys.DAY_PNL] = dayPnL
                    this[WidgetKeys.DAY_PNL_PERCENT] = dayPnLPercent
                    this[WidgetKeys.MARKET_REGIME] = marketRegime
                    this[WidgetKeys.TOP_HOLDINGS] = Json.encodeToString(
                        kotlinx.serialization.builtins.ListSerializer(WidgetHolding.serializer()),
                        topHoldings
                    )
                    this[WidgetKeys.LAST_UPDATED] = java.text.SimpleDateFormat(
                        "HH:mm",
                        Locale.getDefault()
                    ).format(java.util.Date())
                }
            }
            PortfolioWidget().update(context, glanceId)
        }
    }
}
