package com.tensorportfolio.presentation.screens.dashboard

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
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
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.presentation.components.cards.HoldingSwipeableCard
import com.tensorportfolio.presentation.components.common.AvatarSize
import com.tensorportfolio.presentation.components.common.GlassmorphismCard
import com.tensorportfolio.presentation.components.common.StockAvatar
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import kotlinx.coroutines.delay
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.util.Calendar
import kotlin.math.sin

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    viewModel: DashboardViewModel = koinViewModel(),
    onNavigateToPortfolio: () -> Unit = {},
    onNavigateToOptimize: () -> Unit = {},
    onNavigateToAnalyze: () -> Unit = {},
    onNavigateToBrokers: () -> Unit = {},
    onNavigateToNotifications: () -> Unit = {},
    onNavigateToHolding: (Holding) -> Unit = {},
    onNavigateToAddHolding: () -> Unit = {},
    onNavigateToTrade: (Holding, Boolean) -> Unit = { _, _ -> }
) {
    val uiState by viewModel.uiState.collectAsState()
    val view = LocalView.current
    val listState = rememberLazyListState()

    // Track scroll for blur effect
    val scrollOffset by remember {
        derivedStateOf { listState.firstVisibleItemScrollOffset }
    }
    val blurAmount = (scrollOffset / 50f).coerceIn(0f, 8f)

    LaunchedEffect(Unit) {
        viewModel.loadDashboard()
    }

    Scaffold(
        floatingActionButton = {
            if (uiState.topHoldings.isNotEmpty()) {
                PremiumFAB(
                    onClick = {
                        HapticUtils.lightTap(view)
                        onNavigateToAddHolding()
                    }
                )
            }
        }
    ) { padding ->
        LazyColumn(
            state = listState,
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(padding),
            contentPadding = PaddingValues(bottom = 100.dp)
        ) {
            // Header with Greeting & Portfolio Selector
            item {
                PremiumDashboardHeader(
                    portfolios = uiState.portfolios,
                    selectedPortfolioId = uiState.selectedPortfolioId,
                    onPortfolioSelect = viewModel::selectPortfolio,
                    onNotificationsClick = onNavigateToNotifications,
                    hasUnreadNotifications = uiState.recentNotifications.any { !it.isRead },
                    notificationCount = uiState.recentNotifications.count { !it.isRead },
                    isMarketOpen = uiState.marketRegime?.regime == "bullish",
                    blurAmount = blurAmount
                )
            }

            // Hero Portfolio Card
            item {
                if (uiState.isLoading && uiState.portfolioSummary == null) {
                    HeroCardSkeleton()
                } else {
                    PremiumHeroCard(
                        summary = uiState.portfolioSummary,
                        marketRegime = uiState.marketRegime,
                        scrollOffset = scrollOffset
                    )
                }
            }

            // Quick Actions
            item {
                PremiumQuickActions(
                    onOptimize = onNavigateToOptimize,
                    onAddHolding = onNavigateToAddHolding,
                    onConnect = onNavigateToBrokers,
                    onAnalyze = onNavigateToAnalyze,
                    optimizeBadge = 3
                )
            }

            // Market Insights (for new users or when portfolio is empty)
            if (uiState.topHoldings.isEmpty() && !uiState.isLoading) {
                item {
                    PremiumMarketInsights()
                }

                item {
                    PremiumEmptyState(
                        onAddHolding = onNavigateToAddHolding,
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                // Top Holdings Section
                item {
                    PremiumSectionHeader(
                        title = "Top Holdings",
                        action = "View All",
                        onActionClick = onNavigateToPortfolio
                    )
                }

                if (uiState.isLoading) {
                    items(3) {
                        HoldingCardSkeleton()
                    }
                } else {
                    itemsIndexed(
                        items = uiState.topHoldings.take(5),
                        key = { _, holding -> holding.symbol }
                    ) { index, holding ->
                        // Staggered reveal animation
                        var isVisible by remember { mutableStateOf(false) }
                        LaunchedEffect(Unit) {
                            delay(index * 50L)
                            isVisible = true
                        }

                        AnimatedVisibility(
                            visible = isVisible,
                            enter = slideInHorizontally(
                                initialOffsetX = { 100 },
                                animationSpec = spring(
                                    dampingRatio = TensorDesignTokens.Spring.smooth,
                                    stiffness = TensorDesignTokens.Spring.low
                                )
                            ) + fadeIn()
                        ) {
                            PremiumHoldingCard(
                                holding = holding,
                                onClick = { onNavigateToHolding(holding) },
                                onBuy = { onNavigateToTrade(holding, true) },
                                onSell = { onNavigateToTrade(holding, false) }
                            )
                        }
                    }
                }

                // Top Movers Section
                if (uiState.portfolioSummary?.topGainer != null || uiState.portfolioSummary?.topLoser != null) {
                    item {
                        PremiumTopMovers(
                            topGainer = uiState.portfolioSummary?.topGainer,
                            topLoser = uiState.portfolioSummary?.topLoser
                        )
                    }
                }

                // Recent Alerts
                if (uiState.recentNotifications.isNotEmpty()) {
                    item {
                        PremiumSectionHeader(
                            title = "Recent Alerts",
                            action = "See All",
                            onActionClick = onNavigateToNotifications
                        )
                    }

                    items(uiState.recentNotifications.take(3)) { notification ->
                        PremiumAlertCard(notification = notification)
                    }
                }
            }
        }
    }
}

// Premium FAB with glow effect
@Composable
private fun PremiumFAB(onClick: () -> Unit) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.92f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "fabScale"
    )

    FloatingActionButton(
        onClick = onClick,
        interactionSource = interactionSource,
        containerColor = MaterialTheme.colorScheme.primary,
        contentColor = Color.White,
        shape = CircleShape,
        modifier = Modifier
            .scale(scale)
            .shadow(
                elevation = 16.dp,
                shape = CircleShape,
                ambientColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f),
                spotColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f)
            )
    ) {
        Icon(
            imageVector = Icons.Default.Add,
            contentDescription = "Add holding"
        )
    }
}

