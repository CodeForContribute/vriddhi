package com.tensorportfolio.presentation.screens.optimize

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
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
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.presentation.components.common.AvatarSize
import com.tensorportfolio.presentation.components.common.GlassmorphismCard
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.StockAvatar
import com.tensorportfolio.presentation.components.common.TradeBadge
import com.tensorportfolio.presentation.components.charts.ProgressRingWithLabel
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay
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
    val view = LocalView.current
    var showConfigSheet by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.loadPortfolio()
    }

    // Haptic feedback on status changes
    LaunchedEffect(uiState.status) {
        when (uiState.status) {
            OptimizationStatus.COMPLETED -> HapticUtils.success(view)
            OptimizationStatus.FAILED -> HapticUtils.error(view)
            else -> {}
        }
    }

    Scaffold(
        topBar = {
            PremiumOptimizationTopBar()
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(TensorDesignTokens.Spacing.md),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg)
        ) {
            // AI Hero Card with Enhanced Neural Network Animation
            PremiumAIHeroCard(
                status = uiState.status,
                progress = uiState.progress,
                onRunOptimization = {
                    HapticUtils.mediumImpact(view)
                    viewModel.runOptimization()
                },
                isEnabled = uiState.selectedPortfolioId != null
            )

            // Configuration Card
            PremiumConfigCard(
                config = uiState.config,
                onConfigure = {
                    HapticUtils.lightTap(view)
                    showConfigSheet = true
                }
            )

            // Results Section
            AnimatedVisibility(
                visible = uiState.result != null,
                enter = fadeIn() + expandVertically(
                    animationSpec = spring(
                        dampingRatio = TensorDesignTokens.Spring.smooth,
                        stiffness = TensorDesignTokens.Spring.low
                    )
                ),
                exit = fadeOut() + shrinkVertically()
            ) {
                uiState.result?.let { result ->
                    Column(verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)) {
                        // Metrics Row
                        PremiumMetricsRow(result = result)

                        // Recommendations
                        if (result.recommendations.isNotEmpty()) {
                            PremiumRecommendationsCard(
                                recommendations = result.recommendations,
                                onExecute = {
                                    HapticUtils.mediumImpact(view)
                                    onNavigateToTrade(result.recommendations)
                                }
                            )
                        } else {
                            PremiumOptimalCard()
                        }
                    }
                }
            }

            // Error
            AnimatedVisibility(
                visible = uiState.errorMessage != null,
                enter = fadeIn() + slideInVertically(initialOffsetY = { 50 }),
                exit = fadeOut() + slideOutVertically(targetOffsetY = { 50 })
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

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumOptimizationTopBar() {
    TopAppBar(
        title = {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                // Animated AI Icon
                val infiniteTransition = rememberInfiniteTransition(label = "aiIcon")
                val glowAlpha by infiniteTransition.animateFloat(
                    initialValue = 0.4f,
                    targetValue = 1f,
                    animationSpec = infiniteRepeatable(
                        animation = tween(1500, easing = FastOutSlowInEasing),
                        repeatMode = RepeatMode.Reverse
                    ),
                    label = "glow"
                )

                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .shadow(
                            elevation = 8.dp,
                            shape = CircleShape,
                            ambientColor = Color(0xFF6366F1).copy(alpha = glowAlpha * 0.5f),
                            spotColor = Color(0xFF6366F1).copy(alpha = glowAlpha * 0.5f)
                        )
                        .clip(CircleShape)
                        .background(
                            Brush.linearGradient(
                                listOf(Color(0xFF6366F1), Color(0xFF8B5CF6), Color(0xFFA855F7))
                            )
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Outlined.AutoAwesome,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp),
                        tint = Color.White
                    )
                }
                Column {
                    Text(
                        text = "AI Optimizer",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Powered by Machine Learning",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        },
        colors = TopAppBarDefaults.topAppBarColors(
            containerColor = Color.Transparent
        )
    )
}

@Composable
private fun PremiumAIHeroCard(
    status: OptimizationStatus?,
    progress: Int,
    onRunOptimization: () -> Unit,
    isEnabled: Boolean
) {
    val isRunning = status == OptimizationStatus.RUNNING
    val isCompleted = status == OptimizationStatus.COMPLETED

    // Animated gradient
    val infiniteTransition = rememberInfiniteTransition(label = "heroGradient")
    val animatedOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 360f,
        animationSpec = infiniteRepeatable(
            animation = tween(10000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "gradientOffset"
    )

    // Border glow animation
    val borderGlow by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "borderGlow"
    )

    val gradientColors = listOf(
        Color(0xFF1E1B4B),
        Color(0xFF312E81),
        Color(0xFF3730A3),
        Color(0xFF4338CA)
    )

    // Rotating AI insights
    val insights = listOf(
        "Analyzing market correlations...",
        "Computing optimal weights...",
        "Evaluating risk-return profiles...",
        "Applying constraints..."
    )
    var currentInsight by remember { mutableStateOf(0) }
    LaunchedEffect(isRunning) {
        if (isRunning) {
            while (true) {
                delay(2000)
                currentInsight = (currentInsight + 1) % insights.size
            }
        }
    }

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Hero,
                shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
                ambientColor = Color(0xFF6366F1).copy(alpha = 0.3f),
                spotColor = Color(0xFF6366F1).copy(alpha = 0.3f)
            )
            .drawBehind {
                val glowAlpha = 0.3f + (borderGlow * 0.4f)
                drawRoundRect(
                    brush = Brush.linearGradient(
                        listOf(Color(0xFF6366F1), Color(0xFFA855F7))
                    ),
                    cornerRadius = CornerRadius(24.dp.toPx()),
                    style = Stroke(width = 2.dp.toPx()),
                    alpha = glowAlpha
                )
            },
        shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    Brush.linearGradient(
                        colors = gradientColors,
                        start = Offset(
                            sin(Math.toRadians(animatedOffset.toDouble())).toFloat() * 300f,
                            0f
                        ),
                        end = Offset(800f, 600f)
                    )
                )
        ) {
            // Enhanced Neural Network Background Animation
            EnhancedNeuralNetwork(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(220.dp),
                isAnimating = isRunning
            )

            // Decorative blur circles
            Box(
                modifier = Modifier
                    .size(150.dp)
                    .offset(x = (-40).dp, y = (-40).dp)
                    .blur(50.dp)
                    .background(Color(0xFF818CF8).copy(alpha = 0.15f), CircleShape)
            )
            Box(
                modifier = Modifier
                    .size(100.dp)
                    .offset(x = 280.dp, y = 150.dp)
                    .blur(40.dp)
                    .background(Color(0xFFA78BFA).copy(alpha = 0.1f), CircleShape)
            )

            // Content
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(TensorDesignTokens.Spacing.xl),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
            ) {
                // AI Icon or Progress
                AnimatedContent(
                    targetState = isRunning,
                    transitionSpec = {
                        fadeIn() + scaleIn() togetherWith fadeOut() + scaleOut()
                    },
                    label = "iconTransition"
                ) { running ->
                    if (running) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
                        ) {
                            ProgressRingWithLabel(
                                progress = progress / 100f,
                                size = 100.dp,
                                strokeWidth = 8.dp,
                                progressColor = Color(0xFF818CF8),
                                label = getStageLabel(progress)
                            )
                            // Animated insight text
                            AnimatedContent(
                                targetState = currentInsight,
                                transitionSpec = {
                                    slideInVertically { it } + fadeIn() togetherWith
                                    slideOutVertically { -it } + fadeOut()
                                },
                                label = "insight"
                            ) { index ->
                                Text(
                                    text = insights[index],
                                    style = MaterialTheme.typography.bodySmall,
                                    color = Color.White.copy(alpha = 0.7f)
                                )
                            }
                        }
                    } else {
                        PremiumAIIcon(isCompleted = isCompleted)
                    }
                }

                // Title and Status
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        text = when (status) {
                            OptimizationStatus.RUNNING -> "Optimizing Portfolio..."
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
                    val interactionSource = remember { MutableInteractionSource() }
                    val isPressed by interactionSource.collectIsPressedAsState()

                    val scale by animateFloatAsState(
                        targetValue = if (isPressed) 0.97f else 1f,
                        animationSpec = spring(
                            dampingRatio = TensorDesignTokens.Spring.bouncy,
                            stiffness = TensorDesignTokens.Spring.high
                        ),
                        label = "buttonScale"
                    )

                    GradientButton(
                        text = if (isCompleted) "Re-optimize" else "Start Optimization",
                        onClick = onRunOptimization,
                        enabled = isEnabled,
                        gradient = Brush.linearGradient(
                            colors = listOf(Color(0xFF6366F1), Color(0xFF8B5CF6))
                        ),
                        modifier = Modifier
                            .fillMaxWidth()
                            .scale(scale)
                    )
                }
            }
        }
    }
}

