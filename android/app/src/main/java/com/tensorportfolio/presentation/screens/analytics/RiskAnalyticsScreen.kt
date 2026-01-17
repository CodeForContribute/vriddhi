package com.tensorportfolio.presentation.screens.analytics

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.presentation.components.common.HorizontalDivider
import com.tensorportfolio.presentation.components.common.SectionHeader
import com.tensorportfolio.presentation.components.common.ShimmerBox
import com.tensorportfolio.presentation.components.charts.RiskGauge
import com.tensorportfolio.presentation.components.charts.FactorExposureBar
import com.tensorportfolio.presentation.theme.TensorGradients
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
                title = {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(32.dp)
                                .clip(CircleShape)
                                .background(
                                    Brush.linearGradient(
                                        colors = listOf(
                                            Color(0xFFF97316),
                                            Color(0xFFEF4444)
                                        )
                                    )
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                Icons.Outlined.Shield,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                                tint = Color.White
                            )
                        }
                        Text(
                            text = "Risk Analytics",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Color.Transparent
                )
            )
        }
    ) { padding ->
        if (uiState.isLoading) {
            RiskAnalyticsLoadingState(modifier = Modifier.padding(padding))
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                // Risk Score Hero Card with Gauge
                item {
                    RiskScoreHeroCard(
                        riskScore = uiState.riskMetrics?.riskScore ?: 0f,
                        volatility = uiState.riskMetrics?.volatility ?: 0.0,
                        beta = uiState.riskMetrics?.beta ?: 0.0
                    )
                }

                // Risk Metrics Grid
                item {
                    PremiumRiskMetricsSection(metrics = uiState.riskMetrics)
                }

                // Factor Exposures Section
                item {
                    PremiumFactorExposuresSection(exposures = uiState.factorExposures)
                }

                // Stress Test Section
                item {
                    PremiumStressTestSection(results = uiState.stressTestResults)
                }

                // Risk Distribution Section
                item {
                    PremiumRiskDistributionSection(distribution = uiState.riskDistribution)
                }

                // Bottom spacing
                item {
                    Spacer(modifier = Modifier.height(16.dp))
                }
            }
        }
    }
}

@Composable
fun RiskAnalyticsLoadingState(modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Hero shimmer
        ShimmerBox(
            modifier = Modifier
                .fillMaxWidth()
                .height(220.dp),
            shape = RoundedCornerShape(24.dp)
        )

        // Metrics shimmer
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            repeat(2) {
                ShimmerBox(
                    modifier = Modifier
                        .weight(1f)
                        .height(100.dp),
                    shape = RoundedCornerShape(16.dp)
                )
            }
        }

        // Factor shimmer
        ShimmerBox(
            modifier = Modifier
                .fillMaxWidth()
                .height(200.dp),
            shape = RoundedCornerShape(16.dp)
        )
    }
}

@Composable
fun RiskScoreHeroCard(
    riskScore: Float,
    volatility: Double,
    beta: Double
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(
            containerColor = Color.Transparent
        )
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    Brush.linearGradient(
                        colors = listOf(
                            Color(0xFF1F2937),
                            Color(0xFF374151),
                            Color(0xFF4B5563)
                        )
                    )
                )
        ) {
            // Decorative elements
            Box(
                modifier = Modifier
                    .size(150.dp)
                    .offset(x = (-50).dp, y = (-30).dp)
                    .clip(CircleShape)
                    .background(Color(0xFFF97316).copy(alpha = 0.1f))
            )
            Box(
                modifier = Modifier
                    .size(100.dp)
                    .align(Alignment.TopEnd)
                    .offset(x = 30.dp, y = (-20).dp)
                    .clip(CircleShape)
                    .background(Color(0xFFEF4444).copy(alpha = 0.1f))
            )

            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                // Risk Gauge
                RiskGauge(
                    value = riskScore,
                    modifier = Modifier,
                    size = 180.dp,
                    label = "Portfolio Risk"
                )

                Spacer(modifier = Modifier.height(8.dp))

                // Quick Stats Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceEvenly
                ) {
                    QuickStatChip(
                        icon = Icons.Outlined.ShowChart,
                        label = "Volatility",
                        value = String.format("%.1f%%", volatility * 100),
                        color = Color(0xFF818CF8)
                    )
                    QuickStatChip(
                        icon = Icons.Outlined.Speed,
                        label = "Beta",
                        value = String.format("%.2f", beta),
                        color = Color(0xFFFBBF24)
                    )
                }
            }
        }
    }
}