// Premium Dashboard Header with animated elements
@Composable
private fun PremiumDashboardHeader(
    portfolios: List<Portfolio>,
    selectedPortfolioId: String?,
    onPortfolioSelect: (String) -> Unit,
    onNotificationsClick: () -> Unit,
    hasUnreadNotifications: Boolean,
    notificationCount: Int,
    isMarketOpen: Boolean,
    blurAmount: Float
) {
    var showPortfolioSelector by remember { mutableStateOf(false) }
    val selectedPortfolio = portfolios.find { it.id == selectedPortfolioId }
    val greeting = getGreeting()
    val view = LocalView.current

    // Typing animation for portfolio name
    var displayedName by remember { mutableStateOf("") }
    val targetName = selectedPortfolio?.name ?: "Select Portfolio"

    LaunchedEffect(targetName) {
        displayedName = ""
        targetName.forEachIndexed { index, _ ->
            delay(30)
            displayedName = targetName.take(index + 1)
        }
    }

    // Notification badge bounce animation
    val badgeBounce = remember { Animatable(1f) }
    LaunchedEffect(notificationCount) {
        if (notificationCount > 0) {
            badgeBounce.animateTo(
                targetValue = 1.3f,
                animationSpec = spring(
                    dampingRatio = TensorDesignTokens.Spring.bouncy,
                    stiffness = TensorDesignTokens.Spring.high
                )
            )
            badgeBounce.animateTo(1f)
        }
    }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .drawBehind {
                // Blur background effect on scroll
                if (blurAmount > 0) {
                    drawRect(
                        color = Color.White.copy(alpha = blurAmount / 16f),
                        size = size
                    )
                }
            }
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = TensorDesignTokens.Spacing.lg, vertical = TensorDesignTokens.Spacing.md)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column {
                    Text(
                        text = greeting,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Row(
                        modifier = Modifier.clickable {
                            HapticUtils.lightTap(view)
                            showPortfolioSelector = true
                        },
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = displayedName,
                            style = MaterialTheme.typography.headlineSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onBackground
                        )
                        // Blinking cursor
                        val cursorVisible by remember {
                            mutableStateOf(true)
                        }.let { state ->
                            LaunchedEffect(Unit) {
                                while (true) {
                                    delay(500)
                                    state.value = !state.value
                                }
                            }
                            state
                        }
                        if (displayedName.length < targetName.length) {
                            Text(
                                text = if (cursorVisible) "|" else "",
                                style = MaterialTheme.typography.headlineSmall,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.primary
                            )
                        } else {
                            Icon(
                                imageVector = Icons.Default.KeyboardArrowDown,
                                contentDescription = "Select portfolio",
                                modifier = Modifier.size(28.dp),
                                tint = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }

                // Notification button with market status ring
                Box {
                    // Market status ring
                    val statusColor = if (isMarketOpen) Color(0xFF22C55E) else MaterialTheme.colorScheme.outline
                    Box(
                        modifier = Modifier
                            .size(52.dp)
                            .border(
                                width = 2.dp,
                                color = statusColor,
                                shape = CircleShape
                            )
                            .padding(2.dp)
                    ) {
                        IconButton(
                            onClick = {
                                HapticUtils.lightTap(view)
                                onNotificationsClick()
                            },
                            modifier = Modifier
                                .fillMaxSize()
                                .background(
                                    MaterialTheme.colorScheme.surfaceVariant,
                                    CircleShape
                                )
                        ) {
                            Icon(
                                imageVector = if (hasUnreadNotifications) Icons.Filled.Notifications else Icons.Outlined.Notifications,
                                contentDescription = "Notifications",
                                tint = if (hasUnreadNotifications) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }

                    // Animated badge
                    if (hasUnreadNotifications && notificationCount > 0) {
                        Surface(
                            modifier = Modifier
                                .align(Alignment.TopEnd)
                                .offset(x = 4.dp, y = (-4).dp)
                                .scale(badgeBounce.value),
                            shape = CircleShape,
                            color = Color(0xFFEF4444)
                        ) {
                            Text(
                                text = if (notificationCount > 9) "9+" else notificationCount.toString(),
                                style = MaterialTheme.typography.labelSmall,
                                color = Color.White,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }
                    }
                }
            }
        }
    }

    if (showPortfolioSelector) {
        PremiumPortfolioSheet(
            portfolios = portfolios,
            selectedId = selectedPortfolioId,
            onSelect = {
                onPortfolioSelect(it)
                showPortfolioSelector = false
            },
            onDismiss = { showPortfolioSelector = false }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumPortfolioSheet(
    portfolios: List<Portfolio>,
    selectedId: String?,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit
) {
    val view = LocalView.current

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
                .padding(bottom = TensorDesignTokens.Spacing.xxl)
        ) {
            Text(
                text = "Select Portfolio",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(bottom = TensorDesignTokens.Spacing.md)
            )

            portfolios.forEachIndexed { index, portfolio ->
                val isSelected = portfolio.id == selectedId

                var isVisible by remember { mutableStateOf(false) }
                LaunchedEffect(Unit) {
                    delay(index * 50L)
                    isVisible = true
                }

                AnimatedVisibility(
                    visible = isVisible,
                    enter = slideInVertically(initialOffsetY = { 50 }) + fadeIn()
                ) {
                    GlassmorphismCard(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 4.dp)
                            .clickable {
                                HapticUtils.selection(view)
                                onSelect(portfolio.id)
                            },
                        cornerRadius = TensorDesignTokens.Radius.lg,
                        backgroundColor = if (isSelected) MaterialTheme.colorScheme.primary.copy(alpha = 0.15f) else Color.White.copy(alpha = 0.08f),
                        borderColor = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.3f)
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(TensorDesignTokens.Spacing.md),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(40.dp)
                                        .background(
                                            if (isSelected) MaterialTheme.colorScheme.primary.copy(alpha = 0.1f)
                                            else MaterialTheme.colorScheme.surfaceVariant,
                                            RoundedCornerShape(TensorDesignTokens.Radius.md)
                                        ),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Icon(
                                        imageVector = Icons.Outlined.AccountBalance,
                                        contentDescription = null,
                                        tint = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                Column {
                                    Text(
                                        text = portfolio.name,
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                                        color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                                    )
                                    portfolio.description?.let {
                                        Text(
                                            text = it,
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }
                            }
                            if (isSelected) {
                                Icon(
                                    imageVector = Icons.Default.CheckCircle,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.size(24.dp)
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

// Premium Hero Card with mesh gradient and parallax
@Composable
private fun PremiumHeroCard(
    summary: PortfolioSummaryData?,
    marketRegime: MarketRegimeData?,
    scrollOffset: Int
) {
    // Animated mesh gradient
    val infiniteTransition = rememberInfiniteTransition(label = "meshGradient")

    val animatedOffset1 by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 360f,
        animationSpec = infiniteRepeatable(
            animation = tween(8000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "meshOffset1"
    )

    val animatedOffset2 by infiniteTransition.animateFloat(
        initialValue = 180f,
        targetValue = -180f,
        animationSpec = infiniteRepeatable(
            animation = tween(10000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "meshOffset2"
    )

    // Animated border glow
    val borderGlow by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "borderGlow"
    )

    val isPositive = summary != null && summary.totalPnl >= BigDecimal.ZERO

    val gradientColors = if (isPositive) {
        listOf(
            Color(0xFF1E40AF),
            Color(0xFF3B82F6),
            Color(0xFF0EA5E9),
            Color(0xFF06B6D4)
        )
    } else if (summary != null) {
        listOf(
            Color(0xFF7F1D1D),
            Color(0xFFB91C1C),
            Color(0xFFDC2626),
            Color(0xFFEF4444)
        )
    } else {
        listOf(
            Color(0xFF1E3A8A),
            Color(0xFF2563EB),
            Color(0xFF3B82F6),
            Color(0xFF60A5FA)
        )
    }

    // Parallax offset for decorative elements
    val parallaxOffset = (scrollOffset / 3f).coerceIn(0f, 100f)

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.md)
    ) {
        Card(
            modifier = Modifier
                .fillMaxWidth()
                .shadow(
                    elevation = TensorDesignTokens.CardElevation.Hero,
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
                    ambientColor = gradientColors[1].copy(alpha = 0.3f),
                    spotColor = gradientColors[1].copy(alpha = 0.3f)
                )
                .drawBehind {
                    // Animated border glow
                    val glowAlpha = 0.3f + (borderGlow * 0.3f)
                    drawRoundRect(
                        brush = Brush.linearGradient(gradientColors),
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
                        brush = Brush.linearGradient(
                            colors = gradientColors,
                            start = Offset(
                                sin(Math.toRadians(animatedOffset1.toDouble())).toFloat() * 500f,
                                0f
                            ),
                            end = Offset(
                                1000f + sin(Math.toRadians(animatedOffset2.toDouble())).toFloat() * 500f,
                                1000f
                            )
                        )
                    )
            ) {
                // Decorative elements with parallax
                Box(
                    modifier = Modifier
                        .size(200.dp)
                        .offset(x = (200 - parallaxOffset).dp, y = (-50 + parallaxOffset / 2).dp)
                        .blur(60.dp)
                        .background(
                            Color.White.copy(alpha = 0.12f),
                            CircleShape
                        )
                )
                Box(
                    modifier = Modifier
                        .size(150.dp)
                        .offset(x = (-50 + parallaxOffset / 2).dp, y = (150 - parallaxOffset / 3).dp)
                        .blur(50.dp)
                        .background(
                            Color.White.copy(alpha = 0.08f),
                            CircleShape
                        )
                )
                Box(
                    modifier = Modifier
                        .size(100.dp)
                        .offset(x = (280 - parallaxOffset / 4).dp, y = (200 + parallaxOffset / 4).dp)
                        .blur(40.dp)
                        .background(
                            Color.White.copy(alpha = 0.06f),
                            CircleShape
                        )
                )

                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(TensorDesignTokens.Spacing.xl)
                ) {
                    // Market Regime Badge
                    marketRegime?.let { regime ->
                        Surface(
                            shape = RoundedCornerShape(20.dp),
                            color = Color.White.copy(alpha = 0.2f),
                            modifier = Modifier.padding(bottom = TensorDesignTokens.Spacing.md)
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                // Pulsing indicator
                                val pulseScale by infiniteTransition.animateFloat(
                                    initialValue = 0.8f,
                                    targetValue = 1.2f,
                                    animationSpec = infiniteRepeatable(
                                        animation = tween(1000),
                                        repeatMode = RepeatMode.Reverse
                                    ),
                                    label = "pulse"
                                )
                                Box(
                                    modifier = Modifier
                                        .size(8.dp)
                                        .scale(pulseScale)
                                        .background(regime.color, CircleShape)
                                )
                                Text(
                                    text = regime.displayName,
                                    style = MaterialTheme.typography.labelMedium,
                                    color = Color.White,
                                    fontWeight = FontWeight.Medium
                                )
                            }
                        }
                    }

                    // Portfolio Value with rolling animation
                    Text(
                        text = "Portfolio Value",
                        style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.8f)
                    )
                    Spacer(modifier = Modifier.height(4.dp))

                    // Animated portfolio value
                    AnimatedPortfolioValue(
                        value = summary?.totalValue,
                        textColor = Color.White
                    )

                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xl))

                    // P&L Section
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        PremiumPnLColumn(
                            title = "Total Returns",
                            value = summary?.totalPnl,
                            percentage = summary?.totalPnlPercent
                        )
                        PremiumPnLColumn(
                            title = "Today",
                            value = summary?.dayPnl,
                            percentage = summary?.dayPnlPercent,
                            alignment = Alignment.End
                        )
                    }

                    // Glass Stats Row
                    if (summary != null && summary.holdingsCount > 0) {
                        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.lg))
                        GlassStatsRow(summary = summary)
                    }
                }
            }
        }
    }
}

@Composable
private fun AnimatedPortfolioValue(
    value: BigDecimal?,
    textColor: Color
) {
    var displayValue by remember { mutableStateOf(BigDecimal.ZERO) }
    val targetValue = value ?: BigDecimal.ZERO

    LaunchedEffect(targetValue) {
        val startValue = displayValue
        val steps = 30
        val stepDelay = TensorDesignTokens.Motion.counterAnimation.toLong() / steps

        repeat(steps) { step ->
            val progress = (step + 1).toFloat() / steps
            val eased = FastOutSlowInEasing.transform(progress)
            displayValue = startValue + (targetValue - startValue) * BigDecimal(eased.toDouble())
            delay(stepDelay)
        }
        displayValue = targetValue
    }

    Text(
        text = displayValue.formatIndianCurrency(),
        style = MaterialTheme.typography.displaySmall,
        fontWeight = FontWeight.Bold,
        color = textColor
    )
}

@Composable
private fun PremiumPnLColumn(
    title: String,
    value: BigDecimal?,
    percentage: BigDecimal?,
    alignment: Alignment.Horizontal = Alignment.Start
) {
    Column(horizontalAlignment = alignment) {
        Text(
            text = title,
            style = MaterialTheme.typography.bodySmall,
            color = Color.White.copy(alpha = 0.7f)
        )
        Spacer(modifier = Modifier.height(4.dp))
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            value?.let {
                val isPositive = it >= BigDecimal.ZERO
                Icon(
                    imageVector = if (isPositive) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                    tint = Color.White
                )
            }
            Text(
                text = value?.formatIndianCurrency() ?: "---",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.SemiBold,
                color = Color.White
            )
        }
        percentage?.let {
            Text(
                text = it.formatPercent(),
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.9f),
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
private fun GlassStatsRow(summary: PortfolioSummaryData) {
    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = Color.White.copy(alpha = 0.15f)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.SpaceAround
        ) {
            GlassStatItem(
                value = "${summary.holdingsCount}",
                label = "Holdings"
            )
            GlassDivider()
            GlassStatItem(
                value = summary.investedValue.formatIndianCurrency(compact = true),
                label = "Invested"
            )
            GlassDivider()
            GlassStatItem(
                value = summary.currentValue.formatIndianCurrency(compact = true),
                label = "Current"
            )
        }
    }
}

@Composable
private fun GlassStatItem(value: String, label: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = value,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
            color = Color.White
        )
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = Color.White.copy(alpha = 0.7f)
        )
    }
}

