package com.tensorportfolio.presentation.screens.optimize

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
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
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.TradeBadge
import com.tensorportfolio.presentation.components.charts.ProgressRingWithLabel
import com.tensorportfolio.presentation.theme.TensorGradients
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import kotlin.math.cos
import kotlin.math.sin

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
                                    Brush.linearGradient(TensorGradients.PrimaryGradient)
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                Icons.Outlined.AutoAwesome,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                                tint = Color.White
                            )
                        }
                        Text(
                            text = "AI Optimizer",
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
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp)
        ) {
            // AI Hero Card with Neural Network Animation
            AIHeroCard(
                status = uiState.status,
                progress = uiState.progress,
                onRunOptimization = { viewModel.runOptimization() },
                isEnabled = uiState.selectedPortfolioId != null
            )

            // Configuration Card
            PremiumConfigCard(
                config = uiState.config,
                onConfigure = { showConfigSheet = true }
            )

            // Results Section
            AnimatedVisibility(
                visible = uiState.result != null,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                uiState.result?.let { result ->
                    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        // Metrics Row
                        OptimizationMetricsRow(result = result)

                        // Recommendations
                        if (result.recommendations.isNotEmpty()) {
                            RecommendationsCard(
                                recommendations = result.recommendations,
                                onExecute = { onNavigateToTrade(result.recommendations) }
                            )
                        } else {
                            OptimalAllocationCard()
                        }
                    }
                }
            }

            // Error
            AnimatedVisibility(
                visible = uiState.errorMessage != null,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                uiState.errorMessage?.let { error ->
                    PremiumErrorCard(
                        message = error,
                        onDismiss = { viewModel.clearError() }
                    )
                }
            }
        }
    }

    // Configuration Sheet
    if (showConfigSheet) {
        PremiumConfigSheet(
            config = uiState.config,
            onConfigChange = { viewModel.updateConfig(it) },
            onDismiss = { showConfigSheet = false }
        )
    }
}

@Composable
fun AIHeroCard(
    status: OptimizationStatus?,
    progress: Int,
    onRunOptimization: () -> Unit,
    isEnabled: Boolean
) {
    val isRunning = status == OptimizationStatus.RUNNING
    val isCompleted = status == OptimizationStatus.COMPLETED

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
                            Color(0xFF1E1B4B),
                            Color(0xFF312E81),
                            Color(0xFF3730A3)
                        )
                    )
                )
        ) {
            // Neural Network Background Animation
            NeuralNetworkAnimation(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(200.dp),
                isAnimating = isRunning
            )

            // Content
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // AI Icon or Progress
                if (isRunning) {
                    ProgressRingWithLabel(
                        progress = progress / 100f,
                        size = 100.dp,
                        strokeWidth = 8.dp,
                        progressColor = Color(0xFF818CF8),
                        label = "Analyzing"
                    )
                } else {
                    Box(
                        modifier = Modifier
                            .size(80.dp)
                            .clip(CircleShape)
                            .background(
                                Brush.linearGradient(
                                    colors = listOf(
                                        Color(0xFF6366F1),
                                        Color(0xFF8B5CF6),
                                        Color(0xFFA855F7)
                                    )
                                )
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            if (isCompleted) Icons.Default.CheckCircle else Icons.Outlined.Psychology,
                            contentDescription = null,
                            modifier = Modifier.size(40.dp),
                            tint = Color.White
                        )
                    }
                }

                // Title and Status
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        text = when (status) {
                            OptimizationStatus.RUNNING -> "Analyzing Portfolio..."
                            OptimizationStatus.COMPLETED -> "Optimization Complete"
                            OptimizationStatus.FAILED -> "Optimization Failed"
                            else -> "AI-Powered Optimization"
                        },
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = Color.White
                    )
                    Text(
                        text = when (status) {
                            OptimizationStatus.RUNNING -> "Using machine learning to find optimal allocation"
                            OptimizationStatus.COMPLETED -> "Found the best allocation for your portfolio"
                            OptimizationStatus.FAILED -> "Please try again or adjust parameters"
                            else -> "Maximize returns while minimizing risk"
                        },
                        style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.7f),
                        textAlign = TextAlign.Center
                    )
                }

                // Action Button
                if (!isRunning) {
                    GradientButton(
                        text = if (isCompleted) "Re-optimize" else "Start Optimization",
                        onClick = onRunOptimization,
                        enabled = isEnabled,
                        gradient = Brush.linearGradient(
                            colors = listOf(
                                Color(0xFF6366F1),
                                Color(0xFF8B5CF6)
                            )
                        ),
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }
        }
    }
}

