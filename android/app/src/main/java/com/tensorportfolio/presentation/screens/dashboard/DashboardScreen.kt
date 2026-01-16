package com.tensorportfolio.presentation.screens.dashboard

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    viewModel: DashboardViewModel = koinViewModel(),
    onNavigateToPortfolio: () -> Unit = {},
    onNavigateToOptimize: () -> Unit = {},
    onNavigateToAnalyze: () -> Unit = {},
    onNavigateToBrokers: () -> Unit = {},
    onNavigateToNotifications: () -> Unit = {},
    onNavigateToHolding: (Holding) -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.loadDashboard()
    }

    Scaffold(
        topBar = {
            DashboardTopBar(
                portfolios = uiState.portfolios,
                selectedPortfolioId = uiState.selectedPortfolioId,
                onPortfolioSelect = viewModel::selectPortfolio,
                onNotificationsClick = onNavigateToNotifications
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Market Regime Banner
            uiState.marketRegime?.let { regime ->
                item {
                    MarketRegimeBanner(regime = regime)
                }
            }

            // Portfolio Summary Card
            item {
                if (uiState.isLoading && uiState.portfolioSummary == null) {
                    PortfolioSummaryCardSkeleton()
                } else {
                    uiState.portfolioSummary?.let { summary ->
                        PortfolioSummaryCard(summary = summary)
                    }
                }
            }

            // Quick Actions
            item {
                QuickActionsRow(
                    onOptimize = onNavigateToOptimize,
                    onAddHolding = { /* Navigate to add holding */ },
                    onConnect = onNavigateToBrokers,
                    onAnalyze = onNavigateToAnalyze
                )
            }

            // Top Holdings Section
            item {
                Text(
                    text = "Top Holdings",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            if (uiState.isLoading) {
                items(3) {
                    HoldingRowSkeleton()
                }
            } else if (uiState.topHoldings.isEmpty()) {
                item {
                    EmptyHoldingsCard(
                        onAddHolding = { /* Navigate to add */ },
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                items(uiState.topHoldings) { holding ->
                    HoldingRow(
                        holding = holding,
                        onClick = { onNavigateToHolding(holding) }
                    )
                }

                item {
                    TextButton(
                        onClick = onNavigateToPortfolio,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text("View All Holdings")
                        Icon(
                            imageVector = Icons.Default.ChevronRight,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp)
                        )
                    }
                }
            }

            // Recent Notifications
            if (uiState.recentNotifications.isNotEmpty()) {
                item {
                    Text(
                        text = "Recent Alerts",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                items(uiState.recentNotifications) { notification ->
                    NotificationRow(notification = notification)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DashboardTopBar(
    portfolios: List<Portfolio>,
    selectedPortfolioId: String?,
    onPortfolioSelect: (String) -> Unit,
    onNotificationsClick: () -> Unit
) {
    var showPortfolioSelector by remember { mutableStateOf(false) }
    val selectedPortfolio = portfolios.find { it.id == selectedPortfolioId }

    TopAppBar(
        title = {
            Row(
                modifier = Modifier.clickable { showPortfolioSelector = true },
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = selectedPortfolio?.name ?: "Select Portfolio",
                    style = MaterialTheme.typography.titleMedium
                )
                Icon(
                    imageVector = Icons.Default.ArrowDropDown,
                    contentDescription = "Select portfolio"
                )
            }
        },
        actions = {
            IconButton(onClick = onNotificationsClick) {
                Icon(
                    imageVector = Icons.Outlined.Notifications,
                    contentDescription = "Notifications"
                )
            }
        }
    )

    if (showPortfolioSelector) {
        PortfolioSelectorDialog(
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

@Composable
private fun PortfolioSelectorDialog(
    portfolios: List<Portfolio>,
    selectedId: String?,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Select Portfolio") },
        text = {
            Column {
                portfolios.forEach { portfolio ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onSelect(portfolio.id) }
                            .padding(vertical = 12.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column {
                            Text(
                                text = portfolio.name,
                                style = MaterialTheme.typography.bodyLarge
                            )
                            portfolio.description?.let {
                                Text(
                                    text = it,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                        if (portfolio.id == selectedId) {
                            Icon(
                                imageVector = Icons.Default.Check,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {}
    )
}

@Composable
private fun MarketRegimeBanner(regime: MarketRegimeData) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = regime.color.copy(alpha = 0.1f)
        ),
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
                Column {
                    Text(
                        text = "Market Regime",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(10.dp)
                                .clip(CircleShape)
                                .background(regime.color)
                        )
                        Text(
                            text = regime.displayName,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = "NIFTY 50",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = regime.niftyValue.formatIndianCurrency(),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Medium
                        )
                        Text(
                            text = regime.niftyChange.formatPercent(),
                            style = MaterialTheme.typography.bodySmall,
                            color = if (regime.niftyChange >= BigDecimal.ZERO)
                                Color(0xFF22C55E) else Color(0xFFEF4444)
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Confidence: ${regime.confidence.formatPercent()}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "VIX: ${regime.indiaVix}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PortfolioSummaryCard(summary: PortfolioSummaryData) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            // Total Value
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(
                    text = "Total Portfolio Value",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = summary.totalValue.formatIndianCurrency(),
                    style = MaterialTheme.typography.headlineLarge,
                    fontWeight = FontWeight.Bold
                )
            }

            Divider()

            // P&L Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                PnLItem(
                    title = "Total P&L",
                    value = summary.totalPnl,
                    percentage = summary.totalPnlPercent
                )
                Box(
                    modifier = Modifier
                        .width(1.dp)
                        .height(50.dp)
                        .background(MaterialTheme.colorScheme.outlineVariant)
                )
                PnLItem(
                    title = "Today's P&L",
                    value = summary.dayPnl,
                    percentage = summary.dayPnlPercent
                )
            }

            Divider()

            // Stats Row
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                StatItem(title = "Holdings", value = "${summary.holdingsCount}")
                StatItem(title = "Invested", value = summary.investedValue.formatIndianCurrency(compact = true))
                StatItem(title = "Current", value = summary.currentValue.formatIndianCurrency(compact = true))
            }

            // Top Gainer/Loser
            if (summary.topGainer != null || summary.topLoser != null) {
                Divider()
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    summary.topGainer?.let { gainer ->
                        TopMoverItem(
                            modifier = Modifier.weight(1f),
                            holding = gainer,
                            isGainer = true
                        )
                    }
                    summary.topLoser?.let { loser ->
                        TopMoverItem(
                            modifier = Modifier.weight(1f),
                            holding = loser,
                            isGainer = false
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun PnLItem(
    title: String,
    value: BigDecimal,
    percentage: BigDecimal?
) {
    val isPositive = value >= BigDecimal.ZERO
    val color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = title,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value.formatIndianCurrency(),
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
            color = color
        )
        percentage?.let {
            Text(
                text = it.formatPercent(),
                style = MaterialTheme.typography.labelSmall,
                color = color
            )
        }
    }
}

@Composable
private fun StatItem(title: String, value: String) {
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
private fun TopMoverItem(
    modifier: Modifier = Modifier,
    holding: HoldingSummaryData,
    isGainer: Boolean
) {
    val color = if (isGainer) Color(0xFF22C55E) else Color(0xFFEF4444)

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = color.copy(alpha = 0.1f)
    ) {
        Row(
            modifier = Modifier.padding(10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = if (isGainer) "Top Gainer" else "Top Loser",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = holding.symbol,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Medium
                )
            }
            Text(
                text = holding.dayChangePercent.formatPercent(),
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
                color = color
            )
        }
    }
}

@Composable
private fun PortfolioSummaryCardSkeleton() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            ShimmerBox(modifier = Modifier.fillMaxWidth().height(60.dp))
            Divider()
            Row(modifier = Modifier.fillMaxWidth()) {
                ShimmerBox(modifier = Modifier.weight(1f).height(50.dp))
                Spacer(modifier = Modifier.width(16.dp))
                ShimmerBox(modifier = Modifier.weight(1f).height(50.dp))
            }
        }
    }
}

@Composable
private fun QuickActionsRow(
    onOptimize: () -> Unit,
    onAddHolding: () -> Unit,
    onConnect: () -> Unit,
    onAnalyze: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        QuickActionButton(
            icon = Icons.Default.TrendingUp,
            title = "Optimize",
            color = MaterialTheme.colorScheme.primary,
            onClick = onOptimize
        )
        QuickActionButton(
            icon = Icons.Default.AddCircle,
            title = "Add",
            color = Color(0xFF22C55E),
            onClick = onAddHolding
        )
        QuickActionButton(
            icon = Icons.Default.Link,
            title = "Connect",
            color = Color(0xFF8B5CF6),
            onClick = onConnect
        )
        QuickActionButton(
            icon = Icons.Default.PieChart,
            title = "Analyze",
            color = Color(0xFFF97316),
            onClick = onAnalyze
        )
    }
}

@Composable
private fun QuickActionButton(
    icon: ImageVector,
    title: String,
    color: Color,
    onClick: () -> Unit
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier.clickable(onClick = onClick)
    ) {
        Surface(
            shape = CircleShape,
            color = color.copy(alpha = 0.15f),
            modifier = Modifier.size(48.dp)
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(
                    imageVector = icon,
                    contentDescription = title,
                    tint = color,
                    modifier = Modifier.size(24.dp)
                )
            }
        }
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = title,
            style = MaterialTheme.typography.labelSmall
        )
    }
}

@Composable
private fun HoldingRow(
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
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = holding.symbol,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "${holding.quantity} shares",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Column(horizontalAlignment = Alignment.End) {
                Text(
                    text = currentValue.formatIndianCurrency(),
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Icon(
                        imageVector = if (isPositive) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                        contentDescription = null,
                        modifier = Modifier.size(14.dp),
                        tint = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                    Text(
                        text = "${pnl.formatIndianCurrency(compact = true)} (${pnlPercent.formatPercent()})",
                        style = MaterialTheme.typography.labelSmall,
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
            Column {
                ShimmerBox(modifier = Modifier.size(80.dp, 16.dp))
                Spacer(modifier = Modifier.height(4.dp))
                ShimmerBox(modifier = Modifier.size(60.dp, 12.dp))
            }
            Column(horizontalAlignment = Alignment.End) {
                ShimmerBox(modifier = Modifier.size(100.dp, 16.dp))
                Spacer(modifier = Modifier.height(4.dp))
                ShimmerBox(modifier = Modifier.size(70.dp, 12.dp))
            }
        }
    }
}

@Composable
private fun EmptyHoldingsCard(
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
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Icon(
                imageVector = Icons.Default.Inventory,
                contentDescription = null,
                modifier = Modifier.size(48.dp),
                tint = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = "No holdings yet",
                style = MaterialTheme.typography.titleMedium
            )
            Text(
                text = "Add your first holding or connect a broker to sync your portfolio",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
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
private fun NotificationRow(notification: AppNotificationData) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                shape = CircleShape,
                color = MaterialTheme.colorScheme.primaryContainer,
                modifier = Modifier.size(32.dp)
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(
                        imageVector = when (notification.type) {
                            "trade" -> Icons.Default.SwapHoriz
                            "alert" -> Icons.Default.Warning
                            else -> Icons.Default.Notifications
                        },
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = MaterialTheme.colorScheme.onPrimaryContainer
                    )
                }
            }

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = notification.title,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )
                Text(
                    text = notification.body,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Text(
                    text = notification.createdAt,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            if (!notification.isRead) {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primary)
                )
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
