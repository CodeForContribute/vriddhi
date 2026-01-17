package com.tensorportfolio.presentation.screens.dashboard

import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.domain.entities.Portfolio
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.util.Calendar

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
    onNavigateToAddHolding: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.loadDashboard()
    }

    Scaffold(
        floatingActionButton = {
            if (uiState.topHoldings.isNotEmpty()) {
                FloatingActionButton(
                    onClick = onNavigateToAddHolding,
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = Color.White,
                    shape = CircleShape,
                    modifier = Modifier.shadow(
                        elevation = 12.dp,
                        shape = CircleShape,
                        ambientColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f),
                        spotColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f)
                    )
                ) {
                    Icon(
                        imageVector = Icons.Default.Add,
                        contentDescription = "Add holding"
                    )
                }
            }
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(padding),
            contentPadding = PaddingValues(bottom = 100.dp)
        ) {
            // Header with Greeting & Portfolio Selector
            item {
                DashboardHeader(
                    portfolios = uiState.portfolios,
                    selectedPortfolioId = uiState.selectedPortfolioId,
                    onPortfolioSelect = viewModel::selectPortfolio,
                    onNotificationsClick = onNavigateToNotifications,
                    hasUnreadNotifications = uiState.recentNotifications.any { !it.isRead }
                )
            }

            // Hero Portfolio Card
            item {
                if (uiState.isLoading && uiState.portfolioSummary == null) {
                    HeroCardSkeleton()
                } else {
                    HeroPortfolioCard(
                        summary = uiState.portfolioSummary,
                        marketRegime = uiState.marketRegime
                    )
                }
            }

            // Quick Actions
            item {
                QuickActionsSection(
                    onOptimize = onNavigateToOptimize,
                    onAddHolding = onNavigateToAddHolding,
                    onConnect = onNavigateToBrokers,
                    onAnalyze = onNavigateToAnalyze
                )
            }

            // Market Insights (for new users or when portfolio is empty)
            if (uiState.topHoldings.isEmpty() && !uiState.isLoading) {
                item {
                    MarketInsightsSection()
                }

                item {
                    EmptyPortfolioSection(
                        onAddHolding = onNavigateToAddHolding,
                        onConnectBroker = onNavigateToBrokers
                    )
                }
            } else {
                // Top Holdings Section
                item {
                    SectionHeader(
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
                    items(uiState.topHoldings.take(5)) { holding ->
                        HoldingCard(
                            holding = holding,
                            onClick = { onNavigateToHolding(holding) }
                        )
                    }
                }

                // Top Movers Section
                if (uiState.portfolioSummary?.topGainer != null || uiState.portfolioSummary?.topLoser != null) {
                    item {
                        TopMoversSection(
                            topGainer = uiState.portfolioSummary?.topGainer,
                            topLoser = uiState.portfolioSummary?.topLoser
                        )
                    }
                }

                // Recent Alerts
                if (uiState.recentNotifications.isNotEmpty()) {
                    item {
                        SectionHeader(
                            title = "Recent Alerts",
                            action = "See All",
                            onActionClick = onNavigateToNotifications
                        )
                    }

                    items(uiState.recentNotifications.take(3)) { notification ->
                        AlertCard(notification = notification)
                    }
                }
            }
        }
    }
}

