package com.tensorportfolio.presentation.screens.portfolio

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatDate
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.TaxLot
import com.tensorportfolio.presentation.components.charts.InteractiveSparklineChart
import com.tensorportfolio.presentation.components.charts.SparklinePoint
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.theme.TensorGradients
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.time.LocalDate
import java.time.temporal.ChronoUnit

enum class ChartPeriod(val label: String, val days: Int) {
    ONE_DAY("1D", 1),
    ONE_WEEK("1W", 7),
    ONE_MONTH("1M", 30),
    THREE_MONTHS("3M", 90),
    ONE_YEAR("1Y", 365)
}

/**
 * HoldingDetailScreen that accepts holdingId and loads the holding from ViewModel.
 * This is the preferred way to navigate to this screen.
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

    LaunchedEffect(holdingId) {
        viewModel.loadHoldingById(holdingId)
    }

    // Show loading or error state while holding is being loaded
    if (uiState.isLoading && uiState.holding == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center
        ) {
            CircularProgressIndicator()
        }
        return
    }

    if (uiState.errorMessage != null && uiState.holding == null) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    text = uiState.errorMessage ?: "Error loading holding",
                    color = MaterialTheme.colorScheme.error
                )
                Spacer(modifier = Modifier.height(16.dp))
                Button(onClick = onNavigateBack) {
                    Text("Go Back")
                }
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
        onPeriodChange = { selectedPeriod = it },
        onPointSelected = { selectedChartPoint = it },
        onNavigateBack = onNavigateBack,
        onBuy = { onBuy(holding.symbol) },
        onSell = { onSell(holding.symbol) }
    )
}

/**
 * HoldingDetailScreen that accepts a Holding object directly.
 * Used for backward compatibility when navigating with holding data already available.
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

    LaunchedEffect(holding.id) {
        holding.id?.let { viewModel.loadHoldingDetails(it, holding.symbol) }
    }

    HoldingDetailContent(
        holding = holding,
        uiState = uiState,
        selectedPeriod = selectedPeriod,
        selectedChartPoint = selectedChartPoint,
        onPeriodChange = { selectedPeriod = it },
        onPointSelected = { selectedChartPoint = it },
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
    onPeriodChange: (ChartPeriod) -> Unit,
    onPointSelected: (SparklinePoint?) -> Unit,
    onNavigateBack: () -> Unit,
    onBuy: () -> Unit,
    onSell: () -> Unit
) {

    Scaffold(
        topBar = {
            TopAppBar(
                title = { },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = { /* More options */ }) {
                        Icon(Icons.Default.MoreVert, contentDescription = "More")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Color.Transparent
                )
            )
        },
        bottomBar = {
            TradeBottomBar(onBuy = onBuy, onSell = onSell)
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(bottom = 100.dp)
        ) {
            // Hero Header Card
            item {
                HoldingHeroCard(
                    holding = holding,
                    selectedPoint = selectedChartPoint
                )
            }

            // Chart Section
            item {
                ChartSection(
                    holding = holding,
                    selectedPeriod = selectedPeriod,
                    onPeriodChange = onPeriodChange,
                    onPointSelected = onPointSelected
                )
            }

            // Key Metrics
            item {
                KeyMetricsCard(
                    holding = holding,
                    portfolioWeight = uiState.portfolioWeight,
                    avgHoldingPeriod = uiState.avgHoldingPeriod
                )
            }

            // Position Summary
            item {
                PositionSummaryCard(holding = holding)
            }

            // Tax Lots Section
            item {
                SectionHeader(
                    title = "Tax Lots",
                    subtitle = "${uiState.taxLots.size} lots"
                )
            }

            if (uiState.isLoading) {
                items(3) {
                    ShimmerListItem(modifier = Modifier.padding(horizontal = 16.dp))
                }
            } else if (uiState.taxLots.isEmpty()) {
                item {
                    NoDataState(
                        title = "No Tax Lots",
                        description = "Tax lot information will appear here once available.",
                        modifier = Modifier.padding(16.dp)
                    )
                }
            } else {
                items(uiState.taxLots) { taxLot ->
                    TaxLotTimelineCard(
                        taxLot = taxLot,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp)
                    )
                }
            }

            // Tax Impact Section
            if (uiState.taxLots.isNotEmpty()) {
                item {
                    TaxImpactCard(
                        taxLots = uiState.taxLots,
                        modifier = Modifier.padding(16.dp)
                    )
                }
            }
        }
    }
}

