package com.tensorportfolio.presentation.screens.analytics

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RiskAnalyticsScreen(
    viewModel: RiskAnalyticsViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.loadAnalytics()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Risk Analytics") }
            )
        }
    ) { padding ->
        if (uiState.isLoading) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Risk Metrics Section
                item {
                    RiskMetricsSection(metrics = uiState.riskMetrics)
                }

                // Factor Exposures Section
                item {
                    FactorExposuresSection(exposures = uiState.factorExposures)
                }

                // Stress Test Section
                item {
                    StressTestSection(results = uiState.stressTestResults)
                }

                // Risk Distribution Section
                item {
                    RiskDistributionSection(distribution = uiState.riskDistribution)
                }
            }
        }
    }
}

@Composable
fun RiskMetricsSection(metrics: RiskMetrics?) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Risk Metrics",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (metrics != null) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    RiskMetricCard(
                        title = "Value at Risk (95%)",
                        value = String.format("%.2f%%", metrics.var95 * 100),
                        subtitle = "Daily VaR",
                        color = Color(0xFFFF9800),
                        icon = Icons.Default.Warning,
                        modifier = Modifier.weight(1f)
                    )
                    RiskMetricCard(
                        title = "CVaR (95%)",
                        value = String.format("%.2f%%", metrics.cvar95 * 100),
                        subtitle = "Expected Shortfall",
                        color = Color(0xFFF44336),
                        icon = Icons.Default.BarChart,
                        modifier = Modifier.weight(1f)
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    RiskMetricCard(
                        title = "Volatility",
                        value = String.format("%.2f%%", metrics.volatility * 100),
                        subtitle = "Annualized",
                        color = Color(0xFF9C27B0),
                        icon = Icons.Default.ShowChart,
                        modifier = Modifier.weight(1f)
                    )
                    RiskMetricCard(
                        title = "Beta",
                        value = String.format("%.2f", metrics.beta),
                        subtitle = "vs NIFTY 50",
                        color = MaterialTheme.colorScheme.primary,
                        icon = Icons.Default.TrendingUp,
                        modifier = Modifier.weight(1f)
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    RiskMetricCard(
                        title = "Sharpe Ratio",
                        value = String.format("%.2f", metrics.sharpeRatio),
                        subtitle = "Risk-adjusted",
                        color = Color(0xFF4CAF50),
                        icon = Icons.Default.TrendingUp,
                        modifier = Modifier.weight(1f)
                    )
                    RiskMetricCard(
                        title = "Max Drawdown",
                        value = String.format("%.2f%%", metrics.maxDrawdown * 100),
                        subtitle = "Historical",
                        color = Color(0xFFF44336),
                        icon = Icons.Default.TrendingDown,
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        } else {
            Text(
                text = "No risk data available",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun RiskMetricCard(
    title: String,
    value: String,
    subtitle: String,
    color: Color,
    icon: ImageVector,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(color.copy(alpha = 0.1f))
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = color,
                modifier = Modifier.size(14.dp)
            )
            Text(
                text = title,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Text(
            text = value,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            color = color
        )

        Text(
            text = subtitle,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
fun FactorExposuresSection(exposures: List<FactorExposure>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Factor Exposures",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (exposures.isEmpty()) {
            Text(
                text = "No factor data available",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    exposures.forEach { exposure ->
                        FactorExposureRow(exposure = exposure)
                    }
                }
            }
        }
    }
}

@Composable
fun FactorExposureRow(exposure: FactorExposure) {
    val barColor = if (exposure.value >= 0) Color(0xFF4CAF50) else Color(0xFFF44336)
    val normalizedValue = exposure.value.coerceIn(-1.0, 1.0)

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = exposure.factor,
                style = MaterialTheme.typography.bodyMedium
            )
            Text(
                text = String.format("%.2f", exposure.value),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium,
                color = barColor
            )
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .clip(RoundedCornerShape(4.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant)
        ) {
            // Center line
            Box(
                modifier = Modifier
                    .align(Alignment.Center)
                    .width(2.dp)
                    .height(12.dp)
                    .background(MaterialTheme.colorScheme.outline)
            )

            // Value bar
            val barWidth = (kotlin.math.abs(normalizedValue) / 2).toFloat()
            val barOffset = if (normalizedValue >= 0) 0.5f else 0.5f - barWidth

            Box(
                modifier = Modifier
                    .fillMaxWidth(barWidth)
                    .fillMaxHeight()
                    .offset(x = (barOffset * 300).dp)
                    .clip(RoundedCornerShape(4.dp))
                    .background(barColor)
            )
        }
    }
}

@Composable
fun StressTestSection(results: List<StressTestResult>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Stress Test Scenarios",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (results.isEmpty()) {
            Text(
                text = "No stress test data available",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column {
                    // Header
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MaterialTheme.colorScheme.surfaceVariant)
                            .padding(horizontal = 12.dp, vertical = 8.dp)
                    ) {
                        Text(
                            text = "Scenario",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.weight(1f)
                        )
                        Text(
                            text = "Impact",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.width(70.dp)
                        )
                        Text(
                            text = "P&L",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.width(90.dp)
                        )
                    }

                    results.forEach { result ->
                        StressTestRow(result = result)
                        HorizontalDivider()
                    }
                }
            }
        }
    }
}

@Composable
fun StressTestRow(result: StressTestResult) {
    val impactColor = when (result.severity) {
        StressSeverity.LOW -> Color(0xFF4CAF50)
        StressSeverity.MEDIUM -> Color(0xFFFF9800)
        StressSeverity.HIGH -> Color(0xFFF44336)
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = result.scenario,
                style = MaterialTheme.typography.bodyMedium
            )
            Text(
                text = result.description,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Text(
            text = String.format("%.1f%%", result.impact * 100),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
            color = impactColor,
            modifier = Modifier.width(70.dp)
        )

        Text(
            text = result.estimatedPnL.formatIndianCurrency(compact = true),
            style = MaterialTheme.typography.bodyMedium,
            color = if (result.estimatedPnL >= BigDecimal.ZERO) Color(0xFF4CAF50) else Color(0xFFF44336),
            modifier = Modifier.width(90.dp)
        )
    }
}

@Composable
fun RiskDistributionSection(distribution: List<RiskBucket>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Risk Distribution",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (distribution.isEmpty()) {
            Text(
                text = "No distribution data available",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    distribution.forEach { bucket ->
                        RiskBucketRow(bucket = bucket)
                    }
                }
            }
        }
    }
}

@Composable
fun RiskBucketRow(bucket: RiskBucket) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = bucket.label,
                style = MaterialTheme.typography.bodyMedium
            )
            Text(
                text = String.format("%.1f%%", bucket.percentage * 100),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium
            )
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(8.dp)
                .clip(RoundedCornerShape(4.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(bucket.percentage.toFloat())
                    .fillMaxHeight()
                    .clip(RoundedCornerShape(4.dp))
                    .background(bucket.color)
            )
        }
    }
}
