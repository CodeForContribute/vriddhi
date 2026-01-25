package com.tensorportfolio.widget

import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.*
import androidx.glance.action.actionStartActivity
import androidx.glance.action.clickable
import androidx.glance.appwidget.*
import androidx.glance.appwidget.lazy.LazyColumn
import androidx.glance.appwidget.lazy.items
import androidx.glance.layout.*
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.tensorportfolio.presentation.MainActivity
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Locale

/**
 * Portfolio summary widget for the home screen.
 *
 * Displays:
 * - Total portfolio value
 * - Day change (absolute and percentage)
 * - Top 3 holdings with their performance
 */
class PortfolioWidget : GlanceAppWidget() {

    override val sizeMode = SizeMode.Responsive(
        setOf(
            DpSize(110.dp, 110.dp),  // Small
            DpSize(180.dp, 110.dp),  // Medium
            DpSize(250.dp, 180.dp),  // Large
            DpSize(320.dp, 180.dp)   // Extra Large
        )
    )

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        // Load data from repository or shared preferences
        val widgetData = PortfolioWidgetDataProvider.loadWidgetData(context)

        provideContent {
            PortfolioWidgetContent(
                data = widgetData,
                size = LocalSize.current
            )
        }
    }
}

@Composable
private fun PortfolioWidgetContent(
    data: PortfolioWidgetData,
    size: DpSize
) {
    val isSmall = size.width < 180.dp
    val isMedium = size.width < 250.dp

    GlanceTheme {
        Box(
            modifier = GlanceModifier
                .fillMaxSize()
                .cornerRadius(16.dp)
                .background(WidgetColors.Background)
                .clickable(actionStartActivity<MainActivity>())
                .padding(if (isSmall) 12.dp else 16.dp)
        ) {
            Column(
                modifier = GlanceModifier.fillMaxSize(),
                verticalAlignment = Alignment.Top
            ) {
                // Header
                WidgetHeader(isSmall = isSmall)

                Spacer(modifier = GlanceModifier.height(if (isSmall) 8.dp else 12.dp))

                // Portfolio Value
                PortfolioValueSection(
                    totalValue = data.totalValue,
                    dayChange = data.dayChange,
                    dayChangePercent = data.dayChangePercent,
                    isSmall = isSmall
                )

                // Show holdings only on larger widgets
                if (!isSmall && !isMedium && data.topHoldings.isNotEmpty()) {
                    Spacer(modifier = GlanceModifier.height(12.dp))
                    TopHoldingsSection(holdings = data.topHoldings.take(3))
                }

                // Last updated
                if (!isSmall) {
                    Spacer(modifier = GlanceModifier.defaultWeight())
                    Text(
                        text = "Updated ${data.lastUpdated}",
                        style = TextStyle(
                            color = ColorProvider(WidgetColors.TextSecondary),
                            fontSize = 10.sp
                        )
                    )
                }
            }
        }
    }
}

@Composable
private fun WidgetHeader(isSmall: Boolean) {
    Row(
        modifier = GlanceModifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        // Logo/Icon placeholder
        Box(
            modifier = GlanceModifier
                .size(if (isSmall) 20.dp else 24.dp)
                .cornerRadius(6.dp)
                .background(WidgetColors.Primary)
        ) {}

        Spacer(modifier = GlanceModifier.width(8.dp))

        Text(
            text = if (isSmall) "Portfolio" else "Tensor Portfolio",
            style = TextStyle(
                color = ColorProvider(WidgetColors.TextPrimary),
                fontSize = if (isSmall) 12.sp else 14.sp,
                fontWeight = FontWeight.Bold
            )
        )
    }
}