@Composable
fun NeuralNetworkAnimation(
    modifier: Modifier = Modifier,
    isAnimating: Boolean = false
) {
    val infiniteTransition = rememberInfiniteTransition(label = "neural")

    val pulseAlpha by infiniteTransition.animateFloat(
        initialValue = 0.1f,
        targetValue = 0.4f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulse"
    )

    val nodeOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 360f,
        animationSpec = infiniteRepeatable(
            animation = tween(8000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "nodeOffset"
    )

    Canvas(modifier = modifier) {
        val width = size.width
        val height = size.height

        // Define node positions in layers
        val layers = listOf(
            listOf(Offset(width * 0.1f, height * 0.3f), Offset(width * 0.1f, height * 0.7f)),
            listOf(Offset(width * 0.35f, height * 0.2f), Offset(width * 0.35f, height * 0.5f), Offset(width * 0.35f, height * 0.8f)),
            listOf(Offset(width * 0.65f, height * 0.25f), Offset(width * 0.65f, height * 0.5f), Offset(width * 0.65f, height * 0.75f)),
            listOf(Offset(width * 0.9f, height * 0.4f), Offset(width * 0.9f, height * 0.6f))
        )

        // Draw connections
        for (i in 0 until layers.size - 1) {
            for (startNode in layers[i]) {
                for (endNode in layers[i + 1]) {
                    val alpha = if (isAnimating) pulseAlpha else 0.15f
                    drawLine(
                        color = Color(0xFF818CF8).copy(alpha = alpha),
                        start = startNode,
                        end = endNode,
                        strokeWidth = 1.5f
                    )
                }
            }
        }

        // Draw nodes
        layers.flatten().forEach { node ->
            // Node glow
            if (isAnimating) {
                drawCircle(
                    color = Color(0xFF818CF8).copy(alpha = pulseAlpha * 0.5f),
                    radius = 16f,
                    center = node
                )
            }
            // Node
            drawCircle(
                color = Color(0xFF818CF8).copy(alpha = 0.8f),
                radius = 8f,
                center = node
            )
            drawCircle(
                color = Color.White,
                radius = 4f,
                center = node
            )
        }
    }
}

@Composable
fun PremiumConfigCard(
    config: OptimizationConfig,
    onConfigure: () -> Unit
) {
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
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Outlined.Tune,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp),
                        tint = MaterialTheme.colorScheme.primary
                    )
                    Text(
                        text = "Optimization Parameters",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                TextButton(onClick = onConfigure) {
                    Icon(
                        Icons.Outlined.Edit,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(4.dp))
                    Text("Configure")
                }
            }

            // Config Items Grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                ConfigChip(
                    icon = Icons.Outlined.Security,
                    label = "Risk",
                    value = String.format("%.1f", config.riskAversion),
                    modifier = Modifier.weight(1f)
                )
                ConfigChip(
                    icon = Icons.Outlined.AccountBalance,
                    label = "Tax-Aware",
                    value = if (config.taxAwareness) "On" else "Off",
                    modifier = Modifier.weight(1f)
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                ConfigChip(
                    icon = Icons.Outlined.Balance,
                    label = "Threshold",
                    value = "${(config.rebalanceThreshold * 100).toInt()}%",
                    modifier = Modifier.weight(1f)
                )
                ConfigChip(
                    icon = Icons.Outlined.SwapHoriz,
                    label = "Turnover",
                    value = "${(config.maxTurnover * 100).toInt()}%",
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }
}