@Composable
private fun DashboardHeader(
    portfolios: List<Portfolio>,
    selectedPortfolioId: String?,
    onPortfolioSelect: (String) -> Unit,
    onNotificationsClick: () -> Unit,
    hasUnreadNotifications: Boolean
) {
    var showPortfolioSelector by remember { mutableStateOf(false) }
    val selectedPortfolio = portfolios.find { it.id == selectedPortfolioId }
    val greeting = getGreeting()

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 16.dp)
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
                    modifier = Modifier.clickable { showPortfolioSelector = true },
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = selectedPortfolio?.name ?: "Select Portfolio",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onBackground
                    )
                    Icon(
                        imageVector = Icons.Default.KeyboardArrowDown,
                        contentDescription = "Select portfolio",
                        modifier = Modifier.size(28.dp),
                        tint = MaterialTheme.colorScheme.primary
                    )
                }
            }

            Box {
                IconButton(
                    onClick = onNotificationsClick,
                    modifier = Modifier
                        .size(48.dp)
                        .background(
                            MaterialTheme.colorScheme.surfaceVariant,
                            CircleShape
                        )
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Notifications,
                        contentDescription = "Notifications",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                if (hasUnreadNotifications) {
                    Box(
                        modifier = Modifier
                            .align(Alignment.TopEnd)
                            .offset(x = (-4).dp, y = 4.dp)
                            .size(12.dp)
                            .background(Color(0xFFEF4444), CircleShape)
                            .border(2.dp, MaterialTheme.colorScheme.background, CircleShape)
                    )
                }
            }
        }
    }

    if (showPortfolioSelector) {
        PortfolioSelectorBottomSheet(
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
private fun PortfolioSelectorBottomSheet(
    portfolios: List<Portfolio>,
    selectedId: String?,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit
) {
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp),
        containerColor = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp)
                .padding(bottom = 32.dp)
        ) {
            Text(
                text = "Select Portfolio",
                style = MaterialTheme.typography.titleLarge,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(bottom = 16.dp)
            )

            portfolios.forEach { portfolio ->
                val isSelected = portfolio.id == selectedId
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = 4.dp)
                        .clickable { onSelect(portfolio.id) },
                    shape = RoundedCornerShape(16.dp),
                    color = if (isSelected) MaterialTheme.colorScheme.primaryContainer
                           else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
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
                                text = portfolio.name,
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                                color = if (isSelected) MaterialTheme.colorScheme.onPrimaryContainer
                                       else MaterialTheme.colorScheme.onSurface
                            )
                            portfolio.description?.let {
                                Text(
                                    text = it,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = if (isSelected) MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.7f)
                                           else MaterialTheme.colorScheme.onSurfaceVariant
                                )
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