@Composable
private fun GlassDivider() {
    Box(
        modifier = Modifier
            .width(1.dp)
            .height(32.dp)
            .background(Color.White.copy(alpha = 0.3f))
    )
}

@Composable
private fun HeroCardSkeleton() {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(TensorDesignTokens.Motion.shimmer, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.md)
    ) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant
            )
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(220.dp)
                    .background(
                        brush = Brush.linearGradient(
                            colors = listOf(
                                MaterialTheme.colorScheme.surfaceVariant,
                                MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                MaterialTheme.colorScheme.surfaceVariant
                            ),
                            start = Offset(shimmerOffset - 500f, 0f),
                            end = Offset(shimmerOffset, 0f)
                        )
                    )
            )
        }
    }
}

// Premium Quick Actions with glass effect and animations
@Composable
private fun PremiumQuickActions(
    onOptimize: () -> Unit,
    onAddHolding: () -> Unit,
    onConnect: () -> Unit,
    onAnalyze: () -> Unit,
    optimizeBadge: Int = 0
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.xl)
    ) {
        LazyRow(
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            item {
                PremiumQuickActionPill(
                    icon = Icons.AutoMirrored.Filled.TrendingUp,
                    title = "Optimize",
                    gradientColors = listOf(Color(0xFF2563EB), Color(0xFF7C3AED)),
                    badge = optimizeBadge,
                    onClick = onOptimize
                )
            }
            item {
                PremiumQuickActionPill(
                    icon = Icons.Default.Add,
                    title = "Add",
                    gradientColors = listOf(Color(0xFF059669), Color(0xFF10B981)),
                    onClick = onAddHolding
                )
            }
            item {
                PremiumQuickActionPill(
                    icon = Icons.Default.Link,
                    title = "Connect",
                    gradientColors = listOf(Color(0xFF7C3AED), Color(0xFFA855F7)),
                    onClick = onConnect
                )
            }
            item {
                PremiumQuickActionPill(
                    icon = Icons.Default.Analytics,
                    title = "Analyze",
                    gradientColors = listOf(Color(0xFFF59E0B), Color(0xFFF97316)),
                    onClick = onAnalyze
                )
            }
        }
    }
}