@Composable
fun ConfigChip(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    label: String,
    value: String,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(12.dp)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                icon,
                contentDescription = null,
                modifier = Modifier.size(18.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Column {
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = value,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
fun OptimizationMetricsRow(result: OptimizationResult) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        PremiumMetricCard(
            title = "Expected Return",
            value = "${String.format("%.2f", result.expectedReturn * 100)}%",
            icon = Icons.Outlined.TrendingUp,
            color = Color(0xFF22C55E),
            modifier = Modifier.weight(1f)
        )
        PremiumMetricCard(
            title = "Volatility",
            value = "${String.format("%.2f", result.expectedVolatility * 100)}%",
            icon = Icons.Outlined.ShowChart,
            color = Color(0xFFF59E0B),
            modifier = Modifier.weight(1f)
        )
        PremiumMetricCard(
            title = "Sharpe",
            value = String.format("%.2f", result.sharpeRatio),
            icon = Icons.Outlined.Analytics,
            color = Color(0xFF6366F1),
            modifier = Modifier.weight(1f)
        )
    }
}

@Composable
fun PremiumMetricCard(
    title: String,
    value: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    color: Color,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = color.copy(alpha = 0.1f)
        )
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Icon(
                icon,
                contentDescription = null,
                modifier = Modifier.size(20.dp),
                tint = color
            )
            Text(
                text = value,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = color
            )
            Text(
                text = title,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
            )
        }
    }
}