private fun getStageLabel(progress: Int): String = when {
    progress < 25 -> "Analyzing"
    progress < 50 -> "Computing"
    progress < 75 -> "Optimizing"
    else -> "Finalizing"
}

@Composable
private fun PremiumAIIcon(isCompleted: Boolean) {
    // Particle burst animation for completion
    val infiniteTransition = rememberInfiniteTransition(label = "aiIcon")
    val pulseScale by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulse"
    )

    Box(
        modifier = Modifier
            .size(80.dp)
            .scale(if (isCompleted) 1f else pulseScale)
            .shadow(
                elevation = 12.dp,
                shape = CircleShape,
                ambientColor = Color(0xFF6366F1).copy(alpha = 0.5f),
                spotColor = Color(0xFF6366F1).copy(alpha = 0.5f)
            )
            .clip(CircleShape)
            .background(
                Brush.linearGradient(
                    colors = if (isCompleted)
                        listOf(Color(0xFF22C55E), Color(0xFF10B981))
                    else
                        listOf(Color(0xFF6366F1), Color(0xFF8B5CF6), Color(0xFFA855F7))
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

@Composable
private fun EnhancedNeuralNetwork(
    modifier: Modifier = Modifier,
    isAnimating: Boolean = false
) {
    val infiniteTransition = rememberInfiniteTransition(label = "neural")

    val pulseAlpha by infiniteTransition.animateFloat(
        initialValue = 0.1f,
        targetValue = 0.5f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulse"
    )

    // Data packet animation
    val packetProgress by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1500, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "packet"
    )

    Canvas(modifier = modifier) {
        val width = size.width
        val height = size.height

        // Define node positions in layers
        val layers = listOf(
            listOf(Offset(width * 0.08f, height * 0.25f), Offset(width * 0.08f, height * 0.5f), Offset(width * 0.08f, height * 0.75f)),
            listOf(Offset(width * 0.32f, height * 0.15f), Offset(width * 0.32f, height * 0.4f), Offset(width * 0.32f, height * 0.65f), Offset(width * 0.32f, height * 0.85f)),
            listOf(Offset(width * 0.56f, height * 0.2f), Offset(width * 0.56f, height * 0.45f), Offset(width * 0.56f, height * 0.7f), Offset(width * 0.56f, height * 0.9f)),
            listOf(Offset(width * 0.80f, height * 0.25f), Offset(width * 0.80f, height * 0.5f), Offset(width * 0.80f, height * 0.75f)),
            listOf(Offset(width * 0.95f, height * 0.4f), Offset(width * 0.95f, height * 0.6f))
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

                    // Data packets flowing along connections
                    if (isAnimating) {
                        val packetX = startNode.x + (endNode.x - startNode.x) * packetProgress
                        val packetY = startNode.y + (endNode.y - startNode.y) * packetProgress

                        drawCircle(
                            color = Color(0xFFA78BFA),
                            radius = 3f,
                            center = Offset(packetX, packetY)
                        )
                    }
                }
            }
        }

        // Draw nodes with enhanced glow
        layers.flatten().forEach { node ->
            // Node glow
            if (isAnimating) {
                drawCircle(
                    color = Color(0xFF818CF8).copy(alpha = pulseAlpha * 0.6f),
                    radius = 18f,
                    center = node
                )
            }
            // Outer ring
            drawCircle(
                color = Color(0xFF818CF8).copy(alpha = if (isAnimating) 0.9f else 0.6f),
                radius = 10f,
                center = node
            )
            // Inner core
            drawCircle(
                color = Color.White,
                radius = 5f,
                center = node
            )
        }
    }
}