@Composable
private fun PremiumQuickActionPill(
    icon: ImageVector,
    title: String,
    gradientColors: List<Color>,
    badge: Int = 0,
    onClick: () -> Unit
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.95f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "pillScale"
    )

    // Icon rotation on interaction
    val iconRotation by animateFloatAsState(
        targetValue = if (isPressed) 15f else 0f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "iconRotation"
    )

    Box {
        Surface(
            modifier = Modifier
                .scale(scale)
                .clickable(
                    interactionSource = interactionSource,
                    indication = null
                ) {
                    HapticUtils.lightTap(view)
                    onClick()
                },
            shape = RoundedCornerShape(50),
            color = Color.Transparent
        ) {
            Box(
                modifier = Modifier
                    .background(
                        brush = Brush.horizontalGradient(gradientColors),
                        shape = RoundedCornerShape(50)
                    )
                    .padding(horizontal = TensorDesignTokens.Spacing.md, vertical = TensorDesignTokens.Spacing.sm)
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xs)
                ) {
                    Box(
                        modifier = Modifier
                            .size(32.dp)
                            .background(Color.White.copy(alpha = 0.2f), CircleShape),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = icon,
                            contentDescription = title,
                            tint = Color.White,
                            modifier = Modifier
                                .size(18.dp)
                                .graphicsLayer { rotationZ = iconRotation }
                        )
                    }
                    Text(
                        text = title,
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                }
            }
        }

        // Badge
        if (badge > 0) {
            Surface(
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .offset(x = 4.dp, y = (-4).dp),
                shape = CircleShape,
                color = Color.White
            ) {
                Text(
                    text = badge.toString(),
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.Bold,
                    color = gradientColors[0],
                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                )
            }
        }
    }
}

