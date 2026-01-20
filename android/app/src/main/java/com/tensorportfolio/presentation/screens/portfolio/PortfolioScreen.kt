package com.tensorportfolio.presentation.screens.portfolio

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.filled.*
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
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.presentation.components.cards.HoldingSwipeableCard
import com.tensorportfolio.presentation.components.charts.DonutChartData
import com.tensorportfolio.presentation.components.charts.InteractiveDonutChart
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.components.inputs.AnimatedSearchBar
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import kotlin.math.sin

enum class SortOption(val displayName: String) {
    VALUE("Value"),
    PNL("P&L"),
    PNL_PERCENT("P&L %"),
    SYMBOL("Symbol")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PortfolioScreen(
    viewModel: PortfolioViewModel = koinViewModel(),
    onNavigateToHolding: (Holding) -> Unit = {},
    onNavigateToAddHolding: () -> Unit = {},
    onNavigateToBrokers: () -> Unit = {},
    onNavigateToTrade: (Holding, Boolean) -> Unit = { _, _ -> }
) {
    val uiState by viewModel.uiState.collectAsState()
    val view = LocalView.current
    var searchQuery by remember { mutableStateOf("") }
    var sortOption by remember { mutableStateOf(SortOption.VALUE) }
    var showSortMenu by remember { mutableStateOf(false) }
    var selectedSector by remember { mutableStateOf<String?>(null) }

    val filteredHoldings = remember(uiState.holdings, searchQuery, sortOption, selectedSector) {
        var holdings = uiState.holdings.filter { holding ->
            val matchesSearch = searchQuery.isEmpty() ||
                holding.symbol.contains(searchQuery, ignoreCase = true) ||
                holding.name?.contains(searchQuery, ignoreCase = true) == true

            val matchesSector = selectedSector == null ||
                (holding.sector ?: "Other") == selectedSector

            matchesSearch && matchesSector
        }

        holdings = when (sortOption) {
            SortOption.VALUE -> holdings.sortedByDescending {
                (it.currentPrice ?: BigDecimal.ZERO) * it.quantity
            }
            SortOption.PNL -> holdings.sortedByDescending { holding ->
                val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
                val investedValue = holding.averageCost * holding.quantity
                currentValue - investedValue
            }
            SortOption.PNL_PERCENT -> holdings.sortedByDescending { holding ->
                if (holding.averageCost > BigDecimal.ZERO) {
                    ((holding.currentPrice ?: holding.averageCost) - holding.averageCost) / holding.averageCost
                } else BigDecimal.ZERO
            }
            SortOption.SYMBOL -> holdings.sortedBy { it.symbol }
        }

        holdings
    }

    LaunchedEffect(Unit) {
        viewModel.loadPortfolio()
    }

    Scaffold(
        topBar = {
            PremiumTopBar(
                sortOption = sortOption,
                showSortMenu = showSortMenu,
                onShowSortMenu = { showSortMenu = it },
                onSortOptionChange = { sortOption = it }
            )
        },
        floatingActionButton = {
            PremiumFAB(
                onClick = {
                    HapticUtils.lightTap(view)
                    onNavigateToAddHolding()
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(padding),
            contentPadding = PaddingValues(TensorDesignTokens.Spacing.md),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            // Portfolio Hero Card
            uiState.selectedPortfolio?.let { portfolio ->
                item {
                    PremiumPortfolioHeroCard(
                        portfolio = portfolio,
                        totalValue = uiState.totalValue,
                        totalPnl = uiState.totalPnl,
                        dayPnl = uiState.dayPnl,
                        isLoading = uiState.isLoading
                    )
                }
            }

            // Search Bar
            item {
                AnimatedSearchBar(
                    query = searchQuery,
                    onQueryChange = { searchQuery = it },
                    placeholder = "Search holdings...",
                    onSearch = { },
                    onClear = { searchQuery = "" }
                )
            }

            // Sector Allocation Chart
            if (uiState.holdings.isNotEmpty()) {
                item {
                    PremiumSectorAllocation(
                        holdings = uiState.holdings,
                        selectedSector = selectedSector,
                        onSectorSelected = { sector ->
                            HapticUtils.selection(view)
                            selectedSector = if (selectedSector == sector) null else sector
                        }
                    )
                }
            }

            // Holdings Section Header
            item {
                PremiumSectionHeader(
                    title = "Holdings",
                    subtitle = "${filteredHoldings.size} stocks",
                    sortLabel = "Sorted by ${sortOption.displayName}",
                    selectedSector = selectedSector,
                    onClearSector = { selectedSector = null }
                )
            }

            // Holdings List
            if (uiState.isLoading) {
                items(5) {
                    ShimmerHoldingCard()
                }
            } else if (filteredHoldings.isEmpty()) {
                item {
                    PremiumEmptyState(
                        onAddHolding = onNavigateToAddHolding,
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                itemsIndexed(
                    items = filteredHoldings,
                    key = { _, holding -> holding.id ?: holding.hashCode() }
                ) { index, holding ->
                    // Staggered reveal animation
                    var isVisible by remember { mutableStateOf(false) }
                    LaunchedEffect(Unit) {
                        delay(index * 40L)
                        isVisible = true
                    }

                    AnimatedVisibility(
                        visible = isVisible,
                        enter = slideInHorizontally(
                            initialOffsetX = { 80 },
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

            item {
                Spacer(modifier = Modifier.height(80.dp)) // FAB clearance
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumTopBar(
    sortOption: SortOption,
    showSortMenu: Boolean,
    onShowSortMenu: (Boolean) -> Unit,
    onSortOptionChange: (SortOption) -> Unit
) {
    val view = LocalView.current

    TopAppBar(
        title = {
            Text(
                "Portfolio",
                fontWeight = FontWeight.Bold,
                style = MaterialTheme.typography.headlineSmall
            )
        },
        actions = {
            Box {
                IconButton(
                    onClick = {
                        HapticUtils.lightTap(view)
                        onShowSortMenu(true)
                    }
                ) {
                    Icon(Icons.AutoMirrored.Filled.Sort, contentDescription = "Sort")
                }
                DropdownMenu(
                    expanded = showSortMenu,
                    onDismissRequest = { onShowSortMenu(false) }
                ) {
                    SortOption.entries.forEach { option ->
                        DropdownMenuItem(
                            text = {
                                Row(
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Text(option.displayName)
                                    if (sortOption == option) {
                                        Icon(
                                            Icons.Default.Check,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.primary
                                        )
                                    }
                                }
                            },
                            onClick = {
                                HapticUtils.selection(view)
                                onSortOptionChange(option)
                                onShowSortMenu(false)
                            }
                        )
                    }
                }
            }
        },
        colors = TopAppBarDefaults.topAppBarColors(
            containerColor = MaterialTheme.colorScheme.background
        )
    )
}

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
        Icon(Icons.Default.Add, contentDescription = "Add Holding")
    }
}

@Composable
private fun PremiumPortfolioHeroCard(
    portfolio: Portfolio,
    totalValue: BigDecimal,
    totalPnl: BigDecimal,
    dayPnl: BigDecimal,
    isLoading: Boolean
) {
    val isPositivePnl = totalPnl >= BigDecimal.ZERO
    val isPositiveDay = dayPnl >= BigDecimal.ZERO

    // Animated mesh gradient
    val infiniteTransition = rememberInfiniteTransition(label = "meshGradient")
    val animatedOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 360f,
        animationSpec = infiniteRepeatable(
            animation = tween(10000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "meshOffset"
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

    val gradientColors = if (isPositivePnl) {
        listOf(
            Color(0xFF1E40AF),
            Color(0xFF3B82F6),
            Color(0xFF0EA5E9),
            Color(0xFF06B6D4)
        )
    } else {
        listOf(
            Color(0xFF7F1D1D),
            Color(0xFFB91C1C),
            Color(0xFFDC2626),
            Color(0xFFEF4444)
        )
    }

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
                            sin(Math.toRadians(animatedOffset.toDouble())).toFloat() * 300f,
                            0f
                        ),
                        end = Offset(800f, 600f)
                    )
                )
        ) {
            // Decorative elements with parallax
            Box(
                modifier = Modifier
                    .size(180.dp)
                    .offset(x = (-40).dp, y = (-40).dp)
                    .blur(50.dp)
                    .background(Color.White.copy(alpha = 0.12f), CircleShape)
            )
            Box(
                modifier = Modifier
                    .size(120.dp)
                    .offset(x = 260.dp, y = 100.dp)
                    .blur(40.dp)
                    .background(Color.White.copy(alpha = 0.08f), CircleShape)
            )

            Column(
                modifier = Modifier.padding(TensorDesignTokens.Spacing.xl),
                verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(
                            text = portfolio.name,
                            style = MaterialTheme.typography.labelLarge,
                            color = Color.White.copy(alpha = 0.8f)
                        )
                        Spacer(modifier = Modifier.height(4.dp))
                        if (isLoading) {
                            ShimmerText(width = 160.dp, height = 32.dp)
                        } else {
                            AnimatedPortfolioValue(
                                value = totalValue,
                                textColor = Color.White
                            )
                        }
                    }

                    // Mini trend indicator
                    Box(
                        modifier = Modifier
                            .size(56.dp, 40.dp)
                            .clip(RoundedCornerShape(TensorDesignTokens.Radius.md))
                            .background(Color.White.copy(alpha = 0.15f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = if (isPositivePnl) Icons.AutoMirrored.Filled.TrendingUp
                                         else Icons.AutoMirrored.Filled.TrendingDown,
                            contentDescription = null,
                            tint = Color.White,
                            modifier = Modifier.size(24.dp)
                        )
                    }
                }

                // Glass stats row
                Surface(
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
                    color = Color.White.copy(alpha = 0.15f)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(TensorDesignTokens.Spacing.md),
                        horizontalArrangement = Arrangement.SpaceEvenly
                    ) {
                        PremiumPnlStat(
                            label = "Total P&L",
                            value = totalPnl,
                            isPositive = isPositivePnl
                        )
                        GlassDivider()
                        PremiumPnlStat(
                            label = "Today",
                            value = dayPnl,
                            isPositive = isPositiveDay
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AnimatedPortfolioValue(value: BigDecimal, textColor: Color) {
    var displayValue by remember { mutableStateOf(BigDecimal.ZERO) }
    val targetValue = value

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
        style = MaterialTheme.typography.headlineMedium,
        fontWeight = FontWeight.Bold,
        color = textColor
    )
}

@Composable
private fun PremiumPnlStat(
    label: String,
    value: BigDecimal,
    isPositive: Boolean
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
    ) {
        Icon(
            imageVector = if (isPositive) Icons.Default.ArrowUpward else Icons.Default.ArrowDownward,
            contentDescription = null,
            tint = Color.White,
            modifier = Modifier.size(16.dp)
        )
        Column {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = Color.White.copy(alpha = 0.7f)
            )
            Text(
                text = value.formatIndianCurrency(compact = true),
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
                color = Color.White
            )
        }
    }
}

@Composable
private fun GlassDivider() {
    Box(
        modifier = Modifier
            .width(1.dp)
            .height(36.dp)
            .background(Color.White.copy(alpha = 0.3f))
    )
}

@Composable
private fun PremiumSectorAllocation(
    holdings: List<Holding>,
    selectedSector: String?,
    onSectorSelected: (String) -> Unit
) {
    val sectorData = remember(holdings) {
        holdings.groupBy { it.sector ?: "Other" }
            .mapValues { (_, holdings) ->
                holdings.sumOf { (it.currentPrice ?: BigDecimal.ZERO) * it.quantity }
            }
            .entries
            .sortedByDescending { it.value }
            .mapIndexed { index, entry ->
                DonutChartData(
                    label = entry.key,
                    value = entry.value,
                    color = TensorGradients.ChartPalette[index % TensorGradients.ChartPalette.size]
                )
            }
    }

    val totalValue = sectorData.sumOf { it.value }

    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        cornerRadius = TensorDesignTokens.Radius.xl
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.lg),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            CardSectionHeader(
                title = "Sector Allocation",
                icon = Icons.Default.PieChart
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Interactive 3D-style Donut Chart
                Box(
                    modifier = Modifier.graphicsLayer {
                        // Subtle perspective tilt
                        rotationX = 5f
                    }
                ) {
                    InteractiveDonutChart(
                        data = sectorData,
                        size = 130.dp,
                        strokeWidth = 22.dp,
                        onSectorTap = { data ->
                            data?.let { onSectorSelected(it.label) }
                        }
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Text(
                                text = holdings.size.toString(),
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            Text(
                                text = "Stocks",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }

                // Animated Legend
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xs)
                ) {
                    sectorData.take(5).forEachIndexed { index, data ->
                        val percentage = if (totalValue > BigDecimal.ZERO) {
                            ((data.value.toDouble() / totalValue.toDouble()) * 100).toInt()
                        } else 0

                        var isVisible by remember { mutableStateOf(false) }
                        LaunchedEffect(Unit) {
                            delay(index * 50L)
                            isVisible = true
                        }

                        AnimatedVisibility(
                            visible = isVisible,
                            enter = slideInHorizontally(
                                initialOffsetX = { 50 }
                            ) + fadeIn()
                        ) {
                            PremiumSectorLegendItem(
                                sector = data.label,
                                percentage = percentage,
                                color = data.color,
                                isSelected = selectedSector == data.label,
                                onClick = { onSectorSelected(data.label) }
                            )
                        }
                    }
                    if (sectorData.size > 5) {
                        Text(
                            text = "+${sectorData.size - 5} more",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun PremiumSectorLegendItem(
    sector: String,
    percentage: Int,
    color: Color,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = when {
            isPressed -> 0.95f
            isSelected -> 1.05f
            else -> 1f
        },
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "legendScale"
    )

    val backgroundColor by animateColorAsState(
        targetValue = if (isSelected) color.copy(alpha = 0.15f) else Color.Transparent,
        animationSpec = tween(200),
        label = "legendBg"
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .scale(scale)
            .clip(RoundedCornerShape(TensorDesignTokens.Radius.sm))
            .background(backgroundColor)
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                HapticUtils.lightTap(view)
                onClick()
            }
            .padding(TensorDesignTokens.Spacing.xs),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Glowing indicator for selected
            Box(
                modifier = Modifier
                    .size(10.dp)
                    .then(
                        if (isSelected) {
                            Modifier.shadow(4.dp, CircleShape, spotColor = color)
                        } else Modifier
                    )
                    .background(color, CircleShape)
            )
            Text(
                text = sector,
                style = MaterialTheme.typography.bodySmall,
                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = 90.dp)
            )
        }
        Text(
            text = "$percentage%",
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = if (isSelected) color else MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun PremiumSectionHeader(
    title: String,
    subtitle: String,
    sortLabel: String,
    selectedSector: String?,
    onClearSector: () -> Unit
) {
    val view = LocalView.current

    Column(
        verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xs)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "$subtitle • $sortLabel",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        // Sector filter chip
        AnimatedVisibility(
            visible = selectedSector != null,
            enter = slideInVertically(initialOffsetY = { -20 }) + fadeIn(),
            exit = slideOutVertically(targetOffsetY = { -20 }) + fadeOut()
        ) {
            Surface(
                shape = RoundedCornerShape(50),
                color = MaterialTheme.colorScheme.primaryContainer,
                modifier = Modifier.clickable {
                    HapticUtils.lightTap(view)
                    onClearSector()
                }
            ) {
                Row(
                    modifier = Modifier.padding(
                        horizontal = TensorDesignTokens.Spacing.sm,
                        vertical = TensorDesignTokens.Spacing.xs
                    ),
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xs),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Sector: $selectedSector",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer
                    )
                    Icon(
                        imageVector = Icons.Default.Close,
                        contentDescription = "Clear filter",
                        modifier = Modifier.size(16.dp),
                        tint = MaterialTheme.colorScheme.onPrimaryContainer
                    )
                }
            }
        }
    }
}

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
        modifier = Modifier.fillMaxWidth(),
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
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Stock Avatar with trend indicator
            StockAvatar(
                symbol = holding.symbol,
                size = AvatarSize.Large,
                isPositive = isPositive,
                showTrendIndicator = true
            )

            // Details
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(
                            text = holding.symbol,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                        holding.name?.let {
                            Text(
                                text = it,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text(
                            text = currentValue.formatIndianCurrency(),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                        PnLBadge(
                            value = pnl,
                            percentage = pnlPercent
                        )
                    }
                }

                // Details row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
                ) {
                    DetailChip(
                        label = "Qty",
                        value = holding.quantity.formatQuantity()
                    )
                    DetailChip(
                        label = "Avg",
                        value = holding.averageCost.formatIndianCurrency(compact = true)
                    )
                    holding.currentPrice?.let {
                        DetailChip(
                            label = "LTP",
                            value = it.formatIndianCurrency(compact = true)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun DetailChip(label: String, value: String) {
    Row(
        horizontalArrangement = Arrangement.spacedBy(4.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = "$label:",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.Medium,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}

@Composable
private fun PremiumEmptyState(
    onAddHolding: () -> Unit,
    onConnectBroker: () -> Unit
) {
    val view = LocalView.current

    // Animated background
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

    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        cornerRadius = TensorDesignTokens.Radius.xl
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.xxl),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // Animated icon
            Box(
                modifier = Modifier.size(100.dp),
                contentAlignment = Alignment.Center
            ) {
                Box(
                    modifier = Modifier
                        .size(80.dp)
                        .scale(circleScale)
                        .background(
                            MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f),
                            CircleShape
                        )
                )
                Box(
                    modifier = Modifier
                        .size(60.dp)
                        .background(
                            MaterialTheme.colorScheme.primary,
                            RoundedCornerShape(TensorDesignTokens.Radius.lg)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.AccountBalance,
                        contentDescription = null,
                        tint = Color.White,
                        modifier = Modifier.size(32.dp)
                    )
                }
            }

            Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.lg))

            Text(
                text = "No Holdings Yet",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold
            )

            Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

            Text(
                text = "Start building your portfolio",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xl))

            Button(
                onClick = {
                    HapticUtils.mediumImpact(view)
                    onAddHolding()
                },
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)
            ) {
                Icon(Icons.Default.Add, contentDescription = null)
                Spacer(modifier = Modifier.width(TensorDesignTokens.Spacing.sm))
                Text("Add Holding")
            }

            Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

            OutlinedButton(
                onClick = {
                    HapticUtils.lightTap(view)
                    onConnectBroker()
                },
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)
            ) {
                Icon(Icons.Default.Link, contentDescription = null)
                Spacer(modifier = Modifier.width(TensorDesignTokens.Spacing.sm))
                Text("Connect Broker")
            }
        }
    }
}
