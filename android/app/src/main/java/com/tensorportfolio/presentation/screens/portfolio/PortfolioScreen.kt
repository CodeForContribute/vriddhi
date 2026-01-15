package com.tensorportfolio.presentation.screens.portfolio

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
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
                title = { Text("Portfolio") },
                actions = {
                    IconButton(onClick = { showSortMenu = true }) {
                        Icon(Icons.Default.Sort, contentDescription = "Sort")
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
            )
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onNavigateToAddHolding) {
                Icon(Icons.Default.Add, contentDescription = "Add Holding")
            }
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Portfolio Header
            uiState.selectedPortfolio?.let { portfolio ->
                item {
                    PortfolioHeader(
                        portfolio = portfolio,
                        totalValue = uiState.totalValue,
                        totalPnl = uiState.totalPnl,
                        dayPnl = uiState.dayPnl
                    )
                }
            }

            // Search Bar
            item {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search holdings") },
                    leadingIcon = {
                        Icon(Icons.Default.Search, contentDescription = null)
                    },
                    trailingIcon = {
                        if (searchQuery.isNotEmpty()) {
                            IconButton(onClick = { searchQuery = "" }) {
                                Icon(Icons.Default.Clear, contentDescription = "Clear")
                            }
                        }
                    },
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
            }

            // Sector Allocation Chart
            if (uiState.holdings.isNotEmpty()) {
                item {
                    SectorAllocationChart(holdings = uiState.holdings)
                }
            }

            // Holdings Section Header
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Holdings (${filteredHoldings.size})",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Sorted by ${sortOption.displayName}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            // Holdings List
            if (uiState.isLoading) {
                items(5) {
                    HoldingRowSkeleton()
                }
            } else if (filteredHoldings.isEmpty()) {
                item {
                    EmptyPortfolioCard(
                        onAddHolding = onNavigateToAddHolding,
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                items(filteredHoldings) { holding ->
                    HoldingCard(
                        holding = holding,
                        onClick = { onNavigateToHolding(holding) }
                    )
                }
            }
        }
    }
}

@Composable
private fun PortfolioHeader(
    portfolio: Portfolio,
    totalValue: BigDecimal,
    totalPnl: BigDecimal,
    dayPnl: BigDecimal
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = portfolio.name,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = totalValue.formatIndianCurrency(),
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold
                    )
                }

                Column(
                    horizontalAlignment = Alignment.End,
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    PnLBadge(label = "Total", value = totalPnl)
                    PnLBadge(label = "Today", value = dayPnl)
                }
            }
        }
    }
}

@Composable
private fun PnLBadge(label: String, value: BigDecimal) {
    val isPositive = value >= BigDecimal.ZERO
    val color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Surface(
        shape = RoundedCornerShape(16.dp),
        color = color.copy(alpha = 0.1f)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = value.formatIndianCurrency(compact = true),
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                color = color
            )
        }
    }
}

@Composable
private fun SectorAllocationChart(holdings: List<Holding>) {
    val sectorColors = listOf(
        Color(0xFF3B82F6), Color(0xFF22C55E), Color(0xFFF97316),
        Color(0xFF8B5CF6), Color(0xFFEC4899), Color(0xFF06B6D4),
        Color(0xFFEAB308), Color(0xFFEF4444), Color(0xFF14B8A6),
        Color(0xFF6366F1)
    )

    val sectorData = remember(holdings) {
        holdings.groupBy { it.sector ?: "Other" }
            .mapValues { (_, holdings) ->
                holdings.sumOf { (it.currentPrice ?: BigDecimal.ZERO) * it.quantity }
            }
            .entries
            .sortedByDescending { it.value }
            .mapIndexed { index, entry ->
                Triple(entry.key, entry.value, sectorColors[index % sectorColors.size])
            }
    }

    val totalValue = sectorData.sumOf { it.second }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Sector Allocation",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(16.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Pie Chart
                Box(
                    modifier = Modifier.size(100.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Canvas(modifier = Modifier.fillMaxSize()) {
                        var startAngle = -90f
                        sectorData.forEach { (_, value, color) ->
                            val sweepAngle = if (totalValue > BigDecimal.ZERO) {
                                (value.toFloat() / totalValue.toFloat()) * 360f
                            } else 0f
                            drawArc(
                                color = color,
                                startAngle = startAngle,
                                sweepAngle = sweepAngle,
                                useCenter = true
                            )
                            startAngle += sweepAngle
                        }
                    }
                }

                // Legend
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    sectorData.take(5).forEach { (sector, value, color) ->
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
                                style = MaterialTheme.typography.labelSmall,
                                modifier = Modifier.weight(1f),
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                text = if (totalValue > BigDecimal.ZERO) {
                                    "${((value.toDouble() / totalValue.toDouble()) * 100).toInt()}%"
                                } else "0%",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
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
private fun HoldingCard(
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
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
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
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    holding.currentPrice?.let {
                        Text(
                            text = "@ ${it.formatIndianCurrency()}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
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
                }

                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Icon(
                        imageVector = if (isPositive) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                        tint = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                    Text(
                        text = "${pnl.formatIndianCurrency(compact = true)} (${pnlPercent.formatPercent()})",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Medium,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }
            }
        }
    }
}

@Composable
private fun HoldingRowSkeleton() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                ShimmerBox(Modifier.size(80.dp, 16.dp))
                ShimmerBox(Modifier.size(120.dp, 12.dp))
            }
            Column(
                horizontalAlignment = Alignment.End,
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                ShimmerBox(Modifier.size(100.dp, 16.dp))
                ShimmerBox(Modifier.size(80.dp, 12.dp))
            }
        }
    }
}

@Composable
private fun EmptyPortfolioCard(
    onAddHolding: () -> Unit,
    onConnectBroker: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(32.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            Icon(
                imageVector = Icons.Default.PieChart,
                contentDescription = null,
                modifier = Modifier.size(64.dp),
                tint = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = "No holdings yet",
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = "Add your first holding or connect a broker to sync your portfolio",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Button(onClick = onAddHolding) {
                    Text("Add Holding")
                }
                OutlinedButton(onClick = onConnectBroker) {
                    Text("Connect Broker")
                }
            }
        }
    }
}

@Composable
private fun ShimmerBox(modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(4.dp))
            .background(MaterialTheme.colorScheme.surfaceVariant)
    )
}