@Composable
fun QuickStatChip(
    icon: ImageVector,
    label: String,
    value: String,
    color: Color
) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(12.dp))
            .background(Color.White.copy(alpha = 0.1f))
            .padding(horizontal = 16.dp, vertical = 10.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            icon,
            contentDescription = null,
            modifier = Modifier.size(18.dp),
            tint = color
        )
        Column {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = Color.White.copy(alpha = 0.7f)
            )
            Text(
                text = value,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
        }
    }
}

@Composable
fun PremiumRiskMetricsSection(metrics: RiskMetrics?) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Key Metrics",
            icon = Icons.Outlined.Analytics
        )

        if (metrics != null) {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    PremiumRiskMetricCard(
                        title = "VaR (95%)",
                        value = String.format("%.2f%%", metrics.var95 * 100),
                        subtitle = "Daily Value at Risk",
                        icon = Icons.Outlined.Warning,
                        color = Color(0xFFF59E0B),
                        modifier = Modifier.weight(1f)
                    )
                    PremiumRiskMetricCard(
                        title = "CVaR (95%)",
                        value = String.format("%.2f%%", metrics.cvar95 * 100),
                        subtitle = "Expected Shortfall",
                        icon = Icons.Outlined.BarChart,
                        color = Color(0xFFEF4444),
                        modifier = Modifier.weight(1f)
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    PremiumRiskMetricCard(
                        title = "Sharpe Ratio",
                        value = String.format("%.2f", metrics.sharpeRatio),
                        subtitle = "Risk-adjusted Return",
                        icon = Icons.Outlined.TrendingUp,
                        color = Color(0xFF22C55E),
                        modifier = Modifier.weight(1f)
                    )
                    PremiumRiskMetricCard(
                        title = "Max Drawdown",
                        value = String.format("%.2f%%", metrics.maxDrawdown * 100),
                        subtitle = "Historical Peak Drop",
                        icon = Icons.Outlined.TrendingDown,
                        color = Color(0xFFEF4444),
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        } else {
            EmptyMetricsCard()
        }
    }
}

