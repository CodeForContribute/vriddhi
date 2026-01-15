package com.tensorportfolio.presentation.screens.optimize

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OptimizationScreen(
    onNavigateToTrade: (recommendations: List<Recommendation>) -> Unit = {},
    viewModel: OptimizationViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    var showConfigSheet by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.loadPortfolio()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Optimize") }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Configuration Card
            OptimizationConfigCard(
                config = uiState.config,
                onConfigure = { showConfigSheet = true }
            )

            // Run Optimization Button
            if (uiState.status == null || uiState.status == OptimizationStatus.IDLE) {
                Button(
                    onClick = { viewModel.runOptimization() },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = uiState.selectedPortfolioId != null
                ) {
                    Icon(
                        imageVector = Icons.Default.TrendingUp,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Run Optimization", fontWeight = FontWeight.SemiBold)
                }
            }

            // Status/Progress
            uiState.status?.let { status ->
                if (status != OptimizationStatus.IDLE) {
                    OptimizationStatusCard(
                        status = status,
                        progress = uiState.progress
                    )
                }
            }

            // Results
            uiState.result?.let { result ->
                OptimizationResultsCard(
                    result = result,
                    onExecute = { onNavigateToTrade(result.recommendations) }
                )
            }

            // Error
            uiState.errorMessage?.let { error ->
                ErrorCard(
                    message = error,
                    onDismiss = { viewModel.clearError() }
                )
            }
        }
    }

    // Configuration Sheet
    if (showConfigSheet) {
        OptimizationConfigSheet(
            config = uiState.config,
            onConfigChange = { viewModel.updateConfig(it) },
            onDismiss = { showConfigSheet = false }
        )
    }
}

@Composable
fun OptimizationConfigCard(
    config: OptimizationConfig,
    onConfigure: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Optimization Settings",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )

                TextButton(onClick = onConfigure) {
                    Text("Configure")
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                ConfigRow(label = "Risk Aversion", value = String.format("%.1f", config.riskAversion))
                ConfigRow(label = "Tax Awareness", value = if (config.taxAwareness) "Enabled" else "Disabled")
                ConfigRow(label = "Rebalance Threshold", value = "${(config.rebalanceThreshold * 100).toInt()}%")
                ConfigRow(label = "Max Turnover", value = "${(config.maxTurnover * 100).toInt()}%")
            }
        }
    }
}