@Composable
private fun PremiumConfigCard(
    config: OptimizationConfig,
    onConfigure: () -> Unit
) {
    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        cornerRadius = TensorDesignTokens.Radius.xl
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.md),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(36.dp)
                            .background(
                                MaterialTheme.colorScheme.primaryContainer,
                                RoundedCornerShape(TensorDesignTokens.Radius.md)
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Outlined.Tune,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
                    Text(
                        text = "Parameters",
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
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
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
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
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
private fun ConfigChip(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    label: String,
    value: String,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(TensorDesignTokens.Radius.md)
    ) {
        Row(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.sm),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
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
private fun PremiumMetricsRow(result: OptimizationResult) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
    ) {
        listOf(
            Triple("Expected Return", "${String.format("%.2f", result.expectedReturn * 100)}%", Color(0xFF22C55E)),
            Triple("Volatility", "${String.format("%.2f", result.expectedVolatility * 100)}%", Color(0xFFF59E0B)),
            Triple("Sharpe", String.format("%.2f", result.sharpeRatio), Color(0xFF6366F1))
        ).forEachIndexed { index, (title, value, color) ->
            var isVisible by remember { mutableStateOf(false) }
            LaunchedEffect(Unit) {
                delay(index * 100L)
                isVisible = true
            }

            AnimatedVisibility(
                visible = isVisible,
                enter = slideInVertically(initialOffsetY = { 50 }) + fadeIn(),
                modifier = Modifier.weight(1f)
            ) {
                PremiumMetricCard(
                    title = title,
                    value = value,
                    icon = when (index) {
                        0 -> Icons.Outlined.TrendingUp
                        1 -> Icons.Outlined.ShowChart
                        else -> Icons.Outlined.Analytics
                    },
                    color = color
                )
            }
        }
    }
}

@Composable
private fun PremiumMetricCard(
    title: String,
    value: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    color: Color,
    modifier: Modifier = Modifier
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.97f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "metricScale"
    )

    Card(
        modifier = modifier
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
            },
        shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
        colors = CardDefaults.cardColors(
            containerColor = color.copy(alpha = 0.1f)
        )
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.sm),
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
private fun PremiumRecommendationsCard(
    recommendations: List<Recommendation>,
    onExecute: () -> Unit
) {
    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        cornerRadius = TensorDesignTokens.Radius.xl
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.md),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .background(
                            Color(0xFFF59E0B).copy(alpha = 0.15f),
                            RoundedCornerShape(TensorDesignTokens.Radius.md)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Outlined.Lightbulb,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp),
                        tint = Color(0xFFF59E0B)
                    )
                }
                Column {
                    Text(
                        text = "AI Recommendations",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "${recommendations.size} trades suggested",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)) {
                recommendations.forEachIndexed { index, rec ->
                    var isVisible by remember { mutableStateOf(false) }
                    LaunchedEffect(Unit) {
                        delay(index * 80L)
                        isVisible = true
                    }

                    AnimatedVisibility(
                        visible = isVisible,
                        enter = slideInHorizontally(initialOffsetX = { 50 }) + fadeIn()
                    ) {
                        PremiumRecommendationRow(recommendation = rec)
                    }
                }
            }

            // Execute button with animation
            val interactionSource = remember { MutableInteractionSource() }
            val isPressed by interactionSource.collectIsPressedAsState()

            val buttonScale by animateFloatAsState(
                targetValue = if (isPressed) 0.97f else 1f,
                animationSpec = spring(
                    dampingRatio = TensorDesignTokens.Spring.bouncy,
                    stiffness = TensorDesignTokens.Spring.high
                ),
                label = "executeScale"
            )

            GradientButton(
                text = "Execute All Trades",
                onClick = onExecute,
                gradient = Brush.linearGradient(TensorGradients.SuccessGradient),
                modifier = Modifier
                    .fillMaxWidth()
                    .scale(buttonScale)
            )
        }
    }
}