@Composable
private fun PremiumSectionHeader(
    title: String,
    action: String? = null,
    onActionClick: () -> Unit = {}
) {
    val view = LocalView.current

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(top = TensorDesignTokens.Spacing.sm, bottom = TensorDesignTokens.Spacing.sm),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onBackground
        )
        action?.let {
            TextButton(
                onClick = {
                    HapticUtils.lightTap(view)
                    onActionClick()
                }
            ) {
                Text(
                    text = it,
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary
                )
                Icon(
                    imageVector = Icons.Default.ChevronRight,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                    tint = MaterialTheme.colorScheme.primary
                )
            }
        }
    }
}

@Composable
private fun PremiumMarketInsights() {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.md)
    ) {
        Text(
            text = "Market Insights",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = TensorDesignTokens.Spacing.sm)
        )

        LazyRow(
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            item {
                PremiumInsightCard(
                    icon = Icons.Default.Lightbulb,
                    title = "Start Small",
                    description = "Begin with blue-chip stocks for stability.",
                    gradientColors = listOf(Color(0xFF0EA5E9), Color(0xFF06B6D4))
                )
            }
            item {
                PremiumInsightCard(
                    icon = Icons.Default.Diversity3,
                    title = "Diversify",
                    description = "Spread investments across sectors.",
                    gradientColors = listOf(Color(0xFF8B5CF6), Color(0xFFA855F7))
                )
            }
            item {
                PremiumInsightCard(
                    icon = Icons.Default.Timeline,
                    title = "Stay Consistent",
                    description = "Regular investing beats timing.",
                    gradientColors = listOf(Color(0xFF10B981), Color(0xFF34D399))
                )
            }
        }
    }
}