@Composable
fun ConfigRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OptimizationConfigSheet(
    config: OptimizationConfig,
    onConfigChange: (OptimizationConfig) -> Unit,
    onDismiss: () -> Unit
) {
    var localConfig by remember { mutableStateOf(config) }

    ModalBottomSheet(
        onDismissRequest = onDismiss
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
                .padding(bottom = 32.dp),
            verticalArrangement = Arrangement.spacedBy(24.dp)
        ) {
            Text(
                text = "Configuration",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold
            )

            // Risk Aversion
            Column {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text("Risk Aversion", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        text = String.format("%.1f", localConfig.riskAversion),
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Slider(
                    value = localConfig.riskAversion.toFloat(),
                    onValueChange = { localConfig = localConfig.copy(riskAversion = it.toDouble()) },
                    valueRange = 0f..5f,
                    steps = 49
                )
                Text(
                    text = "Higher values prioritize lower risk over higher returns",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            // Tax Awareness
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text("Tax-Loss Harvesting", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        text = "Consider tax implications when rebalancing",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Switch(
                    checked = localConfig.taxAwareness,
                    onCheckedChange = { localConfig = localConfig.copy(taxAwareness = it) }
                )
            }

            // Rebalance Threshold
            Column {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text("Rebalance Threshold", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        text = "${(localConfig.rebalanceThreshold * 100).toInt()}%",
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Slider(
                    value = localConfig.rebalanceThreshold.toFloat(),
                    onValueChange = { localConfig = localConfig.copy(rebalanceThreshold = it.toDouble()) },
                    valueRange = 0.01f..0.20f,
                    steps = 18
                )
                Text(
                    text = "Minimum drift before rebalancing",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            // Max Turnover
            Column {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text("Max Turnover", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        text = "${(localConfig.maxTurnover * 100).toInt()}%",
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Slider(
                    value = localConfig.maxTurnover.toFloat(),
                    onValueChange = { localConfig = localConfig.copy(maxTurnover = it.toDouble()) },
                    valueRange = 0.05f..0.50f,
                    steps = 8
                )
                Text(
                    text = "Maximum portfolio turnover allowed",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Button(
                onClick = {
                    onConfigChange(localConfig)
                    onDismiss()
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Apply", fontWeight = FontWeight.SemiBold)
            }
        }
    }
}

@Composable
fun OptimizationStatusCard(
    status: OptimizationStatus,
    progress: Int
) {
    val statusColor = when (status) {
        OptimizationStatus.IDLE -> MaterialTheme.colorScheme.outline
        OptimizationStatus.RUNNING -> MaterialTheme.colorScheme.primary
        OptimizationStatus.COMPLETED -> Color(0xFF4CAF50)
        OptimizationStatus.FAILED -> MaterialTheme.colorScheme.error
    }

    val statusIcon = when (status) {
        OptimizationStatus.IDLE -> Icons.Default.RadioButtonUnchecked
        OptimizationStatus.RUNNING -> Icons.Default.Settings
        OptimizationStatus.COMPLETED -> Icons.Default.CheckCircle
        OptimizationStatus.FAILED -> Icons.Default.Cancel
    }

    val statusText = when (status) {
        OptimizationStatus.IDLE -> "Ready"
        OptimizationStatus.RUNNING -> "Optimizing..."
        OptimizationStatus.COMPLETED -> "Optimization Complete"
        OptimizationStatus.FAILED -> "Optimization Failed"
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = statusColor.copy(alpha = 0.1f)
        )
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Icon(
                    imageVector = statusIcon,
                    contentDescription = null,
                    tint = statusColor
                )
                Text(
                    text = statusText,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            if (status == OptimizationStatus.RUNNING) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    LinearProgressIndicator(
                        progress = { progress / 100f },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Text(
                        text = "$progress% complete",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
fun OptimizationResultsCard(
    result: OptimizationResult,
    onExecute: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Text(
                text = "Recommendations",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            // Summary Metrics
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                MetricCard(
                    title = "Expected Return",
                    value = "${String.format("%.2f", result.expectedReturn * 100)}%",
                    color = Color(0xFF4CAF50),
                    modifier = Modifier.weight(1f)
                )
                MetricCard(
                    title = "Expected Vol",
                    value = "${String.format("%.2f", result.expectedVolatility * 100)}%",
                    color = Color(0xFFFF9800),
                    modifier = Modifier.weight(1f)
                )
                MetricCard(
                    title = "Sharpe",
                    value = String.format("%.2f", result.sharpeRatio),
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.weight(1f)
                )
            }

            // Recommendations List
            if (result.recommendations.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    result.recommendations.forEach { rec ->
                        RecommendationRow(recommendation = rec)
                    }
                }

                Button(
                    onClick = onExecute,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(
                        imageVector = Icons.Default.SwapHoriz,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Execute Trades", fontWeight = FontWeight.SemiBold)
                }
            } else {
                Text(
                    text = "No rebalancing needed. Your portfolio is optimally allocated.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
    }
}

@Composable
fun MetricCard(
    title: String,
    value: String,
    color: Color,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(8.dp))
            .background(color.copy(alpha = 0.1f))
            .padding(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            color = color
        )
    }
}

@Composable
fun RecommendationRow(recommendation: Recommendation) {
    val isBuy = recommendation.action == "buy"
    val actionColor = if (isBuy) Color(0xFF4CAF50) else Color(0xFFF44336)

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(8.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .padding(12.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column {
            Text(
                text = recommendation.symbol,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.SemiBold
            )
            Row(
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Current:",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${String.format("%.1f", recommendation.currentWeight * 100)}%",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Icon(
                    imageVector = Icons.Default.ArrowForward,
                    contentDescription = null,
                    modifier = Modifier.size(12.dp),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Target:",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${String.format("%.1f", recommendation.targetWeight * 100)}%",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.primary
                )
            }
        }

        Column(horizontalAlignment = Alignment.End) {
            Text(
                text = if (isBuy) "BUY" else "SELL",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Bold,
                color = actionColor,
                modifier = Modifier
                    .clip(RoundedCornerShape(4.dp))
                    .background(actionColor.copy(alpha = 0.2f))
                    .padding(horizontal = 8.dp, vertical = 4.dp)
            )
            Text(
                text = "${recommendation.quantity} shares",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun ErrorCard(
    message: String,
    onDismiss: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.errorContainer
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = Icons.Default.Warning,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error
            )
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.weight(1f)
            )
            IconButton(onClick = onDismiss) {
                Icon(
                    imageVector = Icons.Default.Close,
                    contentDescription = "Dismiss",
                    tint = MaterialTheme.colorScheme.onErrorContainer
                )
            }
        }
    }
}