@Composable
fun RecommendationsCard(
    recommendations: List<Recommendation>,
    onExecute: () -> Unit
) {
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
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Icon(
                    Icons.Outlined.Lightbulb,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = Color(0xFFF59E0B)
                )
                Text(
                    text = "AI Recommendations",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                recommendations.forEach { rec ->
                    PremiumRecommendationRow(recommendation = rec)
                }
            }

            GradientButton(
                text = "Execute All Trades",
                onClick = onExecute,
                gradient = Brush.linearGradient(TensorGradients.SuccessGradient),
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}

@Composable
fun PremiumRecommendationRow(recommendation: Recommendation) {
    val isBuy = recommendation.action == "buy"
    val isHold = recommendation.action == "hold"
    val actionColor = when {
        isBuy -> Color(0xFF22C55E)
        isHold -> Color(0xFF6366F1)
        else -> Color(0xFFEF4444)
    }

    Card(
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Symbol Badge
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(actionColor.copy(alpha = 0.15f)),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = recommendation.symbol.take(2),
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        color = actionColor
                    )
                }

                Column {
                    Text(
                        text = recommendation.symbol,
                        style = MaterialTheme.typography.bodyLarge,
                        fontWeight = FontWeight.SemiBold
                    )
                    // Weight Visualization
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = "${String.format("%.1f", recommendation.currentWeight * 100)}%",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Icon(
                            Icons.AutoMirrored.Filled.ArrowForward,
                            contentDescription = null,
                            modifier = Modifier.size(12.dp),
                            tint = actionColor
                        )
                        Text(
                            text = "${String.format("%.1f", recommendation.targetWeight * 100)}%",
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Bold,
                            color = actionColor
                        )
                    }
                }
            }

            Column(horizontalAlignment = Alignment.End) {
                TradeBadge(
                    type = recommendation.action.uppercase(),
                    isBuy = isBuy
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = "${recommendation.quantity} shares",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
fun OptimalAllocationCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFF22C55E).copy(alpha = 0.1f)
        ),
        border = BorderStroke(1.dp, Color(0xFF22C55E).copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(20.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(56.dp)
                    .clip(CircleShape)
                    .background(Color(0xFF22C55E).copy(alpha = 0.2f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    Icons.Default.CheckCircle,
                    contentDescription = null,
                    modifier = Modifier.size(32.dp),
                    tint = Color(0xFF22C55E)
                )
            }

            Column {
                Text(
                    text = "Portfolio is Optimal",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFF22C55E)
                )
                Text(
                    text = "No rebalancing needed. Your current allocation is already optimized for your risk profile.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PremiumConfigSheet(
    config: OptimizationConfig,
    onConfigChange: (OptimizationConfig) -> Unit,
    onDismiss: () -> Unit
) {
    var localConfig by remember { mutableStateOf(config) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 24.dp)
                .padding(bottom = 40.dp),
            verticalArrangement = Arrangement.spacedBy(28.dp)
        ) {
            // Header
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
                            .background(
                                Brush.linearGradient(TensorGradients.PrimaryGradient)
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Outlined.Settings,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                            tint = Color.White
                        )
                    }
                    Column {
                        Text(
                            text = "Configuration",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "Customize AI optimization",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            // Risk Aversion Slider
            PremiumSlider(
                title = "Risk Aversion",
                description = "Higher values prioritize lower risk over higher returns",
                value = localConfig.riskAversion.toFloat(),
                onValueChange = { localConfig = localConfig.copy(riskAversion = it.toDouble()) },
                valueRange = 0f..5f,
                steps = 49,
                valueFormatter = { String.format("%.1f", it) }
            )

            // Tax Awareness Toggle
            PremiumToggle(
                title = "Tax-Loss Harvesting",
                description = "Consider tax implications when rebalancing",
                checked = localConfig.taxAwareness,
                onCheckedChange = { localConfig = localConfig.copy(taxAwareness = it) }
            )

            // Rebalance Threshold
            PremiumSlider(
                title = "Rebalance Threshold",
                description = "Minimum drift before rebalancing",
                value = localConfig.rebalanceThreshold.toFloat(),
                onValueChange = { localConfig = localConfig.copy(rebalanceThreshold = it.toDouble()) },
                valueRange = 0.01f..0.20f,
                steps = 18,
                valueFormatter = { "${(it * 100).toInt()}%" }
            )

            // Max Turnover
            PremiumSlider(
                title = "Maximum Turnover",
                description = "Maximum portfolio turnover allowed",
                value = localConfig.maxTurnover.toFloat(),
                onValueChange = { localConfig = localConfig.copy(maxTurnover = it.toDouble()) },
                valueRange = 0.05f..0.50f,
                steps = 8,
                valueFormatter = { "${(it * 100).toInt()}%" }
            )

            GradientButton(
                text = "Apply Configuration",
                onClick = {
                    onConfigChange(localConfig)
                    onDismiss()
                },
                gradient = Brush.linearGradient(TensorGradients.PrimaryGradient),
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}

@Composable
fun PremiumSlider(
    title: String,
    description: String,
    value: Float,
    onValueChange: (Float) -> Unit,
    valueRange: ClosedFloatingPointRange<Float>,
    steps: Int,
    valueFormatter: (Float) -> String
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium
            )
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(8.dp)
            ) {
                Text(
                    text = valueFormatter(value),
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                )
            }
        }

        Slider(
            value = value,
            onValueChange = onValueChange,
            valueRange = valueRange,
            steps = steps,
            colors = SliderDefaults.colors(
                thumbColor = MaterialTheme.colorScheme.primary,
                activeTrackColor = MaterialTheme.colorScheme.primary,
                inactiveTrackColor = MaterialTheme.colorScheme.surfaceVariant
            )
        )

        Text(
            text = description,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
fun PremiumToggle(
    title: String,
    description: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = Color.White,
                checkedTrackColor = MaterialTheme.colorScheme.primary,
                uncheckedThumbColor = MaterialTheme.colorScheme.outline,
                uncheckedTrackColor = MaterialTheme.colorScheme.surfaceVariant
            )
        )
    }
}

@Composable
fun PremiumErrorCard(
    message: String,
    onDismiss: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFFEF4444).copy(alpha = 0.1f)
        ),
        border = BorderStroke(1.dp, Color(0xFFEF4444).copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(CircleShape)
                    .background(Color(0xFFEF4444).copy(alpha = 0.2f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    Icons.Outlined.ErrorOutline,
                    contentDescription = null,
                    modifier = Modifier.size(24.dp),
                    tint = Color(0xFFEF4444)
                )
            }

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "Optimization Error",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFFEF4444)
                )
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            IconButton(onClick = onDismiss) {
                Icon(
                    Icons.Default.Close,
                    contentDescription = "Dismiss",
                    tint = Color(0xFFEF4444)
                )
            }
        }
    }
}