@Composable
private fun PremiumInsightCard(
    icon: ImageVector,
    title: String,
    description: String,
    gradientColors: List<Color>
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
        label = "insightScale"
    )

    GlassmorphismCard(
        modifier = Modifier
            .width(200.dp)
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
            },
        cornerRadius = TensorDesignTokens.Radius.lg
    ) {
        Row(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .background(
                        brush = Brush.linearGradient(gradientColors),
                        shape = RoundedCornerShape(TensorDesignTokens.Radius.md)
                    ),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(22.dp)
                )
            }
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = description,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PremiumEmptyState(
    onAddHolding: () -> Unit,
    onConnectBroker: () -> Unit
) {
    val view = LocalView.current

    // Animated background circles
    val infiniteTransition = rememberInfiniteTransition(label = "emptyState")
    val circleScale by infiniteTransition.animateFloat(
        initialValue = 0.9f,
        targetValue = 1.1f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "circleScale"
    )

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(top = TensorDesignTokens.Spacing.xl, bottom = TensorDesignTokens.Spacing.xxl),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Animated illustration
        Box(
            modifier = Modifier
                .size(160.dp),
            contentAlignment = Alignment.Center
        ) {
            // Outer ring
            Box(
                modifier = Modifier
                    .size(140.dp)
                    .scale(circleScale)
                    .background(
                        MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.2f),
                        CircleShape
                    )
            )
            // Middle ring
            Box(
                modifier = Modifier
                    .size(110.dp)
                    .scale(1.05f + (1f - circleScale) * 0.5f)
                    .background(
                        MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f),
                        CircleShape
                    )
            )
            // Icon container
            Box(
                modifier = Modifier
                    .size(80.dp)
                    .background(
                        brush = Brush.linearGradient(
                            listOf(
                                MaterialTheme.colorScheme.primary,
                                MaterialTheme.colorScheme.primary.copy(alpha = 0.8f)
                            )
                        ),
                        RoundedCornerShape(24.dp)
                    ),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Outlined.AccountBalance,
                    contentDescription = null,
                    modifier = Modifier.size(40.dp),
                    tint = Color.White
                )
            }
        }

        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xl))

        Text(
            text = "Build Your Portfolio",
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center
        )

        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

        Text(
            text = "Start your investment journey by adding your first holding",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(horizontal = TensorDesignTokens.Spacing.xxl)
        )

        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xxl))

        // Primary CTA with gradient
        Button(
            onClick = {
                HapticUtils.mediumImpact(view)
                onAddHolding()
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.primary
            )
        ) {
            Icon(
                imageVector = Icons.Default.Add,
                contentDescription = null,
                modifier = Modifier.size(20.dp)
            )
            Spacer(modifier = Modifier.width(TensorDesignTokens.Spacing.sm))
            Text(
                text = "Add Your First Holding",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )
        }

        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

        // Secondary CTA
        OutlinedButton(
            onClick = {
                HapticUtils.lightTap(view)
                onConnectBroker()
            },
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
            border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.outline)
        ) {
            Icon(
                imageVector = Icons.Default.Link,
                contentDescription = null,
                modifier = Modifier.size(20.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.width(TensorDesignTokens.Spacing.sm))
            Text(
                text = "Connect Brokerage Account",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
    }
}

// Premium Holding Card with swipe actions
@Composable
private fun PremiumHoldingCard(
    holding: Holding,
    onClick: () -> Unit,
    onBuy: () -> Unit,
    onSell: () -> Unit
) {
    val view = LocalView.current
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity
    val pnl = currentValue - investedValue
    val pnlPercent = if (investedValue > BigDecimal.ZERO) {
        ((holding.currentPrice ?: holding.averageCost) - holding.averageCost) / holding.averageCost * BigDecimal(100)
    } else BigDecimal.ZERO
    val isPositive = pnl >= BigDecimal.ZERO

    HoldingSwipeableCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.sm),
        onBuy = onBuy,
        onSell = onSell
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clickable {
                    HapticUtils.lightTap(view)
                    onClick()
                }
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Stock Avatar
                StockAvatar(
                    symbol = holding.symbol,
                    size = AvatarSize.Large,
                    isPositive = isPositive,
                    showTrendIndicator = true
                )

                Column {
                    Text(
                        text = holding.symbol,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "${holding.quantity} shares",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Column(horizontalAlignment = Alignment.End) {
                Text(
                    text = currentValue.formatIndianCurrency(),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Surface(
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.sm),
                    color = if (isPositive) Color(0xFF22C55E).copy(alpha = 0.1f)
                           else Color(0xFFEF4444).copy(alpha = 0.1f)
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(2.dp)
                    ) {
                        Icon(
                            imageVector = if (isPositive) Icons.Default.ArrowUpward else Icons.Default.ArrowDownward,
                            contentDescription = null,
                            modifier = Modifier.size(12.dp),
                            tint = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                        )
                        Text(
                            text = pnlPercent.formatPercent(),
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Medium,
                            color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun HoldingCardSkeleton() {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(TensorDesignTokens.Motion.shimmer, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.sm),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                ShimmerBox(
                    modifier = Modifier.size(48.dp),
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
                    shimmerOffset = shimmerOffset
                )
                Column {
                    ShimmerBox(
                        modifier = Modifier.size(80.dp, 16.dp),
                        shimmerOffset = shimmerOffset
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    ShimmerBox(
                        modifier = Modifier.size(50.dp, 12.dp),
                        shimmerOffset = shimmerOffset
                    )
                }
            }
            Column(horizontalAlignment = Alignment.End) {
                ShimmerBox(
                    modifier = Modifier.size(90.dp, 16.dp),
                    shimmerOffset = shimmerOffset
                )
                Spacer(modifier = Modifier.height(4.dp))
                ShimmerBox(
                    modifier = Modifier.size(60.dp, 20.dp),
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.sm),
                    shimmerOffset = shimmerOffset
                )
            }
        }
    }
}

@Composable
private fun PremiumTopMovers(
    topGainer: HoldingSummaryData?,
    topLoser: HoldingSummaryData?
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(vertical = TensorDesignTokens.Spacing.md)
    ) {
        Text(
            text = "Today's Movers",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = TensorDesignTokens.Spacing.sm)
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            topGainer?.let { gainer ->
                PremiumMoverCard(
                    modifier = Modifier.weight(1f),
                    symbol = gainer.symbol,
                    change = gainer.dayChangePercent,
                    isGainer = true
                )
            }
            topLoser?.let { loser ->
                PremiumMoverCard(
                    modifier = Modifier.weight(1f),
                    symbol = loser.symbol,
                    change = loser.dayChangePercent,
                    isGainer = false
                )
            }
        }
    }
}

@Composable
private fun PremiumMoverCard(
    modifier: Modifier = Modifier,
    symbol: String,
    change: BigDecimal,
    isGainer: Boolean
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
        label = "moverScale"
    )

    val backgroundColor = if (isGainer) Color(0xFF22C55E) else Color(0xFFEF4444)

    GlassmorphismCard(
        modifier = modifier
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
            },
        cornerRadius = TensorDesignTokens.Radius.lg
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                Icon(
                    imageVector = if (isGainer) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                    tint = backgroundColor
                )
                Text(
                    text = if (isGainer) "Top Gainer" else "Top Loser",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                StockAvatar(
                    symbol = symbol,
                    size = AvatarSize.Small,
                    isPositive = isGainer
                )
                Column {
                    Text(
                        text = symbol,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = change.formatPercent(),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                        color = backgroundColor
                    )
                }
            }
        }
    }
}

