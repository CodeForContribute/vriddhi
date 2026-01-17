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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import com.tensorportfolio.presentation.components.charts.DonutChartData
import com.tensorportfolio.presentation.components.charts.InteractiveDonutChart
import com.tensorportfolio.presentation.components.charts.MiniSparkline
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.components.inputs.AnimatedSearchBar
import com.tensorportfolio.presentation.theme.TensorGradients
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal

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
    onNavigateToBrokers: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()
    var searchQuery by remember { mutableStateOf("") }
    var sortOption by remember { mutableStateOf(SortOption.VALUE) }
    var showSortMenu by remember { mutableStateOf(false) }
    var selectedSector by remember { mutableStateOf<String?>(null) }

    val filteredHoldings = remember(uiState.holdings, searchQuery, sortOption) {
        var holdings = uiState.holdings.filter {
            searchQuery.isEmpty() ||
            it.symbol.contains(searchQuery, ignoreCase = true) ||
            it.name?.contains(searchQuery, ignoreCase = true) == true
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
            TopAppBar(
                title = { Text("Portfolio", fontWeight = FontWeight.Bold) },
                actions = {
                    Box {
                        IconButton(onClick = { showSortMenu = true }) {
                            Icon(Icons.AutoMirrored.Filled.Sort, contentDescription = "Sort")
                        }
                        DropdownMenu(
                            expanded = showSortMenu,
                            onDismissRequest = { showSortMenu = false }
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
                                        sortOption = option
                                        showSortMenu = false
                                    }
                                )
                            }
                        }
                    }
                }
            )
        },
        floatingActionButton = {
            FloatingActionButton(
                onClick = onNavigateToAddHolding,
                containerColor = MaterialTheme.colorScheme.primary,
                elevation = FloatingActionButtonDefaults.elevation(defaultElevation = 8.dp)
            ) {
                Icon(Icons.Default.Add, contentDescription = "Add Holding")
            }
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Portfolio Hero Card
            uiState.selectedPortfolio?.let { portfolio ->
                item {
                    PortfolioHeroCard(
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
                    SectorAllocationCard(
                        holdings = uiState.holdings,
                        selectedSector = selectedSector,
                        onSectorSelected = { selectedSector = it }
                    )
                }
            }

            // Holdings Section Header
            item {
                SectionHeader(
                    title = "Holdings",
                    subtitle = "${filteredHoldings.size} stocks",
                    action = "Sorted by ${sortOption.displayName}",
                    showActionIcon = false
                )
            }

            // Holdings List
            if (uiState.isLoading) {
                items(5) {
                    ShimmerHoldingCard()
                }
            } else if (filteredHoldings.isEmpty()) {
                item {
                    PortfolioEmptyState(
                        onAddHolding = onNavigateToAddHolding,
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                items(filteredHoldings, key = { it.id ?: it.hashCode() }) { holding ->
                    EnhancedHoldingCard(
                        holding = holding,
                        onClick = { onNavigateToHolding(holding) }
                    )
                }
            }

            item {
                Spacer(modifier = Modifier.height(80.dp)) // FAB clearance
            }
        }
    }
}

@Composable
private fun PortfolioHeroCard(
    portfolio: Portfolio,
    totalValue: BigDecimal,
    totalPnl: BigDecimal,
    dayPnl: BigDecimal,
    isLoading: Boolean
) {
    val isPositivePnl = totalPnl >= BigDecimal.ZERO
    val isPositiveDay = dayPnl >= BigDecimal.ZERO

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(
                elevation = 16.dp,
                shape = RoundedCornerShape(24.dp),
                ambientColor = TensorGradients.PrimaryGradient.first().copy(alpha = 0.2f),
                spotColor = TensorGradients.PrimaryGradient.first().copy(alpha = 0.2f)
            ),
        shape = RoundedCornerShape(24.dp),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    brush = Brush.linearGradient(
                        colors = TensorGradients.PremiumGradient,
                        start = Offset.Zero,
                        end = Offset(500f, 300f)
                    )
                )
        ) {
            // Decorative circles
            Box(
                modifier = Modifier
                    .size(150.dp)
                    .offset(x = (-30).dp, y = (-30).dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.1f))
            )
            Box(
                modifier = Modifier
                    .size(100.dp)
                    .offset(x = 280.dp, y = 80.dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.08f))
            )

            Column(
                modifier = Modifier.padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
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
                        if (isLoading) {
                            ShimmerText(width = 160.dp, height = 32.dp)
                        } else {
                            AnimatedCurrency(
                                amount = totalValue,
                                style = MaterialTheme.typography.headlineMedium,
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                        }
                    }

                    // Mini sparkline placeholder
                    Box(
                        modifier = Modifier
                            .size(60.dp, 40.dp)
                            .clip(RoundedCornerShape(8.dp))
                            .background(Color.White.copy(alpha = 0.1f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            imageVector = if (isPositivePnl) Icons.AutoMirrored.Filled.TrendingUp
                                         else Icons.AutoMirrored.Filled.TrendingDown,
                            contentDescription = null,
                            tint = Color.White.copy(alpha = 0.7f),
                            modifier = Modifier.size(24.dp)
                        )
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    // Total P&L
                    PnlStatCard(
                        label = "Total P&L",
                        value = totalPnl,
                        isPositive = isPositivePnl,
                        modifier = Modifier.weight(1f)
                    )

                    // Today's P&L
                    PnlStatCard(
                        label = "Today",
                        value = dayPnl,
                        isPositive = isPositiveDay,
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        }
    }
}

@Composable
private fun PnlStatCard(
    label: String,
    value: BigDecimal,
    isPositive: Boolean,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        color = Color.White.copy(alpha = 0.15f)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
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
}

@Composable
private fun SectorAllocationCard(
    holdings: List<Holding>,
    selectedSector: String?,
    onSectorSelected: (String?) -> Unit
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

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            CardSectionHeader(
                title = "Sector Allocation",
                icon = Icons.Default.PieChart
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(20.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Interactive Donut Chart
                InteractiveDonutChart(
                    data = sectorData,
                    size = 140.dp,
                    strokeWidth = 24.dp,
                    onSectorTap = { data ->
                        onSectorSelected(data?.label)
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

                // Legend
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    sectorData.take(5).forEach { data ->
                        val percentage = if (totalValue > BigDecimal.ZERO) {
                            ((data.value.toDouble() / totalValue.toDouble()) * 100).toInt()
                        } else 0

                        SectorLegendItem(
                            sector = data.label,
                            percentage = percentage,
                            color = data.color,
                            isSelected = selectedSector == data.label
                        )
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
private fun SectorLegendItem(
    sector: String,
    percentage: Int,
    color: Color,
    isSelected: Boolean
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
                    .size(10.dp)
                    .clip(CircleShape)
                    .background(color)
            )
            Text(
                text = sector,
                style = MaterialTheme.typography.bodySmall,
                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.widthIn(max = 100.dp)
            )
        }
        Text(
            text = "$percentage%",
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = color
        )
    }
}

@Composable
private fun EnhancedHoldingCard(
    holding: Holding,
    onClick: () -> Unit
) {
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity
    val pnl = currentValue - investedValue
    val pnlPercent = if (investedValue > BigDecimal.ZERO) {
        ((holding.currentPrice ?: holding.averageCost) - holding.averageCost) / holding.averageCost * BigDecimal(100)
    } else BigDecimal.ZERO
    val isPositive = pnl >= BigDecimal.ZERO

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Symbol Badge
            SymbolBadge(
                symbol = holding.symbol,
                isPositive = isPositive,
                size = 48.dp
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
                    Text(
                        text = holding.symbol,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = currentValue.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    holding.name?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                    }

                    PnLBadge(
                        value = pnl,
                        percentage = pnlPercent
                    )
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    Text(
                        text = "Qty: ${holding.quantity.formatQuantity()}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = "Avg: ${holding.averageCost.formatIndianCurrency()}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    holding.currentPrice?.let {
                        Text(
                            text = "LTP: ${it.formatIndianCurrency()}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}
