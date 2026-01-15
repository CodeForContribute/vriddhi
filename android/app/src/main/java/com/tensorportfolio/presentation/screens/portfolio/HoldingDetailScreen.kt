package com.tensorportfolio.presentation.screens.portfolio

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatDate
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.core.utils.formatQuantity
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.TaxLot
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.time.LocalDate
import java.time.temporal.ChronoUnit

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

    LaunchedEffect(holding.id) {
        holding.id?.let { viewModel.loadHoldingDetails(it) }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(holding.symbol) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = { /* More options */ }) {
                        Icon(Icons.Default.MoreVert, contentDescription = "More")
                    }
                }
            )
        },
        bottomBar = {
            Surface(
                shadowElevation = 8.dp
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Button(
                        onClick = onBuy,
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color(0xFF22C55E)
                        )
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null)
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("Buy More")
                    }
                    Button(
                        onClick = onSell,
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color(0xFFEF4444)
                        )
                    ) {
                        Icon(Icons.Default.Remove, contentDescription = null)
                        Spacer(modifier = Modifier.width(4.dp))
                        Text("Sell")
                    }
                }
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
            // Header Card
            item {
                HoldingHeaderCard(holding = holding)
            }

            // Key Metrics
            item {
                KeyMetricsSection(
                    holding = holding,
                    portfolioWeight = uiState.portfolioWeight,
                    avgHoldingPeriod = uiState.avgHoldingPeriod
                )
            }

            // Tax Lots Section
            item {
                Text(
                    text = "Tax Lots",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            if (uiState.isLoading) {
                items(3) { TaxLotCardSkeleton() }
            } else if (uiState.taxLots.isEmpty()) {
                item {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(32.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = "No tax lots available",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            } else {
                items(uiState.taxLots) { taxLot ->
                    TaxLotCard(taxLot = taxLot)
                }
            }

            // Tax Impact Section
            if (uiState.taxLots.isNotEmpty()) {
                item {
                    TaxImpactSection(taxLots = uiState.taxLots)
                }
            }

            // Extra padding for bottom bar
            item { Spacer(modifier = Modifier.height(80.dp)) }
        }
    }
}

@Composable
private fun HoldingHeaderCard(holding: Holding) {
    val currentValue = (holding.currentPrice ?: BigDecimal.ZERO) * holding.quantity
    val investedValue = holding.averageCost * holding.quantity
    val totalPnl = currentValue - investedValue
    val totalPnlPercent = if (investedValue > BigDecimal.ZERO) {
        totalPnl / investedValue * BigDecimal(100)
    } else BigDecimal.ZERO
    val isPositive = totalPnl >= BigDecimal.ZERO

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Symbol and Name
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = holding.symbol,
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold
                    )
                    holding.name?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    holding.sector?.let { sector ->
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = MaterialTheme.colorScheme.primaryContainer,
                            modifier = Modifier.padding(top = 4.dp)
                        ) {
                            Text(
                                text = sector,
                                style = MaterialTheme.typography.labelSmall,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                            )
                        }
                    }
                }

                Column(horizontalAlignment = Alignment.End) {
                    holding.currentPrice?.let { price ->
                        Text(
                            text = price.formatIndianCurrency(),
                            style = MaterialTheme.typography.headlineSmall,
                            fontWeight = FontWeight.Bold
                        )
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
                                        modifier = Modifier.size(14.dp),
                                        tint = if (dayChange >= BigDecimal.ZERO)
                                            Color(0xFF22C55E) else Color(0xFFEF4444)
                                    )
                                    Text(
                                        text = "${dayChange.formatIndianCurrency()} (${dayChangePct.formatPercent()})",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = if (dayChange >= BigDecimal.ZERO)
                                            Color(0xFF22C55E) else Color(0xFFEF4444)
                                    )
                                }
                            }
                        }
                    }
                }
            }

            HorizontalDivider()

            // Value Summary
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                MetricItem("Quantity", holding.quantity.formatQuantity())
                MetricItem("Avg Cost", holding.averageCost.formatIndianCurrency())
                MetricItem("Invested", investedValue.formatIndianCurrency(compact = true))
                MetricItem("Current", currentValue.formatIndianCurrency(compact = true))
            }

            HorizontalDivider()

            // P&L
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Total P&L",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = totalPnl.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                    Text(
                        text = "(${totalPnlPercent.formatPercent()})",
                        style = MaterialTheme.typography.bodyMedium,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }
            }
        }
    }
}