@Composable
private fun PremiumAlertCard(notification: AppNotificationData) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.98f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "alertScale"
    )

    GlassmorphismCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .padding(bottom = TensorDesignTokens.Spacing.sm)
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
            },
        cornerRadius = TensorDesignTokens.Radius.lg
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
            verticalAlignment = Alignment.Top
        ) {
            val (iconColor, bgColor) = when (notification.type) {
                "trade" -> Pair(Color(0xFF2563EB), Color(0xFF2563EB).copy(alpha = 0.1f))
                "alert" -> Pair(Color(0xFFF59E0B), Color(0xFFF59E0B).copy(alpha = 0.1f))
                else -> Pair(MaterialTheme.colorScheme.primary, MaterialTheme.colorScheme.primaryContainer)
            }

            Box(
                modifier = Modifier
                    .size(40.dp)
                    .background(bgColor, RoundedCornerShape(TensorDesignTokens.Radius.md)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = when (notification.type) {
                        "trade" -> Icons.Default.SwapHoriz
                        "alert" -> Icons.Default.Warning
                        else -> Icons.Default.Notifications
                    },
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = iconColor
                )
            }

            Column(modifier = Modifier.weight(1f)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = notification.title,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    if (!notification.isRead) {
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .background(MaterialTheme.colorScheme.primary, CircleShape)
                        )
                    }
                }
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = notification.body,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = notification.createdAt,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
                )
            }
        }
    }
}

