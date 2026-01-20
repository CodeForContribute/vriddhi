package com.tensorportfolio.presentation.screens.portfolio

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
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
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatDate
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.TaxLot
import com.tensorportfolio.presentation.components.charts.InteractiveSparklineChart
import com.tensorportfolio.presentation.components.charts.SparklinePoint
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import kotlin.math.abs

enum class ChartPeriod(val label: String, val days: Int) {
    ONE_DAY("1D", 1),
    ONE_WEEK("1W", 7),
    ONE_MONTH("1M", 30),
    THREE_MONTHS("3M", 90),
    ONE_YEAR("1Y", 365)
}

enum class ChartType { LINE, CANDLESTICK }

/**
 * Premium HoldingDetailScreen with enhanced animations, glassmorphism, and premium interactions
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HoldingDetailScreen(
    holdingId: String,
    viewModel: HoldingDetailViewModel = koinViewModel(),
    onNavigateBack: () -> Unit = {},
    onBuy: (symbol: String) -> Unit = {},
    onSell: (symbol: String) -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()
    var selectedPeriod by remember { mutableStateOf(ChartPeriod.ONE_MONTH) }
    var selectedChartPoint by remember { mutableStateOf<SparklinePoint?>(null) }
    var chartType by remember { mutableStateOf(ChartType.LINE) }

    LaunchedEffect(holdingId) {
        viewModel.loadHoldingById(holdingId)
    }

    // Premium loading state
    if (uiState.isLoading && uiState.holding == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Animated loading indicator
                val infiniteTransition = rememberInfiniteTransition(label = "loading")
                val rotation by infiniteTransition.animateFloat(
                    initialValue = 0f,
                    targetValue = 360f,
                    animationSpec = infiniteRepeatable(
                        animation = tween(1200, easing = LinearEasing),
                        repeatMode = RepeatMode.Restart
                    ),
                    label = "rotation"
                )

                CircularProgressIndicator(
                    modifier = Modifier.size(48.dp),
                    strokeWidth = 3.dp,
                    color = MaterialTheme.colorScheme.primary
                )

                Text(
                    text = "Loading holding details...",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
        return
    }

    if (uiState.errorMessage != null && uiState.holding == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Icon(
                    imageVector = Icons.Outlined.Error,
                    contentDescription = null,
                    modifier = Modifier.size(64.dp),
                    tint = MaterialTheme.colorScheme.error.copy(alpha = 0.7f)
                )
                Text(
                    text = uiState.errorMessage ?: "Error loading holding",
                    color = MaterialTheme.colorScheme.error
                )
                GradientButton(
                    text = "Go Back",
                    onClick = onNavigateBack,
                    gradientColors = listOf(
                        MaterialTheme.colorScheme.primary,
                        MaterialTheme.colorScheme.secondary
                    )
                )
            }
        }
        return
    }

    val holding = uiState.holding ?: return

    HoldingDetailContent(
        holding = holding,
        uiState = uiState,
        selectedPeriod = selectedPeriod,
        selectedChartPoint = selectedChartPoint,
        chartType = chartType,
        onPeriodChange = { selectedPeriod = it },
        onPointSelected = { selectedChartPoint = it },
        onChartTypeChange = { chartType = it },
        onNavigateBack = onNavigateBack,
        onBuy = { onBuy(holding.symbol) },
        onSell = { onSell(holding.symbol) }
    )
}

/**
 * HoldingDetailScreen that accepts a Holding object directly.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HoldingDetailScreen(
    holding: Holding,
    viewModel: HoldingDetailViewModel = koinViewModel(),
    onNavigateBack: () -> Unit = {},
    onBuy: () -> Unit = {},
    onSell: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()
    var selectedPeriod by remember { mutableStateOf(ChartPeriod.ONE_MONTH) }
    var selectedChartPoint by remember { mutableStateOf<SparklinePoint?>(null) }
    var chartType by remember { mutableStateOf(ChartType.LINE) }

    LaunchedEffect(holding.id) {
        holding.id?.let { viewModel.loadHoldingDetails(it, holding.symbol) }
    }

    HoldingDetailContent(
        holding = holding,
        uiState = uiState,
        selectedPeriod = selectedPeriod,
        selectedChartPoint = selectedChartPoint,
        chartType = chartType,
        onPeriodChange = { selectedPeriod = it },
        onPointSelected = { selectedChartPoint = it },
        onChartTypeChange = { chartType = it },
        onNavigateBack = onNavigateBack,
        onBuy = onBuy,
        onSell = onSell
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun HoldingDetailContent(
    holding: Holding,
    uiState: HoldingDetailUiState,
    selectedPeriod: ChartPeriod,
    selectedChartPoint: SparklinePoint?,
    chartType: ChartType,
    onPeriodChange: (ChartPeriod) -> Unit,
    onPointSelected: (SparklinePoint?) -> Unit,
    onChartTypeChange: (ChartType) -> Unit,
    onNavigateBack: () -> Unit,
    onBuy: () -> Unit,
    onSell: () -> Unit
) {
    val view = LocalView.current

    // Staggered reveal animation
    var isVisible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        isVisible = true
    }

    Scaffold(
        topBar = {
            PremiumDetailTopBar(
                holding = holding,
                onNavigateBack = {
                    HapticUtils.lightTap(view)
                    onNavigateBack()
                }
            )
        },
        bottomBar = {
            PremiumTradeBottomBar(onBuy = onBuy, onSell = onSell)
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(bottom = 100.dp)
        ) {
            // Hero Header Card with staggered animation
            item {
                AnimatedVisibility(
                    visible = isVisible,
                    enter = fadeIn(animationSpec = tween(300)) +
                            slideInVertically(
                                initialOffsetY = { 50 },
                                animationSpec = tween(300, easing = FastOutSlowInEasing)
                            )
                ) {
                    PremiumHoldingHeroCard(
                        holding = holding,
                        selectedPoint = selectedChartPoint
                    )
                }
            }

            // Enhanced Chart Section
            item {
                AnimatedVisibility(
                    visible = isVisible,
                    enter = fadeIn(animationSpec = tween(300, delayMillis = 100)) +
                            slideInVertically(
                                initialOffsetY = { 50 },
                                animationSpec = tween(300, delayMillis = 100, easing = FastOutSlowInEasing)
                            )
                ) {
                    PremiumChartSection(
                        holding = holding,
                        selectedPeriod = selectedPeriod,
                        chartType = chartType,
                        onPeriodChange = onPeriodChange,
                        onChartTypeChange = onChartTypeChange,
                        onPointSelected = onPointSelected
                    )
                }
            }

            // Key Metrics
            item {
                AnimatedVisibility(
                    visible = isVisible,
                    enter = fadeIn(animationSpec = tween(300, delayMillis = 200)) +
                            slideInVertically(
                                initialOffsetY = { 50 },
                                animationSpec = tween(300, delayMillis = 200, easing = FastOutSlowInEasing)
                            )
                ) {
                    PremiumKeyMetricsCard(
                        holding = holding,
                        portfolioWeight = uiState.portfolioWeight,
                        avgHoldingPeriod = uiState.avgHoldingPeriod
                    )
                }
            }

            // Position Summary with animated counters
            item {
                AnimatedVisibility(
                    visible = isVisible,
                    enter = fadeIn(animationSpec = tween(300, delayMillis = 300)) +
                            slideInVertically(
                                initialOffsetY = { 50 },
                                animationSpec = tween(300, delayMillis = 300, easing = FastOutSlowInEasing)
                            )
                ) {
                    PremiumPositionSummaryCard(holding = holding)
                }
            }

            // Tax Lots Timeline Section
            item {
                AnimatedVisibility(
                    visible = isVisible,
                    enter = fadeIn(animationSpec = tween(300, delayMillis = 400))
                ) {
                    SectionHeader(
                        title = "Tax Lots Timeline",
                        subtitle = "${uiState.taxLots.size} lots"
                    )
                }
            }

            if (uiState.isLoading) {
                items(3) { index ->
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(animationSpec = tween(300, delayMillis = 450 + (index * 50)))
                    ) {
                        ShimmerListItem(modifier = Modifier.padding(horizontal = 16.dp))
                    }
                }
            } else if (uiState.taxLots.isEmpty()) {
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(animationSpec = tween(300, delayMillis = 450))
                    ) {
                        PremiumEmptyTaxLotsState(
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            } else {
                itemsIndexed(uiState.taxLots) { index, taxLot ->
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(animationSpec = tween(300, delayMillis = 450 + (index * 50))) +
                                slideInHorizontally(
                                    initialOffsetX = { 100 },
                                    animationSpec = tween(300, delayMillis = 450 + (index * 50))
                                )
                    ) {
                        PremiumTaxLotTimelineCard(
                            taxLot = taxLot,
                            isFirst = index == 0,
                            isLast = index == uiState.taxLots.lastIndex,
                            modifier = Modifier.padding(horizontal = 16.dp)
                        )
                    }
                }
            }

            // Tax Impact Section
            if (uiState.taxLots.isNotEmpty()) {
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(animationSpec = tween(300, delayMillis = 500 + (uiState.taxLots.size * 50))) +
                                slideInVertically(
                                    initialOffsetY = { 50 },
                                    animationSpec = tween(300, delayMillis = 500 + (uiState.taxLots.size * 50))
                                )
                    ) {
                        PremiumTaxImpactCard(
                            taxLots = uiState.taxLots,
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumDetailTopBar(
    holding: Holding,
    onNavigateBack: () -> Unit
) {
    val view = LocalView.current

    TopAppBar(
        title = {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                StockAvatar(
                    symbol = holding.symbol,
                    size = AvatarSize.Small
                )
                Column {
                    Text(
                        text = holding.symbol,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    holding.name?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        },
        navigationIcon = {
            IconButton(onClick = onNavigateBack) {
                Icon(
                    Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "Back"
                )
            }
        },
        actions = {
            // Alert button
            IconButton(onClick = {
                HapticUtils.lightTap(view)
            }) {
                Icon(
                    Icons.Outlined.Notifications,
                    contentDescription = "Set Alert"
                )
            }
            // More options
            IconButton(onClick = {
                HapticUtils.lightTap(view)
            }) {
                Icon(Icons.Default.MoreVert, contentDescription = "More")
            }
        },
        colors = TopAppBarDefaults.topAppBarColors(
            containerColor = Color.Transparent
        )
    )
}

@Composable
private fun PremiumHoldingHeroCard(
    holding: Holding,
    selectedPoint: SparklinePoint?
) {
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity
    val totalPnl = currentValue - investedValue
    val totalPnlPercent = if (investedValue > BigDecimal.ZERO) {
        totalPnl / investedValue * BigDecimal(100)
    } else BigDecimal.ZERO
    val isPositive = totalPnl >= BigDecimal.ZERO

    // Animated border glow
    val infiniteTransition = rememberInfiniteTransition(label = "heroGlow")
    val borderAlpha by infiniteTransition.animateFloat(
        initialValue = 0.3f,
        targetValue = 0.6f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "borderAlpha"
    )

    // Animated mesh gradient offsets
    val meshOffset1 by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 200f,
        animationSpec = infiniteRepeatable(
            animation = tween(8000, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "meshOffset1"
    )

    val meshOffset2 by infiniteTransition.animateFloat(
        initialValue = 200f,
        targetValue = 0f,
        animationSpec = infiniteRepeatable(
            animation = tween(10000, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "meshOffset2"
    )

    val accentColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp)
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Hero,
                shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
                ambientColor = accentColor.copy(alpha = 0.2f),
                spotColor = accentColor.copy(alpha = 0.3f)
            ),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.xl),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    brush = Brush.linearGradient(
                        colors = if (isPositive) TensorGradients.SuccessGradient
                                else TensorGradients.DangerGradient,
                        start = Offset(meshOffset1, 0f),
                        end = Offset(500f + meshOffset2, 300f)
                    )
                )
        ) {
            // Animated decorative circles
            Box(
                modifier = Modifier
                    .size(160.dp)
                    .offset(x = (-40 + meshOffset1 * 0.1f).dp, y = (-40).dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.08f))
            )
            Box(
                modifier = Modifier
                    .size(100.dp)
                    .align(Alignment.BottomEnd)
                    .offset(x = (40 - meshOffset2 * 0.05f).dp, y = (40).dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.05f))
            )

            // Animated border glow
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .matchParentSize()
                    .background(
                        brush = Brush.linearGradient(
                            colors = listOf(
                                Color.White.copy(alpha = borderAlpha * 0.3f),
                                Color.Transparent,
                                Color.White.copy(alpha = borderAlpha * 0.2f)
                            )
                        ),
                        shape = RoundedCornerShape(TensorDesignTokens.Radius.xl)
                    )
            )

            Column(
                modifier = Modifier.padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Stock Info Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Column {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(12.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            StockAvatar(
                                symbol = holding.symbol,
                                size = AvatarSize.Large
                            )
                            Column {
                                Text(
                                    text = holding.symbol,
                                    style = MaterialTheme.typography.headlineMedium,
                                    fontWeight = FontWeight.Bold,
                                    color = Color.White
                                )
                                holding.name?.let {
                                    Text(
                                        text = it,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = Color.White.copy(alpha = 0.8f)
                                    )
                                }
                            }
                        }

                        holding.sector?.let { sector ->
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = Color.White.copy(alpha = 0.15f),
                                modifier = Modifier.padding(top = 12.dp)
                            ) {
                                Text(
                                    text = sector,
                                    style = MaterialTheme.typography.labelSmall,
                                    color = Color.White,
                                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp)
                                )
                            }
                        }
                    }

                    // Current Price with animation
                    Column(horizontalAlignment = Alignment.End) {
                        val displayPrice = selectedPoint?.value ?: holding.currentPrice
                        displayPrice?.let { price ->
                            AnimatedCurrency(
                                amount = price,
                                style = MaterialTheme.typography.headlineMedium,
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                        }
                        holding.dayChange?.let { dayChange ->
                            holding.dayChangePercent?.let { dayChangePct ->
                                Row(
                                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Icon(
                                        imageVector = if (dayChange >= BigDecimal.ZERO)
                                            Icons.Default.ArrowUpward else Icons.Default.ArrowDownward,
                                        contentDescription = null,
                                        modifier = Modifier.size(16.dp),
                                        tint = Color.White
                                    )
                                    Text(
                                        text = "${dayChange.formatIndianCurrency()} (${dayChangePct.formatPercent()})",
                                        style = MaterialTheme.typography.labelMedium,
                                        color = Color.White
                                    )
                                }
                            }
                        }
                    }
                }

                // Glass stats row
                GlassmorphismCard(
                    modifier = Modifier.fillMaxWidth(),
                    backgroundColor = Color.White.copy(alpha = 0.1f),
                    borderColor = Color.White.copy(alpha = 0.2f)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        horizontalArrangement = Arrangement.SpaceEvenly
                    ) {
                        HeroStatItem(
                            label = "Total P&L",
                            value = totalPnl.formatIndianCurrency(),
                            subValue = totalPnlPercent.formatPercent(),
                            isPositive = isPositive
                        )

                        Box(
                            modifier = Modifier
                                .width(1.dp)
                                .height(48.dp)
                                .background(Color.White.copy(alpha = 0.2f))
                        )

                        HeroStatItem(
                            label = "Current Value",
                            value = currentValue.formatIndianCurrency(compact = true),
                            subValue = "${holding.quantity.formatQuantity()} shares"
                        )

                        Box(
                            modifier = Modifier
                                .width(1.dp)
                                .height(48.dp)
                                .background(Color.White.copy(alpha = 0.2f))
                        )

                        HeroStatItem(
                            label = "Invested",
                            value = investedValue.formatIndianCurrency(compact = true),
                            subValue = "@${holding.averageCost.formatIndianCurrency()}"
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun HeroStatItem(
    label: String,
    value: String,
    subValue: String,
    isPositive: Boolean? = null
) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = Color.White.copy(alpha = 0.7f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            color = Color.White
        )
        Text(
            text = subValue,
            style = MaterialTheme.typography.labelSmall,
            color = when {
                isPositive == true -> Color(0xFF86EFAC)
                isPositive == false -> Color(0xFFFCA5A5)
                else -> Color.White.copy(alpha = 0.7f)
            }
        )
    }
}

@Composable
private fun PremiumChartSection(
    holding: Holding,
    selectedPeriod: ChartPeriod,
    chartType: ChartType,
    onPeriodChange: (ChartPeriod) -> Unit,
    onChartTypeChange: (ChartType) -> Unit,
    onPointSelected: (SparklinePoint?) -> Unit
) {
    val view = LocalView.current

    // Generate chart data with OHLC for candlestick
    val chartData = remember(holding.currentPrice, selectedPeriod) {
        val basePrice = holding.currentPrice?.toDouble() ?: 100.0
        val variance = basePrice * 0.05
        val points = selectedPeriod.days.coerceAtMost(100)

        (0 until points).map { index ->
            val randomVariation = (Math.random() - 0.5) * 2 * variance
            val trendFactor = (index.toDouble() / points) * variance * 0.5
            SparklinePoint(
                value = BigDecimal.valueOf(basePrice + randomVariation + trendFactor),
                label = "Day ${index + 1}"
            )
        }
    }

    // Generate volume data
    val volumeData = remember(selectedPeriod) {
        val points = selectedPeriod.days.coerceAtMost(100)
        (0 until points).map { (Math.random() * 100).toFloat() }
    }

    val isPositive = (chartData.lastOrNull()?.value ?: BigDecimal.ZERO) >=
                    (chartData.firstOrNull()?.value ?: BigDecimal.ZERO)

    GlassmorphismCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        backgroundColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.9f),
        borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Header with chart type toggle
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Price Chart",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )

                // Chart type toggle
                Row(
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    PremiumChartTypeButton(
                        icon = Icons.Default.ShowChart,
                        isSelected = chartType == ChartType.LINE,
                        onClick = {
                            HapticUtils.selection(view)
                            onChartTypeChange(ChartType.LINE)
                        }
                    )
                    PremiumChartTypeButton(
                        icon = Icons.Default.CandlestickChart,
                        isSelected = chartType == ChartType.CANDLESTICK,
                        onClick = {
                            HapticUtils.selection(view)
                            onChartTypeChange(ChartType.CANDLESTICK)
                        }
                    )
                }
            }

            // Period Selector
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                ChartPeriod.entries.forEach { period ->
                    PremiumPeriodChip(
                        label = period.label,
                        isSelected = period == selectedPeriod,
                        onClick = {
                            HapticUtils.selection(view)
                            onPeriodChange(period)
                        }
                    )
                }
            }

            // Chart with crosshair
            Box(modifier = Modifier.fillMaxWidth()) {
                when (chartType) {
                    ChartType.LINE -> {
                        InteractiveSparklineChart(
                            data = chartData,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(180.dp),
                            positiveColor = Color(0xFF22C55E),
                            negativeColor = Color(0xFFEF4444),
                            onPointSelected = onPointSelected
                        )
                    }
                    ChartType.CANDLESTICK -> {
                        PremiumCandlestickChart(
                            data = chartData,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(180.dp)
                        )
                    }
                }
            }

            // Volume bars
            VolumeChart(
                data = volumeData,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(40.dp),
                accentColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
            )
        }
    }
}

@Composable
private fun PremiumChartTypeButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.9f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessHigh),
        label = "scale"
    )

    Surface(
        modifier = Modifier
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                onClick = onClick
            ),
        shape = RoundedCornerShape(8.dp),
        color = if (isSelected) MaterialTheme.colorScheme.primary
               else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            modifier = Modifier.padding(8.dp),
            tint = if (isSelected) Color.White
                   else MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun PremiumPeriodChip(
    label: String,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.95f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessHigh),
        label = "scale"
    )

    val backgroundColor by animateColorAsState(
        targetValue = if (isSelected) MaterialTheme.colorScheme.primary
                     else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        animationSpec = tween(200),
        label = "bgColor"
    )

    Surface(
        modifier = Modifier
            .scale(scale)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                onClick = onClick
            ),
        shape = RoundedCornerShape(20.dp),
        color = backgroundColor
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
            color = if (isSelected) Color.White
                   else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
        )
    }
}

@Composable
private fun PremiumCandlestickChart(
    data: List<SparklinePoint>,
    modifier: Modifier = Modifier
) {
    val primaryColor = MaterialTheme.colorScheme.primary

    Canvas(modifier = modifier) {
        if (data.isEmpty()) return@Canvas

        val minValue = data.minOfOrNull { it.value.toFloat() } ?: 0f
        val maxValue = data.maxOfOrNull { it.value.toFloat() } ?: 100f
        val valueRange = maxValue - minValue

        val candleWidth = size.width / data.size * 0.6f
        val spacing = size.width / data.size

        data.forEachIndexed { index, point ->
            val x = index * spacing + spacing / 2
            val value = point.value.toFloat()

            // Simulate OHLC with small variations
            val open = value * (1 - 0.01f * (Math.random().toFloat() - 0.5f))
            val close = value
            val high = maxOf(open, close) * (1 + 0.005f * Math.random().toFloat())
            val low = minOf(open, close) * (1 - 0.005f * Math.random().toFloat())

            val isGreen = close >= open
            val color = if (isGreen) Color(0xFF22C55E) else Color(0xFFEF4444)

            // Wick (high-low line)
            val highY = size.height - ((high - minValue) / valueRange * size.height)
            val lowY = size.height - ((low - minValue) / valueRange * size.height)
            drawLine(
                color = color,
                start = Offset(x, highY),
                end = Offset(x, lowY),
                strokeWidth = 1.dp.toPx()
            )

            // Body (open-close rectangle)
            val openY = size.height - ((open - minValue) / valueRange * size.height)
            val closeY = size.height - ((close - minValue) / valueRange * size.height)
            val bodyTop = minOf(openY, closeY)
            val bodyHeight = abs(openY - closeY).coerceAtLeast(1.dp.toPx())

            drawRect(
                color = color,
                topLeft = Offset(x - candleWidth / 2, bodyTop),
                size = Size(candleWidth, bodyHeight)
            )
        }
    }
}

@Composable
private fun VolumeChart(
    data: List<Float>,
    modifier: Modifier = Modifier,
    accentColor: Color
) {
    Canvas(modifier = modifier) {
        if (data.isEmpty()) return@Canvas

        val maxVolume = data.maxOrNull() ?: 100f
        val barWidth = size.width / data.size * 0.7f
        val spacing = size.width / data.size

        data.forEachIndexed { index, volume ->
            val x = index * spacing + spacing / 2 - barWidth / 2
            val barHeight = (volume / maxVolume) * size.height
            val y = size.height - barHeight

            drawRect(
                color = accentColor.copy(alpha = 0.3f),
                topLeft = Offset(x, y),
                size = Size(barWidth, barHeight)
            )
        }
    }
}

@Composable
private fun PremiumKeyMetricsCard(
    holding: Holding,
    portfolioWeight: BigDecimal?,
    avgHoldingPeriod: String?
) {
    val view = LocalView.current

    GlassmorphismCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        backgroundColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.9f),
        borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                CardSectionHeader(
                    title = "Key Metrics",
                    icon = Icons.Default.Analytics
                )

                // Add Alert button
                Surface(
                    modifier = Modifier.clickable {
                        HapticUtils.lightTap(view)
                    },
                    shape = RoundedCornerShape(20.dp),
                    color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f)
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.NotificationAdd,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Text(
                            text = "Add Alert",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                PremiumMetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.PieChart,
                    title = "Portfolio Weight",
                    value = portfolioWeight?.formatPercent() ?: "-",
                    comparison = "vs avg"
                )
                PremiumMetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.CalendarMonth,
                    title = "Holding Period",
                    value = avgHoldingPeriod ?: "-",
                    comparison = null
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                PremiumMetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.AutoMirrored.Filled.TrendingUp,
                    title = "52W High",
                    value = holding.fiftyTwoWeekHigh?.formatIndianCurrency() ?: "-",
                    valueColor = Color(0xFF22C55E),
                    comparison = holding.currentPrice?.let { current ->
                        holding.fiftyTwoWeekHigh?.let { high ->
                            val diff = ((current - high) / high * BigDecimal(100))
                            "${diff.formatPercent()} from high"
                        }
                    }
                )
                PremiumMetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.AutoMirrored.Filled.TrendingDown,
                    title = "52W Low",
                    value = holding.fiftyTwoWeekLow?.formatIndianCurrency() ?: "-",
                    valueColor = Color(0xFFEF4444),
                    comparison = holding.currentPrice?.let { current ->
                        holding.fiftyTwoWeekLow?.let { low ->
                            val diff = ((current - low) / low * BigDecimal(100))
                            "+${diff.formatPercent()} from low"
                        }
                    }
                )
            }
        }
    }
}

@Composable
private fun PremiumMetricChip(
    modifier: Modifier = Modifier,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    value: String,
    valueColor: Color = MaterialTheme.colorScheme.onSurface,
    comparison: String? = null
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.97f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessHigh),
        label = "scale"
    )

    Surface(
        modifier = modifier.scale(scale),
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.1f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp)
                )
            }
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = value,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = valueColor
                )
                comparison?.let {
                    Text(
                        text = it,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
                    )
                }
            }
        }
    }
}

@Composable
private fun PremiumPositionSummaryCard(holding: Holding) {
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity

    // Animated counters
    var animationPlayed by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { animationPlayed = true }

    GlassmorphismCard(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        backgroundColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.9f),
        borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            CardSectionHeader(
                title = "Position Details",
                icon = Icons.Default.AccountBalance
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                AnimatedPositionMetric(
                    title = "Quantity",
                    value = holding.quantity,
                    formatter = { it.formatQuantity() },
                    animate = animationPlayed
                )

                Box(
                    modifier = Modifier
                        .width(1.dp)
                        .height(48.dp)
                        .background(MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                )

                AnimatedPositionMetric(
                    title = "Avg Cost",
                    value = holding.averageCost,
                    formatter = { it.formatIndianCurrency() },
                    animate = animationPlayed
                )

                Box(
                    modifier = Modifier
                        .width(1.dp)
                        .height(48.dp)
                        .background(MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                )

                AnimatedPositionMetric(
                    title = "Invested",
                    value = investedValue,
                    formatter = { it.formatIndianCurrency(compact = true) },
                    animate = animationPlayed
                )

                Box(
                    modifier = Modifier
                        .width(1.dp)
                        .height(48.dp)
                        .background(MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                )

                AnimatedPositionMetric(
                    title = "Current",
                    value = currentValue,
                    formatter = { it.formatIndianCurrency(compact = true) },
                    animate = animationPlayed,
                    valueColor = if (currentValue >= investedValue)
                        Color(0xFF22C55E) else Color(0xFFEF4444)
                )
            }
        }
    }
}

@Composable
private fun AnimatedPositionMetric(
    title: String,
    value: BigDecimal,
    formatter: (BigDecimal) -> String,
    animate: Boolean,
    valueColor: Color = MaterialTheme.colorScheme.onSurface
) {
    var displayValue by remember { mutableStateOf(BigDecimal.ZERO) }

    LaunchedEffect(animate, value) {
        if (animate) {
            val startValue = BigDecimal.ZERO
            val targetValue = value
            val steps = 20
            val stepDelay = TensorDesignTokens.Motion.counterAnimation.toLong() / steps

            repeat(steps) { step ->
                val progress = (step + 1).toFloat() / steps
                val eased = FastOutSlowInEasing.transform(progress)
                displayValue = startValue + (targetValue - startValue) * BigDecimal(eased.toDouble())
                kotlinx.coroutines.delay(stepDelay)
            }
            displayValue = targetValue
        }
    }

    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = title,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = formatter(displayValue),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.SemiBold,
            color = valueColor
        )
    }
}

@Composable
private fun PremiumEmptyTaxLotsState(modifier: Modifier = Modifier) {
    GlassmorphismCard(
        modifier = modifier.fillMaxWidth(),
        backgroundColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.9f),
        borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(32.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(64.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Outlined.Receipt,
                    contentDescription = null,
                    modifier = Modifier.size(32.dp),
                    tint = MaterialTheme.colorScheme.primary
                )
            }
            Text(
                text = "No Tax Lots Yet",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )
            Text(
                text = "Tax lot information will appear here once available from your broker.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = androidx.compose.ui.text.style.TextAlign.Center
            )
        }
    }
}

@Composable
private fun PremiumTaxLotTimelineCard(
    taxLot: TaxLot,
    isFirst: Boolean,
    isLast: Boolean,
    modifier: Modifier = Modifier
) {
    val view = LocalView.current
    var isExpanded by remember { mutableStateOf(false) }

    val currentPrice = taxLot.currentPrice ?: taxLot.purchasePrice
    val pnl = (currentPrice - taxLot.purchasePrice) * taxLot.quantity
    val pnlPercent = if (taxLot.purchasePrice > BigDecimal.ZERO) {
        (currentPrice - taxLot.purchasePrice) / taxLot.purchasePrice * BigDecimal(100)
    } else BigDecimal.ZERO
    val isPositive = pnl >= BigDecimal.ZERO

    val isLongTerm = taxLot.purchaseDate?.let { purchaseDate ->
        ChronoUnit.DAYS.between(purchaseDate, LocalDate.now()) > 365
    } ?: false

    val holdingDays = taxLot.purchaseDate?.let { purchaseDate ->
        ChronoUnit.DAYS.between(purchaseDate, LocalDate.now()).toInt()
    } ?: 0

    val daysToLTCG = if (!isLongTerm && taxLot.purchaseDate != null) {
        365 - holdingDays
    } else 0

    val ltcgProgress = (holdingDays.toFloat() / 365f).coerceIn(0f, 1f)

    // Animation for expand/collapse
    val expandRotation by animateFloatAsState(
        targetValue = if (isExpanded) 180f else 0f,
        animationSpec = spring(stiffness = Spring.StiffnessMedium),
        label = "expandRotation"
    )

    // Timeline indicator color
    val timelineColor = if (isLongTerm) Color(0xFF22C55E) else Color(0xFFF97316)

    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Timeline indicator
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier = Modifier.width(32.dp)
        ) {
            // Top connector line (if not first)
            if (!isFirst) {
                AnimatedTimelineConnector(
                    color = timelineColor,
                    modifier = Modifier
                        .width(2.dp)
                        .height(20.dp)
                )
            } else {
                Spacer(modifier = Modifier.height(20.dp))
            }

            // Node
            Box(
                modifier = Modifier
                    .size(16.dp)
                    .clip(CircleShape)
                    .background(timelineColor),
                contentAlignment = Alignment.Center
            ) {
                Box(
                    modifier = Modifier
                        .size(6.dp)
                        .clip(CircleShape)
                        .background(Color.White)
                )
            }

            // Bottom connector line (if not last)
            if (!isLast) {
                AnimatedTimelineConnector(
                    color = timelineColor.copy(alpha = 0.5f),
                    modifier = Modifier
                        .width(2.dp)
                        .weight(1f)
                )
            }
        }

        // Tax lot card
        GlassmorphismCard(
            modifier = Modifier
                .weight(1f)
                .padding(bottom = 12.dp)
                .clickable {
                    HapticUtils.lightTap(view)
                    isExpanded = !isExpanded
                },
            backgroundColor = MaterialTheme.colorScheme.surface.copy(alpha = 0.95f),
            borderColor = timelineColor.copy(alpha = 0.3f)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // Header row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "${taxLot.quantity.formatQuantity()} shares",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        TaxBadge(type = if (isLongTerm) TaxType.LTCG else TaxType.STCG)
                    }

                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        PnLBadge(value = pnl, percentage = pnlPercent)
                        Icon(
                            imageVector = Icons.Default.KeyboardArrowDown,
                            contentDescription = if (isExpanded) "Collapse" else "Expand",
                            modifier = Modifier
                                .size(20.dp)
                                .graphicsLayer { rotationZ = expandRotation },
                            tint = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                // Purchase date and days held
                taxLot.purchaseDate?.let { date ->
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = Icons.Default.CalendarToday,
                            contentDescription = null,
                            modifier = Modifier.size(14.dp),
                            tint = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "Purchased: ${date.format(DateTimeFormatter.ofPattern("dd MMM yyyy"))}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "($holdingDays days)",
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                // LTCG progress (for STCG lots)
                if (!isLongTerm && daysToLTCG > 0) {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                text = "LTCG Qualification",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = "$daysToLTCG days remaining",
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.SemiBold,
                                color = Color(0xFFF97316)
                            )
                        }

                        // Animated progress bar
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(6.dp)
                                .clip(RoundedCornerShape(3.dp))
                                .background(MaterialTheme.colorScheme.surfaceVariant)
                        ) {
                            val animatedProgress by animateFloatAsState(
                                targetValue = ltcgProgress,
                                animationSpec = tween(800, easing = FastOutSlowInEasing),
                                label = "ltcgProgress"
                            )
                            Box(
                                modifier = Modifier
                                    .fillMaxHeight()
                                    .fillMaxWidth(animatedProgress)
                                    .clip(RoundedCornerShape(3.dp))
                                    .background(
                                        brush = Brush.horizontalGradient(
                                            colors = listOf(Color(0xFFF97316), Color(0xFF22C55E))
                                        )
                                    )
                            )
                        }
                    }
                }

                // Expanded details
                AnimatedVisibility(
                    visible = isExpanded,
                    enter = expandVertically() + fadeIn(),
                    exit = shrinkVertically() + fadeOut()
                ) {
                    Column(
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier.padding(top = 8.dp)
                    ) {
                        HorizontalDivider(
                            color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
                        )

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column {
                                Text(
                                    text = "Purchase Price",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = taxLot.purchasePrice.formatIndianCurrency(),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                            Column(horizontalAlignment = Alignment.End) {
                                Text(
                                    text = "Current Price",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = currentPrice.formatIndianCurrency(),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold,
                                    color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                                )
                            }
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column {
                                Text(
                                    text = "Invested Value",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = (taxLot.purchasePrice * taxLot.quantity).formatIndianCurrency(),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                            Column(horizontalAlignment = Alignment.End) {
                                Text(
                                    text = "Current Value",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = (currentPrice * taxLot.quantity).formatIndianCurrency(),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold,
                                    color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AnimatedTimelineConnector(
    color: Color,
    modifier: Modifier = Modifier
) {
    val infiniteTransition = rememberInfiniteTransition(label = "connector")
    val dashOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 20f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "dashOffset"
    )

    Canvas(modifier = modifier) {
        val path = Path().apply {
            moveTo(size.width / 2, 0f)
            lineTo(size.width / 2, size.height)
        }
        drawPath(
            path = path,
            color = color,
            style = Stroke(
                width = 2.dp.toPx(),
                pathEffect = PathEffect.dashPathEffect(
                    floatArrayOf(6f, 4f),
                    dashOffset
                ),
                cap = StrokeCap.Round
            )
        )
    }
}

@Composable
private fun PremiumTaxImpactCard(
    taxLots: List<TaxLot>,
    modifier: Modifier = Modifier
) {
    val oneYearAgo = LocalDate.now().minusYears(1)

    val stcgLots = taxLots.filter { (it.purchaseDate ?: LocalDate.now()) >= oneYearAgo }
    val ltcgLots = taxLots.filter { (it.purchaseDate ?: LocalDate.now()) < oneYearAgo }

    val stcgGain = stcgLots.sumOf { lot ->
        val currentPrice = lot.currentPrice ?: lot.purchasePrice
        (currentPrice - lot.purchasePrice) * lot.quantity
    }

    val ltcgGain = ltcgLots.sumOf { lot ->
        val currentPrice = lot.currentPrice ?: lot.purchasePrice
        (currentPrice - lot.purchasePrice) * lot.quantity
    }

    val stcgTax = if (stcgGain > BigDecimal.ZERO) stcgGain * BigDecimal("0.15") else BigDecimal.ZERO
    val ltcgTaxable = maxOf(BigDecimal.ZERO, ltcgGain - BigDecimal(100000))
    val ltcgTax = if (ltcgTaxable > BigDecimal.ZERO) ltcgTaxable * BigDecimal("0.10") else BigDecimal.ZERO
    val totalTax = stcgTax + ltcgTax

    // Animated reveal
    var isVisible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { isVisible = true }

    GlassmorphismCard(
        modifier = modifier.fillMaxWidth(),
        backgroundColor = Color(0xFFF97316).copy(alpha = 0.08f),
        borderColor = Color(0xFFF97316).copy(alpha = 0.3f)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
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
                    Box(
                        modifier = Modifier
                            .size(40.dp)
                            .clip(CircleShape)
                            .background(Color(0xFFF97316).copy(alpha = 0.15f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = Icons.Default.Receipt,
                            contentDescription = null,
                            tint = Color(0xFFF97316),
                            modifier = Modifier.size(22.dp)
                        )
                    }
                    Column {
                        Text(
                            text = "Tax Impact",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = "If sold today",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                // Total tax estimate
                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = "Est. Tax",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    AnimatedCurrency(
                        amount = totalTax,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFFF97316)
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                PremiumTaxSummaryCard(
                    modifier = Modifier.weight(1f),
                    title = "Short-Term",
                    subtitle = "< 1 year • 15%",
                    gain = stcgGain,
                    tax = stcgTax,
                    lots = stcgLots.size,
                    badgeType = TaxType.STCG
                )
                PremiumTaxSummaryCard(
                    modifier = Modifier.weight(1f),
                    title = "Long-Term",
                    subtitle = "> 1 year • 10%",
                    gain = ltcgGain,
                    tax = ltcgTax,
                    lots = ltcgLots.size,
                    badgeType = TaxType.LTCG
                )
            }

            // Exemption note
            Surface(
                shape = RoundedCornerShape(8.dp),
                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
            ) {
                Row(
                    modifier = Modifier.padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                        tint = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = "LTCG has INR 1L annual exemption. Actual tax may vary.",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
private fun PremiumTaxSummaryCard(
    modifier: Modifier = Modifier,
    title: String,
    subtitle: String,
    gain: BigDecimal,
    tax: BigDecimal,
    lots: Int,
    badgeType: TaxType
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = title,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = subtitle,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                TaxBadge(type = badgeType)
            }

            // Lots count
            Text(
                text = "$lots lot${if (lots != 1) "s" else ""}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            HorizontalDivider(
                color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Gain",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = gain.formatIndianCurrency(compact = true),
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = if (gain >= BigDecimal.ZERO) Color(0xFF22C55E) else Color(0xFFEF4444)
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Tax",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = tax.formatIndianCurrency(compact = true),
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = Color(0xFFF97316)
                )
            }
        }
    }
}

@Composable
private fun PremiumTradeBottomBar(
    onBuy: () -> Unit,
    onSell: () -> Unit
) {
    val view = LocalView.current

    Surface(
        shadowElevation = 16.dp,
        color = MaterialTheme.colorScheme.surface
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            GradientButton(
                text = "Buy More",
                onClick = {
                    HapticUtils.mediumImpact(view)
                    onBuy()
                },
                modifier = Modifier.weight(1f),
                gradientColors = TensorGradients.SuccessGradient,
                icon = Icons.Default.Add
            )
            GradientButton(
                text = "Sell",
                onClick = {
                    HapticUtils.mediumImpact(view)
                    onSell()
                },
                modifier = Modifier.weight(1f),
                gradientColors = TensorGradients.DangerGradient,
                icon = Icons.Default.Remove
            )
        }
    }
}