@Composable
private fun HeroPortfolioCard(
    summary: PortfolioSummaryData?,
    marketRegime: MarketRegimeData?
) {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(2000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    val gradientColors = if (summary != null && summary.totalPnl >= BigDecimal.ZERO) {
        listOf(
            Color(0xFF1E40AF),
            Color(0xFF3B82F6),
            Color(0xFF0EA5E9)
        )
    } else if (summary != null) {
        listOf(
            Color(0xFF7F1D1D),
            Color(0xFFB91C1C),
            Color(0xFFDC2626)
        )
    } else {
        listOf(
            Color(0xFF1E3A8A),
            Color(0xFF2563EB),
            Color(0xFF3B82F6)
        )
    }

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 16.dp)
    ) {
        Card(
            modifier = Modifier
                .fillMaxWidth()
                .shadow(
                    elevation = 24.dp,
                    shape = RoundedCornerShape(24.dp),
                    ambientColor = gradientColors[1].copy(alpha = 0.3f),
                    spotColor = gradientColors[1].copy(alpha = 0.3f)
                ),
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        brush = Brush.linearGradient(
                            colors = gradientColors,
                            start = Offset(0f, 0f),
                            end = Offset(1000f, 1000f)
                        )
                    )
            ) {
                // Decorative elements
                Box(
                    modifier = Modifier
                        .size(200.dp)
                        .offset(x = 200.dp, y = (-50).dp)
                        .blur(60.dp)
                        .background(
                            Color.White.copy(alpha = 0.1f),
                            CircleShape
                        )
                )
                Box(
                    modifier = Modifier
                        .size(150.dp)
                        .offset(x = (-50).dp, y = 150.dp)
                        .blur(50.dp)
                        .background(
                            Color.White.copy(alpha = 0.08f),
                            CircleShape
                        )
                )

                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(24.dp)
                ) {
                    // Market Regime Badge
                    marketRegime?.let { regime ->
                        Surface(
                            shape = RoundedCornerShape(20.dp),
                            color = Color.White.copy(alpha = 0.2f),
                            modifier = Modifier.padding(bottom = 16.dp)
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(8.dp)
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

                    // Portfolio Value
                    Text(
                        text = "Portfolio Value",
                        style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.8f)
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = summary?.totalValue?.formatIndianCurrency() ?: "---",
                        style = MaterialTheme.typography.displaySmall,
                        fontWeight = FontWeight.Bold,
                        color = Color.White
                    )

                    Spacer(modifier = Modifier.height(24.dp))

                    // P&L Section
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        PnLColumn(
                            title = "Total Returns",
                            value = summary?.totalPnl,
                            percentage = summary?.totalPnlPercent
                        )
                        PnLColumn(
                            title = "Today",
                            value = summary?.dayPnl,
                            percentage = summary?.dayPnlPercent,
                            alignment = Alignment.End
                        )
                    }

                    // Stats Row
                    if (summary != null && summary.holdingsCount > 0) {
                        Spacer(modifier = Modifier.height(20.dp))
                        Surface(
                            shape = RoundedCornerShape(16.dp),
                            color = Color.White.copy(alpha = 0.15f)
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(16.dp),
                                horizontalArrangement = Arrangement.SpaceAround
                            ) {
                                StatColumn(
                                    value = "${summary.holdingsCount}",
                                    label = "Holdings"
                                )
                                Box(
                                    modifier = Modifier
                                        .width(1.dp)
                                        .height(32.dp)
                                        .background(Color.White.copy(alpha = 0.3f))
                                )
                                StatColumn(
                                    value = summary.investedValue.formatIndianCurrency(compact = true),
                                    label = "Invested"
                                )
                                Box(
                                    modifier = Modifier
                                        .width(1.dp)
                                        .height(32.dp)
                                        .background(Color.White.copy(alpha = 0.3f))
                                )
                                StatColumn(
                                    value = summary.currentValue.formatIndianCurrency(compact = true),
                                    label = "Current"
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
private fun PnLColumn(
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
private fun StatColumn(value: String, label: String) {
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
private fun HeroCardSkeleton() {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(1200, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 16.dp)
    ) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(24.dp),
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

@Composable
private fun QuickActionsSection(
    onOptimize: () -> Unit,
    onAddHolding: () -> Unit,
    onConnect: () -> Unit,
    onAnalyze: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 24.dp)
    ) {
        LazyRow(
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                QuickActionCard(
                    icon = Icons.AutoMirrored.Filled.TrendingUp,
                    title = "Optimize",
                    subtitle = "AI-powered",
                    gradientColors = listOf(Color(0xFF2563EB), Color(0xFF7C3AED)),
                    onClick = onOptimize
                )
            }
            item {
                QuickActionCard(
                    icon = Icons.Default.Add,
                    title = "Add",
                    subtitle = "Holdings",
                    gradientColors = listOf(Color(0xFF059669), Color(0xFF10B981)),
                    onClick = onAddHolding
                )
            }
            item {
                QuickActionCard(
                    icon = Icons.Default.Link,
                    title = "Connect",
                    subtitle = "Broker",
                    gradientColors = listOf(Color(0xFF7C3AED), Color(0xFFA855F7)),
                    onClick = onConnect
                )
            }
            item {
                QuickActionCard(
                    icon = Icons.Default.Analytics,
                    title = "Analyze",
                    subtitle = "Portfolio",
                    gradientColors = listOf(Color(0xFFF59E0B), Color(0xFFF97316)),
                    onClick = onAnalyze
                )
            }
        }
    }
}

@Composable
private fun QuickActionCard(
    icon: ImageVector,
    title: String,
    subtitle: String,
    gradientColors: List<Color>,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier
            .width(100.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(containerColor = Color.Transparent)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    brush = Brush.linearGradient(
                        colors = gradientColors
                    )
                )
                .padding(16.dp),
            contentAlignment = Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .background(Color.White.copy(alpha = 0.2f), CircleShape),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = icon,
                        contentDescription = title,
                        tint = Color.White,
                        modifier = Modifier.size(22.dp)
                    )
                }
                Spacer(modifier = Modifier.height(10.dp))
                Text(
                    text = title,
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.SemiBold,
                    color = Color.White
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.labelSmall,
                    color = Color.White.copy(alpha = 0.8f)
                )
            }
        }
    }
}

@Composable
private fun SectionHeader(
    title: String,
    action: String? = null,
    onActionClick: () -> Unit = {}
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(top = 8.dp, bottom = 12.dp),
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
            TextButton(onClick = onActionClick) {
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
private fun MarketInsightsSection() {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 16.dp)
    ) {
        Text(
            text = "Market Insights",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = 12.dp)
        )

        LazyRow(
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                InsightCard(
                    icon = Icons.Default.Lightbulb,
                    title = "Start Small",
                    description = "Begin with blue-chip stocks for stability and steady growth.",
                    backgroundColor = Color(0xFF0EA5E9).copy(alpha = 0.1f),
                    iconColor = Color(0xFF0EA5E9)
                )
            }
            item {
                InsightCard(
                    icon = Icons.Default.Diversity3,
                    title = "Diversify",
                    description = "Spread investments across sectors to reduce risk.",
                    backgroundColor = Color(0xFF8B5CF6).copy(alpha = 0.1f),
                    iconColor = Color(0xFF8B5CF6)
                )
            }
            item {
                InsightCard(
                    icon = Icons.Default.Timeline,
                    title = "Stay Consistent",
                    description = "Regular investing beats timing the market.",
                    backgroundColor = Color(0xFF10B981).copy(alpha = 0.1f),
                    iconColor = Color(0xFF10B981)
                )
            }
        }
    }
}