@Composable
private fun ShimmerBox(
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(4.dp),
    shimmerOffset: Float = 0f
) {
    Box(
        modifier = modifier
            .clip(shape)
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(
                        MaterialTheme.colorScheme.surfaceVariant,
                        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                        MaterialTheme.colorScheme.surfaceVariant
                    ),
                    start = Offset(shimmerOffset - 500f, 0f),
                    end = Offset(shimmerOffset, 0f)
                )
            )
    )
}

private fun getGreeting(): String {
    val hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
    return when {
        hour < 12 -> "Good morning"
        hour < 17 -> "Good afternoon"
        else -> "Good evening"
    }
}

// Data classes
data class MarketRegimeData(
    val regime: String,
    val displayName: String,
    val color: Color,
    val confidence: BigDecimal,
    val niftyValue: BigDecimal,
    val niftyChange: BigDecimal,
    val indiaVix: BigDecimal
)

data class PortfolioSummaryData(
    val totalValue: BigDecimal,
    val totalPnl: BigDecimal,
    val totalPnlPercent: BigDecimal?,
    val dayPnl: BigDecimal,
    val dayPnlPercent: BigDecimal?,
    val holdingsCount: Int,
    val investedValue: BigDecimal,
    val currentValue: BigDecimal,
    val topGainer: HoldingSummaryData?,
    val topLoser: HoldingSummaryData?
)

data class HoldingSummaryData(
    val symbol: String,
    val dayChangePercent: BigDecimal
)

data class AppNotificationData(
    val id: String,
    val title: String,
    val body: String,
    val type: String,
    val isRead: Boolean,
    val createdAt: String
)