@Composable
private fun HoldingHeroCard(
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

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp)
            .shadow(
                elevation = 16.dp,
                shape = RoundedCornerShape(24.dp),
                ambientColor = (if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)).copy(alpha = 0.15f)
            ),
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    brush = Brush.linearGradient(
                        colors = if (isPositive) TensorGradients.SuccessGradient
                                else TensorGradients.DangerGradient,
                        start = Offset.Zero,
                        end = Offset(500f, 300f)
                    )
                )
        ) {
            // Decorative elements
            Box(
                modifier = Modifier
                    .size(120.dp)
                    .offset(x = (-20).dp, y = (-20).dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.1f))
            )

            Column(
                modifier = Modifier.padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // Symbol and Name
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top
                ) {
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
                        holding.sector?.let { sector ->
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = Color.White.copy(alpha = 0.2f),
                                modifier = Modifier.padding(top = 8.dp)
                            ) {
                                Text(
                                    text = sector,
                                    style = MaterialTheme.typography.labelSmall,
                                    color = Color.White,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                                )
                            }
                        }
                    }

                    // Current Price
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

                HorizontalDivider(color = Color.White.copy(alpha = 0.2f))

                // P&L Summary
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(
                            text = "Total P&L",
                            style = MaterialTheme.typography.labelMedium,
                            color = Color.White.copy(alpha = 0.7f)
                        )
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            AnimatedCurrency(
                                amount = totalPnl,
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold,
                                color = Color.White,
                                showSign = true
                            )
                            AnimatedPercentage(
                                percentage = totalPnlPercent.divide(BigDecimal(100)),
                                style = MaterialTheme.typography.titleMedium,
                                positiveColor = Color.White,
                                negativeColor = Color.White
                            )
                        }
                    }

                    Column(horizontalAlignment = Alignment.End) {
                        Text(
                            text = "Current Value",
                            style = MaterialTheme.typography.labelMedium,
                            color = Color.White.copy(alpha = 0.7f)
                        )
                        AnimatedCurrency(
                            amount = currentValue,
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                            color = Color.White
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ChartSection(
    holding: Holding,
    selectedPeriod: ChartPeriod,
    onPeriodChange: (ChartPeriod) -> Unit,
    onPointSelected: (SparklinePoint?) -> Unit
) {
    // Generate sample chart data based on current price
    val chartData = remember(holding.currentPrice, selectedPeriod) {
        val basePrice = holding.currentPrice?.toDouble() ?: 100.0
        val variance = basePrice * 0.05 // 5% variance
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

    val isPositive = (chartData.lastOrNull()?.value ?: BigDecimal.ZERO) >=
                    (chartData.firstOrNull()?.value ?: BigDecimal.ZERO)

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Period Selector
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                ChartPeriod.entries.forEach { period ->
                    PeriodChip(
                        label = period.label,
                        isSelected = period == selectedPeriod,
                        onClick = { onPeriodChange(period) }
                    )
                }
            }

            // Chart
            InteractiveSparklineChart(
                data = chartData,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(160.dp),
                positiveColor = Color(0xFF22C55E),
                negativeColor = Color(0xFFEF4444),
                onPointSelected = onPointSelected
            )
        }
    }
}