@Composable
private fun InsightCard(
    icon: ImageVector,
    title: String,
    description: String,
    backgroundColor: Color,
    iconColor: Color
) {
    Card(
        modifier = Modifier.width(240.dp),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = backgroundColor)
    ) {
        Row(
            modifier = Modifier.padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = iconColor,
                modifier = Modifier.size(24.dp)
            )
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
private fun EmptyPortfolioSection(
    onAddHolding: () -> Unit,
    onConnectBroker: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(top = 24.dp, bottom = 32.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Illustration placeholder
        Box(
            modifier = Modifier
                .size(160.dp)
                .background(
                    brush = Brush.radialGradient(
                        colors = listOf(
                            MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f),
                            Color.Transparent
                        )
                    )
                ),
            contentAlignment = Alignment.Center
        ) {
            Box(
                modifier = Modifier
                    .size(100.dp)
                    .background(
                        MaterialTheme.colorScheme.primaryContainer,
                        RoundedCornerShape(28.dp)
                    ),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Outlined.AccountBalance,
                    contentDescription = null,
                    modifier = Modifier.size(48.dp),
                    tint = MaterialTheme.colorScheme.primary
                )
            }
        }

        Spacer(modifier = Modifier.height(24.dp))

        Text(
            text = "Build Your Portfolio",
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center
        )

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = "Start your investment journey by adding your first holding or connecting your brokerage account",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(horizontal = 32.dp)
        )

        Spacer(modifier = Modifier.height(32.dp))

        // Primary CTA
        Button(
            onClick = onAddHolding,
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(16.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.primary
            )
        ) {
            Icon(
                imageVector = Icons.Default.Add,
                contentDescription = null,
                modifier = Modifier.size(20.dp)
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "Add Your First Holding",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold
            )
        }

        Spacer(modifier = Modifier.height(12.dp))

        // Secondary CTA
        OutlinedButton(
            onClick = onConnectBroker,
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.outline)
        ) {
            Icon(
                imageVector = Icons.Default.Link,
                contentDescription = null,
                modifier = Modifier.size(20.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "Connect Brokerage Account",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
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
            .padding(horizontal = 20.dp)
            .padding(bottom = 12.dp)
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
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Stock Symbol Badge
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .background(
                            if (isPositive) Color(0xFF22C55E).copy(alpha = 0.1f)
                            else Color(0xFFEF4444).copy(alpha = 0.1f),
                            RoundedCornerShape(12.dp)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = holding.symbol.take(2),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }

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
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Surface(
                        shape = RoundedCornerShape(6.dp),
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
}

@Composable
private fun HoldingCardSkeleton() {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(1200, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 12.dp),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                ShimmerBox(
                    modifier = Modifier.size(48.dp),
                    shape = RoundedCornerShape(12.dp),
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
                    shape = RoundedCornerShape(6.dp),
                    shimmerOffset = shimmerOffset
                )
            }
        }
    }
}

@Composable
private fun TopMoversSection(
    topGainer: HoldingSummaryData?,
    topLoser: HoldingSummaryData?
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(vertical = 16.dp)
    ) {
        Text(
            text = "Today's Movers",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = 12.dp)
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            topGainer?.let { gainer ->
                MoverCard(
                    modifier = Modifier.weight(1f),
                    symbol = gainer.symbol,
                    change = gainer.dayChangePercent,
                    isGainer = true
                )
            }
            topLoser?.let { loser ->
                MoverCard(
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
private fun MoverCard(
    modifier: Modifier = Modifier,
    symbol: String,
    change: BigDecimal,
    isGainer: Boolean
) {
    val backgroundColor = if (isGainer) Color(0xFF22C55E) else Color(0xFFEF4444)

    Card(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = backgroundColor.copy(alpha = 0.1f)
        )
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)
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
            Spacer(modifier = Modifier.height(8.dp))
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

@Composable
private fun AlertCard(notification: AppNotificationData) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp)
            .padding(bottom = 8.dp),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.Top
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .background(
                        when (notification.type) {
                            "trade" -> Color(0xFF2563EB).copy(alpha = 0.1f)
                            "alert" -> Color(0xFFF59E0B).copy(alpha = 0.1f)
                            else -> MaterialTheme.colorScheme.primaryContainer
                        },
                        RoundedCornerShape(12.dp)
                    ),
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
                    tint = when (notification.type) {
                        "trade" -> Color(0xFF2563EB)
                        "alert" -> Color(0xFFF59E0B)
                        else -> MaterialTheme.colorScheme.primary
                    }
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