@Composable
private fun MetricItem(title: String, value: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = title,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium
        )
    }
}

@Composable
private fun KeyMetricsSection(
    holding: Holding,
    portfolioWeight: BigDecimal?,
    avgHoldingPeriod: String?
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Key Metrics",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                KeyMetricCard(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.Percent,
                    title = "Weight",
                    value = portfolioWeight?.formatPercent() ?: "-"
                )
                KeyMetricCard(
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
                KeyMetricCard(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.TrendingUp,
                    title = "52W High",
                    value = holding.fiftyTwoWeekHigh?.formatIndianCurrency() ?: "-"
                )
                KeyMetricCard(
                    modifier = Modifier.weight(1f),
                    icon = Icons.Default.TrendingDown,
                    title = "52W Low",
                    value = holding.fiftyTwoWeekLow?.formatIndianCurrency() ?: "-"
                )
            }
        }
    }
}

@Composable
private fun KeyMetricCard(
    modifier: Modifier = Modifier,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    value: String
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = MaterialTheme.colorScheme.surfaceVariant
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(24.dp)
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
                    fontWeight = FontWeight.Medium
                )
            }
        }
    }
}

@Composable
private fun TaxLotCard(taxLot: TaxLot) {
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
        modifier = Modifier.fillMaxWidth(),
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
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "${taxLot.quantity.formatQuantity()} shares",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.Medium
                        )
                        Surface(
                            shape = RoundedCornerShape(4.dp),
                            color = if (isLongTerm)
                                Color(0xFF22C55E).copy(alpha = 0.2f)
                            else Color(0xFFF97316).copy(alpha = 0.2f)
                        ) {
                            Text(
                                text = if (isLongTerm) "LTCG" else "STCG",
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.SemiBold,
                                color = if (isLongTerm) Color(0xFF22C55E) else Color(0xFFF97316),
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }
                    }
                    taxLot.purchaseDate?.let { date ->
                        Text(
                            text = "Purchased: ${date.formatDate()}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = pnl.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                    Text(
                        text = pnlPercent.formatPercent(),
                        style = MaterialTheme.typography.labelSmall,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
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
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Days: $holdingDays",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun TaxLotCardSkeleton() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                ShimmerBox(Modifier.size(100.dp, 16.dp))
                ShimmerBox(Modifier.size(80.dp, 16.dp))
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                ShimmerBox(Modifier.size(80.dp, 12.dp))
                ShimmerBox(Modifier.size(80.dp, 12.dp))
                ShimmerBox(Modifier.size(60.dp, 12.dp))
            }
        }
    }
}

@Composable
private fun TaxImpactSection(taxLots: List<TaxLot>) {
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

    // STCG: 15%, LTCG: 10% (above 1L exemption)
    val stcgTax = if (stcgGain > BigDecimal.ZERO) stcgGain * BigDecimal("0.15") else BigDecimal.ZERO
    val ltcgTaxable = maxOf(BigDecimal.ZERO, ltcgGain - BigDecimal(100000))
    val ltcgTax = if (ltcgTaxable > BigDecimal.ZERO) ltcgTaxable * BigDecimal("0.10") else BigDecimal.ZERO

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Tax Impact (If Sold Today)",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                TaxImpactCard(
                    modifier = Modifier.weight(1f),
                    title = "Short-Term",
                    subtitle = "< 1 year",
                    gain = stcgGain,
                    tax = stcgTax,
                    taxRate = "15%"
                )
                TaxImpactCard(
                    modifier = Modifier.weight(1f),
                    title = "Long-Term",
                    subtitle = "> 1 year",
                    gain = ltcgGain,
                    tax = ltcgTax,
                    taxRate = "10%"
                )
            }

            Text(
                text = "Note: LTCG has ₹1L annual exemption. Actual tax may vary.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun TaxImpactCard(
    modifier: Modifier = Modifier,
    title: String,
    subtitle: String,
    gain: BigDecimal,
    tax: BigDecimal,
    taxRate: String
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = MaterialTheme.colorScheme.surfaceVariant
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Gain:",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = gain.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.Medium,
                        color = if (gain >= BigDecimal.ZERO) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Tax ($taxRate):",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = tax.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.Medium
                    )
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