@Composable
private fun PeriodChip(
    label: String,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    Surface(
        modifier = Modifier.clickable(onClick = onClick),
        shape = RoundedCornerShape(20.dp),
        color = if (isSelected) MaterialTheme.colorScheme.primary
               else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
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
private fun KeyMetricsCard(
    holding: Holding,
    portfolioWeight: BigDecimal?,
    avgHoldingPeriod: String?
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        shape = RoundedCornerShape(20.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            CardSectionHeader(
                title = "Key Metrics",
                icon = Icons.Default.Analytics
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                MetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.Percent,
                    title = "Weight",
                    value = portfolioWeight?.formatPercent() ?: "-"
                )
                MetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.CalendarMonth,
                    title = "Holding",
                    value = avgHoldingPeriod ?: "-"
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                MetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.AutoMirrored.Filled.TrendingUp,
                    title = "52W High",
                    value = holding.fiftyTwoWeekHigh?.formatIndianCurrency() ?: "-",
                    valueColor = Color(0xFF22C55E)
                )
                MetricChip(
                    modifier = Modifier.weight(1f),
                    icon = Icons.AutoMirrored.Filled.TrendingDown,
                    title = "52W Low",
                    value = holding.fiftyTwoWeekLow?.formatIndianCurrency() ?: "-",
                    valueColor = Color(0xFFEF4444)
                )
            }
        }
    }
}

@Composable
private fun MetricChip(
    modifier: Modifier = Modifier,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    value: String,
    valueColor: Color = MaterialTheme.colorScheme.onSurface
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(20.dp)
            )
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
            }
        }
    }
}

@Composable
private fun PositionSummaryCard(holding: Holding) {
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        shape = RoundedCornerShape(20.dp)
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
                PositionMetric("Quantity", holding.quantity.formatQuantity())
                PositionMetric("Avg Cost", holding.averageCost.formatIndianCurrency())
                PositionMetric("Invested", investedValue.formatIndianCurrency(compact = true))
                PositionMetric("Current", currentValue.formatIndianCurrency(compact = true))
            }
        }
    }
}

@Composable
private fun PositionMetric(title: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = title,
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

@Composable
private fun TaxLotTimelineCard(
    taxLot: TaxLot,
    modifier: Modifier = Modifier
) {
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

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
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

                PnLBadge(value = pnl, percentage = pnlPercent)
            }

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
                        text = "Purchased: ${date.format(java.time.format.DateTimeFormatter.ofPattern("dd MMM yyyy"))}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = "($holdingDays days)",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Buy: ${taxLot.purchasePrice.formatIndianCurrency()}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Current: ${currentPrice.formatIndianCurrency()}",
                    style = MaterialTheme.typography.labelSmall,
                    color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                )
            }
        }
    }
}

@Composable
private fun TaxImpactCard(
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

    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFFF97316).copy(alpha = 0.08f)
        )
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = Icons.Default.Receipt,
                    contentDescription = null,
                    tint = Color(0xFFF97316),
                    modifier = Modifier.size(24.dp)
                )
                Text(
                    text = "Tax Impact (If Sold Today)",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                TaxSummaryCard(
                    modifier = Modifier.weight(1f),
                    title = "Short-Term",
                    subtitle = "< 1 year (15%)",
                    gain = stcgGain,
                    tax = stcgTax,
                    badgeType = TaxType.STCG
                )
                TaxSummaryCard(
                    modifier = Modifier.weight(1f),
                    title = "Long-Term",
                    subtitle = "> 1 year (10%)",
                    gain = ltcgGain,
                    tax = ltcgTax,
                    badgeType = TaxType.LTCG
                )
            }

            Text(
                text = "Note: LTCG has INR 1L annual exemption. Actual tax may vary based on individual circumstances.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun TaxSummaryCard(
    modifier: Modifier = Modifier,
    title: String,
    subtitle: String,
    gain: BigDecimal,
    tax: BigDecimal,
    badgeType: TaxType
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        color = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold
                )
                TaxBadge(type = badgeType)
            }
            Text(
                text = subtitle,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "Gain:",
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

            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "Tax:",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = tax.formatIndianCurrency(compact = true),
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
private fun TradeBottomBar(
    onBuy: () -> Unit,
    onSell: () -> Unit
) {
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
                onClick = onBuy,
                modifier = Modifier.weight(1f),
                gradientColors = TensorGradients.SuccessGradient,
                icon = Icons.Default.Add
            )
            GradientButton(
                text = "Sell",
                onClick = onSell,
                modifier = Modifier.weight(1f),
                gradientColors = TensorGradients.DangerGradient,
                icon = Icons.Default.Remove
            )
        }
    }
}