@Composable
private fun PortfolioValueSection(
    totalValue: BigDecimal,
    dayChange: BigDecimal,
    dayChangePercent: BigDecimal,
    isSmall: Boolean
) {
    val isPositive = dayChange >= BigDecimal.ZERO
    val changeColor = if (isPositive) WidgetColors.Positive else WidgetColors.Negative
    val changeSign = if (isPositive) "+" else ""

    Column {
        // Total Value
        Text(
            text = formatIndianCurrency(totalValue),
            style = TextStyle(
                color = ColorProvider(WidgetColors.TextPrimary),
                fontSize = if (isSmall) 18.sp else 24.sp,
                fontWeight = FontWeight.Bold
            )
        )

        Spacer(modifier = GlanceModifier.height(4.dp))

        // Day Change
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = "$changeSign${formatIndianCurrency(dayChange)}",
                style = TextStyle(
                    color = ColorProvider(changeColor),
                    fontSize = if (isSmall) 12.sp else 14.sp,
                    fontWeight = FontWeight.Medium
                )
            )

            if (!isSmall) {
                Spacer(modifier = GlanceModifier.width(6.dp))

                Box(
                    modifier = GlanceModifier
                        .cornerRadius(4.dp)
                        .background(changeColor.copy(alpha = 0.15f))
                        .padding(horizontal = 6.dp, vertical = 2.dp)
                ) {
                    Text(
                        text = "$changeSign${dayChangePercent.setScale(2, BigDecimal.ROUND_HALF_UP)}%",
                        style = TextStyle(
                            color = ColorProvider(changeColor),
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Medium
                        )
                    )
                }
            }
        }
    }
}

@Composable
private fun TopHoldingsSection(holdings: List<HoldingWidgetData>) {
    Column(
        modifier = GlanceModifier.fillMaxWidth()
    ) {
        Text(
            text = "Top Holdings",
            style = TextStyle(
                color = ColorProvider(WidgetColors.TextSecondary),
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium
            )
        )

        Spacer(modifier = GlanceModifier.height(8.dp))

        holdings.forEach { holding ->
            HoldingRow(holding = holding)
            Spacer(modifier = GlanceModifier.height(6.dp))
        }
    }
}

@Composable
private fun HoldingRow(holding: HoldingWidgetData) {
    val isPositive = holding.changePercent >= BigDecimal.ZERO
    val changeColor = if (isPositive) WidgetColors.Positive else WidgetColors.Negative
    val changeSign = if (isPositive) "+" else ""

    Row(
        modifier = GlanceModifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        // Symbol
        Text(
            text = holding.symbol,
            style = TextStyle(
                color = ColorProvider(WidgetColors.TextPrimary),
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium
            ),
            modifier = GlanceModifier.defaultWeight()
        )

        // Change
        Text(
            text = "$changeSign${holding.changePercent.setScale(1, BigDecimal.ROUND_HALF_UP)}%",
            style = TextStyle(
                color = ColorProvider(changeColor),
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium
            )
        )
    }
}

/**
 * Format amount in Indian currency format (₹1,23,456.78)
 */
private fun formatIndianCurrency(amount: BigDecimal): String {
    val formatter = NumberFormat.getCurrencyInstance(Locale("en", "IN"))
    return formatter.format(amount)
}

/**
 * Widget color scheme
 */
object WidgetColors {
    val Background = Color(0xFF1A1A2E)
    val Primary = Color(0xFF7C3AED)
    val TextPrimary = Color.White
    val TextSecondary = Color(0xFFB0B0B0)
    val Positive = Color(0xFF22C55E)
    val Negative = Color(0xFFEF4444)
}

/**
 * Data class for widget content
 */
data class PortfolioWidgetData(
    val totalValue: BigDecimal = BigDecimal.ZERO,
    val dayChange: BigDecimal = BigDecimal.ZERO,
    val dayChangePercent: BigDecimal = BigDecimal.ZERO,
    val topHoldings: List<HoldingWidgetData> = emptyList(),
    val lastUpdated: String = "Just now"
)

data class HoldingWidgetData(
    val symbol: String,
    val value: BigDecimal,
    val changePercent: BigDecimal
)