@Composable
private fun PremiumRecommendationRow(recommendation: Recommendation) {
    val view = LocalView.current
    val isBuy = recommendation.action == "buy"
    val isHold = recommendation.action == "hold"
    val actionColor = when {
        isBuy -> Color(0xFF22C55E)
        isHold -> Color(0xFF6366F1)
        else -> Color(0xFFEF4444)
    }

    var showDetails by remember { mutableStateOf(false) }

    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.98f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "recScale"
    )

    Card(
        modifier = Modifier
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
                showDetails = !showDetails
            },
        shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Column {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(TensorDesignTokens.Spacing.sm),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    // Stock Avatar
                    StockAvatar(
                        symbol = recommendation.symbol,
                        size = AvatarSize.Medium,
                        isPositive = isBuy
                    )

                    Column {
                        Text(
                            text = recommendation.symbol,
                            style = MaterialTheme.typography.bodyLarge,
                            fontWeight = FontWeight.SemiBold
                        )
                        // Animated Weight Bar
                        AnimatedWeightBar(
                            currentWeight = recommendation.currentWeight,
                            targetWeight = recommendation.targetWeight,
                            color = actionColor
                        )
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

            // Expandable details
            AnimatedVisibility(
                visible = showDetails,
                enter = expandVertically() + fadeIn(),
                exit = shrinkVertically() + fadeOut()
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f))
                        .padding(TensorDesignTokens.Spacing.sm)
                ) {
                    Text(
                        text = "Why this recommendation?",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = when {
                            isBuy -> "This stock is underweighted relative to its optimal allocation. Adding shares will improve diversification and expected returns."
                            isHold -> "Current allocation is optimal. No action needed."
                            else -> "This stock is overweighted. Reducing position will lower portfolio risk while maintaining expected returns."
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    // Confidence gauge
                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
                    ) {
                        Text(
                            text = "AI Confidence:",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        // Simple confidence bar
                        val confidence = 0.85f // Simulated confidence
                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .height(6.dp)
                                .clip(RoundedCornerShape(3.dp))
                                .background(MaterialTheme.colorScheme.surfaceVariant)
                        ) {
                            Box(
                                modifier = Modifier
                                    .fillMaxHeight()
                                    .fillMaxWidth(confidence)
                                    .background(
                                        Brush.horizontalGradient(
                                            listOf(actionColor.copy(alpha = 0.7f), actionColor)
                                        ),
                                        RoundedCornerShape(3.dp)
                                    )
                            )
                        }
                        Text(
                            text = "${(confidence * 100).toInt()}%",
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Bold,
                            color = actionColor
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AnimatedWeightBar(
    currentWeight: Double,
    targetWeight: Double,
    color: Color
) {
    var animatedProgress by remember { mutableStateOf(currentWeight.toFloat()) }

    LaunchedEffect(targetWeight) {
        animate(
            initialValue = currentWeight.toFloat(),
            targetValue = targetWeight.toFloat(),
            animationSpec = tween(600, easing = FastOutSlowInEasing)
        ) { value, _ ->
            animatedProgress = value
        }
    }

    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Text(
            text = "${String.format("%.1f", currentWeight * 100)}%",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Icon(
            Icons.AutoMirrored.Filled.ArrowForward,
            contentDescription = null,
            modifier = Modifier.size(12.dp),
            tint = color
        )
        Text(
            text = "${String.format("%.1f", targetWeight * 100)}%",
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.Bold,
            color = color
        )
    }
}

@Composable
private fun PremiumOptimalCard() {
    val infiniteTransition = rememberInfiniteTransition(label = "optimal")
    val glowAlpha by infiniteTransition.animateFloat(
        initialValue = 0.3f,
        targetValue = 0.6f,
        animationSpec = infiniteRepeatable(
            animation = tween(1500, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "glow"
    )

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(
                elevation = 8.dp,
                shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
                ambientColor = Color(0xFF22C55E).copy(alpha = glowAlpha),
                spotColor = Color(0xFF22C55E).copy(alpha = glowAlpha)
            ),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFF22C55E).copy(alpha = 0.1f)
        ),
        border = BorderStroke(1.5.dp, Color(0xFF22C55E).copy(alpha = 0.4f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.lg),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(56.dp)
                    .shadow(
                        elevation = 8.dp,
                        shape = CircleShape,
                        ambientColor = Color(0xFF22C55E).copy(alpha = 0.4f),
                        spotColor = Color(0xFF22C55E).copy(alpha = 0.4f)
                    )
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
                    text = "No rebalancing needed. Your allocation is already optimized.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumConfigSheet(
    config: OptimizationConfig,
    onConfigChange: (OptimizationConfig) -> Unit,
    onDismiss: () -> Unit
) {
    val view = LocalView.current
    var localConfig by remember { mutableStateOf(config) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(topStart = TensorDesignTokens.Radius.xl, topEnd = TensorDesignTokens.Radius.xl),
        containerColor = MaterialTheme.colorScheme.surface,
        dragHandle = {
            Surface(
                modifier = Modifier
                    .padding(vertical = TensorDesignTokens.Spacing.sm)
                    .size(40.dp, 4.dp),
                shape = RoundedCornerShape(2.dp),
                color = MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)
            ) {}
        }
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = TensorDesignTokens.Spacing.lg)
                .padding(bottom = TensorDesignTokens.Spacing.xxl),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xl)
        ) {
            // Header
            Row(
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(CircleShape)
                        .background(
                            Brush.linearGradient(TensorGradients.PrimaryGradient)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Outlined.Settings,
                        contentDescription = null,
                        modifier = Modifier.size(22.dp),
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
                        text = "Customize AI optimization parameters",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            // Risk Aversion Slider
            PremiumSlider(
                title = "Risk Aversion",
                description = "Higher values prioritize lower risk over higher returns",
                value = localConfig.riskAversion.toFloat(),
                onValueChange = {
                    HapticUtils.selection(view)
                    localConfig = localConfig.copy(riskAversion = it.toDouble())
                },
                valueRange = 0f..5f,
                steps = 49,
                valueFormatter = { String.format("%.1f", it) }
            )

            // Tax Awareness Toggle
            PremiumToggle(
                title = "Tax-Loss Harvesting",
                description = "Consider tax implications when rebalancing",
                checked = localConfig.taxAwareness,
                onCheckedChange = {
                    HapticUtils.selection(view)
                    localConfig = localConfig.copy(taxAwareness = it)
                }
            )

            // Rebalance Threshold
            PremiumSlider(
                title = "Rebalance Threshold",
                description = "Minimum drift before rebalancing",
                value = localConfig.rebalanceThreshold.toFloat(),
                onValueChange = {
                    HapticUtils.selection(view)
                    localConfig = localConfig.copy(rebalanceThreshold = it.toDouble())
                },
                valueRange = 0.01f..0.20f,
                steps = 18,
                valueFormatter = { "${(it * 100).toInt()}%" }
            )

            // Max Turnover
            PremiumSlider(
                title = "Maximum Turnover",
                description = "Maximum portfolio turnover allowed",
                value = localConfig.maxTurnover.toFloat(),
                onValueChange = {
                    HapticUtils.selection(view)
                    localConfig = localConfig.copy(maxTurnover = it.toDouble())
                },
                valueRange = 0.05f..0.50f,
                steps = 8,
                valueFormatter = { "${(it * 100).toInt()}%" }
            )

            GradientButton(
                text = "Apply Configuration",
                onClick = {
                    HapticUtils.success(view)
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
private fun PremiumSlider(
    title: String,
    description: String,
    value: Float,
    onValueChange: (Float) -> Unit,
    valueRange: ClosedFloatingPointRange<Float>,
    steps: Int,
    valueFormatter: (Float) -> String
) {
    Column(verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)) {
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
                shape = RoundedCornerShape(TensorDesignTokens.Radius.sm)
            ) {
                Text(
                    text = valueFormatter(value),
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.padding(horizontal = TensorDesignTokens.Spacing.sm, vertical = TensorDesignTokens.Spacing.xs)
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
private fun PremiumToggle(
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
private fun PremiumErrorCard(
    message: String,
    onDismiss: () -> Unit
) {
    val view = LocalView.current

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFFEF4444).copy(alpha = 0.1f)
        ),
        border = BorderStroke(1.5.dp, Color(0xFFEF4444).copy(alpha = 0.3f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(44.dp)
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

            IconButton(
                onClick = {
                    HapticUtils.lightTap(view)
                    onDismiss()
                }
            ) {
                Icon(
                    Icons.Default.Close,
                    contentDescription = "Dismiss",
                    tint = Color(0xFFEF4444)
                )
            }
        }
    }
}