@Composable
fun PremiumRiskMetricCard(
    title: String,
    value: String,
    subtitle: String,
    icon: ImageVector,
    color: Color,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = color.copy(alpha = 0.08f)
        ),
        border = BorderStroke(1.dp, color.copy(alpha = 0.2f))
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(color.copy(alpha = 0.2f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        icon,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                        tint = color
                    )
                }
                Text(
                    text = title,
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Text(
                text = value,
                style = MaterialTheme.typography.headlineSmall,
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
}

@Composable
fun EmptyMetricsCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(20.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                Icons.Outlined.Info,
                contentDescription = null,
                modifier = Modifier.size(24.dp),
                tint = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = "Risk metrics will be calculated once you have portfolio data",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun PremiumFactorExposuresSection(exposures: List<FactorExposure>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Factor Exposures",
            icon = Icons.Outlined.Category
        )

        if (exposures.isEmpty()) {
            EmptyMetricsCard()
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    exposures.forEach { exposure ->
                        FactorExposureBar(
                            factor = exposure.factor,
                            value = exposure.value.toFloat()
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun PremiumStressTestSection(results: List<StressTestResult>) {
    var expandedScenario by remember { mutableStateOf<String?>(null) }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Stress Scenarios",
            icon = Icons.Outlined.Science
        )

        if (results.isEmpty()) {
            EmptyMetricsCard()
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                results.forEach { result ->
                    PremiumStressTestCard(
                        result = result,
                        isExpanded = expandedScenario == result.scenario,
                        onToggle = {
                            expandedScenario = if (expandedScenario == result.scenario) null else result.scenario
                        }
                    )
                }
            }
        }
    }
}

@Composable
fun PremiumStressTestCard(
    result: StressTestResult,
    isExpanded: Boolean,
    onToggle: () -> Unit
) {
    val severityColor = when (result.severity) {
        StressSeverity.LOW -> Color(0xFF22C55E)
        StressSeverity.MEDIUM -> Color(0xFFF59E0B)
        StressSeverity.HIGH -> Color(0xFFEF4444)
    }

    val severityIcon = when (result.severity) {
        StressSeverity.LOW -> Icons.Outlined.CheckCircle
        StressSeverity.MEDIUM -> Icons.Outlined.Warning
        StressSeverity.HIGH -> Icons.Outlined.Error
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { onToggle() },
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = severityColor.copy(alpha = 0.08f)
        ),
        border = BorderStroke(1.dp, severityColor.copy(alpha = 0.2f))
    ) {
        Column(
            modifier = Modifier.padding(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(40.dp)
                            .clip(CircleShape)
                            .background(severityColor.copy(alpha = 0.2f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            severityIcon,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                            tint = severityColor
                        )
                    }

                    Column {
                        Text(
                            text = result.scenario,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = result.severity.name,
                            style = MaterialTheme.typography.labelSmall,
                            color = severityColor,
                            fontWeight = FontWeight.Medium
                        )
                    }
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = String.format("%.1f%%", result.impact * 100),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = severityColor
                    )
                    Text(
                        text = result.estimatedPnL.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.labelSmall,
                        color = if (result.estimatedPnL >= BigDecimal.ZERO)
                            Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }
            }

            AnimatedVisibility(
                visible = isExpanded,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                Column(
                    modifier = Modifier.padding(top = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    HorizontalDivider(color = severityColor.copy(alpha = 0.2f))

                    Text(
                        text = result.description,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        StressDetailChip(
                            label = "Probability",
                            value = "Moderate"
                        )
                        StressDetailChip(
                            label = "Time Horizon",
                            value = "1 Year"
                        )
                    }
                }
            }

            // Expand indicator
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 8.dp),
                horizontalArrangement = Arrangement.Center
            ) {
                Icon(
                    if (isExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
fun StressDetailChip(
    label: String,
    value: String
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(8.dp)
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = value,
                style = MaterialTheme.typography.bodySmall,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
fun PremiumRiskDistributionSection(distribution: List<RiskBucket>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Risk Distribution",
            icon = Icons.Outlined.PieChart
        )

        if (distribution.isEmpty()) {
            EmptyMetricsCard()
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    distribution.forEachIndexed { index, bucket ->
                        PremiumRiskBucketRow(
                            bucket = bucket,
                            animationDelay = index * 100
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun PremiumRiskBucketRow(
    bucket: RiskBucket,
    animationDelay: Int
) {
    val animatedProgress = remember { Animatable(0f) }

    LaunchedEffect(bucket.percentage) {
        kotlinx.coroutines.delay(animationDelay.toLong())
        animatedProgress.animateTo(
            targetValue = bucket.percentage.toFloat(),
            animationSpec = tween(800, easing = FastOutSlowInEasing)
        )
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(12.dp)
                        .clip(CircleShape)
                        .background(bucket.color)
                )
                Text(
                    text = bucket.label,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )
            }
            Text(
                text = String.format("%.1f%%", bucket.percentage * 100),
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Bold,
                color = bucket.color
            )
        }

        // Animated progress bar
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(10.dp)
                .clip(RoundedCornerShape(5.dp))
                .background(MaterialTheme.colorScheme.surface)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(animatedProgress.value)
                    .fillMaxHeight()
                    .clip(RoundedCornerShape(5.dp))
                    .background(
                        Brush.horizontalGradient(
                            colors = listOf(
                                bucket.color.copy(alpha = 0.7f),
                                bucket.color
                            )
                        )
                    )
            )
        }
    }
}
