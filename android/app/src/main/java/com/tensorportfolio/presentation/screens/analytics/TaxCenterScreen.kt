package com.tensorportfolio.presentation.screens.analytics

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.theme.TensorGradients
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TaxCenterScreen(
    onHarvestOpportunity: (TaxHarvestOpportunity) -> Unit = {},
    viewModel: TaxCenterViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    var expanded by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.loadTaxData()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(32.dp)
                                .clip(CircleShape)
                                .background(
                                    Brush.linearGradient(
                                        colors = listOf(
                                            Color(0xFF22C55E),
                                            Color(0xFF10B981)
                                        )
                                    )
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                Icons.Outlined.AccountBalance,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                                tint = Color.White
                            )
                        }
                        Text(
                            text = "Tax Center",
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                    }
                },
                actions = {
                    // Fiscal Year Selector
                    Surface(
                        color = MaterialTheme.colorScheme.primaryContainer,
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Box {
                            TextButton(
                                onClick = { expanded = true }
                            ) {
                                Text(
                                    uiState.selectedFiscalYear,
                                    fontWeight = FontWeight.SemiBold
                                )
                                Icon(
                                    imageVector = Icons.Default.ArrowDropDown,
                                    contentDescription = null
                                )
                            }
                            DropdownMenu(
                                expanded = expanded,
                                onDismissRequest = { expanded = false }
                            ) {
                                uiState.availableFiscalYears.forEach { year ->
                                    DropdownMenuItem(
                                        text = { Text(year) },
                                        onClick = {
                                            viewModel.selectFiscalYear(year)
                                            expanded = false
                                        },
                                        leadingIcon = {
                                            if (year == uiState.selectedFiscalYear) {
                                                Icon(
                                                    Icons.Default.Check,
                                                    contentDescription = null,
                                                    tint = MaterialTheme.colorScheme.primary
                                                )
                                            }
                                        }
                                    )
                                }
                            }
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Color.Transparent
                )
            )
        }
    ) { padding ->
        if (uiState.isLoading) {
            TaxCenterLoadingState(modifier = Modifier.padding(padding))
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                // Tax Summary Hero Section
                item {
                    PremiumTaxSummarySection(summary = uiState.taxSummary)
                }

                // Tax-Loss Harvesting Section
                item {
                    PremiumHarvestingSection(
                        opportunities = uiState.harvestOpportunities,
                        onHarvest = onHarvestOpportunity
                    )
                }

                // Unrealized Gains Section
                item {
                    PremiumUnrealizedGainsSection(gains = uiState.unrealizedGainsByType)
                }

                // Realized Gains Section
                item {
                    PremiumRealizedGainsSection(gains = uiState.realizedGains)
                }

                // Tax Calendar Timeline Section
                item {
                    PremiumTaxCalendarSection(deadlines = uiState.taxDeadlines)
                }

                // Bottom spacing
                item {
                    Spacer(modifier = Modifier.height(16.dp))
                }
            }
        }
    }
}

@Composable
fun TaxCenterLoadingState(modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            repeat(2) {
                ShimmerBox(
                    modifier = Modifier
                        .weight(1f)
                        .height(160.dp),
                    shape = RoundedCornerShape(16.dp)
                )
            }
        }

        ShimmerBox(
            modifier = Modifier
                .fillMaxWidth()
                .height(80.dp),
            shape = RoundedCornerShape(16.dp)
        )

        ShimmerBox(
            modifier = Modifier
                .fillMaxWidth()
                .height(200.dp),
            shape = RoundedCornerShape(16.dp)
        )
    }
}

@Composable
fun PremiumTaxSummarySection(summary: TaxSummary?) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Tax Summary",
            icon = Icons.Outlined.Receipt
        )

        if (summary != null) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                PremiumTaxTypeCard(
                    title = "Short Term",
                    subtitle = "Gains < 12 months",
                    amount = summary.stcgAmount,
                    taxAmount = summary.stcgTax,
                    taxRate = "15%",
                    color = Color(0xFFF59E0B),
                    icon = Icons.Outlined.Speed,
                    modifier = Modifier.weight(1f)
                )
                PremiumTaxTypeCard(
                    title = "Long Term",
                    subtitle = "Gains > 12 months",
                    amount = summary.ltcgAmount,
                    taxAmount = summary.ltcgTax,
                    taxRate = "10%",
                    color = Color(0xFF22C55E),
                    icon = Icons.Outlined.Schedule,
                    exemptionUsed = summary.ltcgExemptionUsed,
                    modifier = Modifier.weight(1f)
                )
            }

            // Total Tax Liability Card
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = Color.Transparent
                )
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(
                            Brush.linearGradient(TensorGradients.PrimaryGradient)
                        )
                        .padding(20.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column {
                            Text(
                                text = "Total Tax Liability",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = Color.White
                            )
                            Text(
                                text = "Estimated for ${java.time.LocalDate.now().year}-${java.time.LocalDate.now().year + 1}",
                                style = MaterialTheme.typography.labelSmall,
                                color = Color.White.copy(alpha = 0.7f)
                            )
                        }
                        AnimatedCounter(
                            value = (summary.stcgTax + summary.ltcgTax).toDouble(),
                            prefix = "₹",
                            style = MaterialTheme.typography.headlineMedium.copy(
                                fontWeight = FontWeight.Bold,
                                color = Color.White
                            )
                        )
                    }
                }
            }
        } else {
            EmptyState(
                icon = Icons.Outlined.Receipt,
                title = "No Tax Data",
                message = "Tax information will appear once you have portfolio activity"
            )
        }
    }
}

@Composable
fun PremiumTaxTypeCard(
    title: String,
    subtitle: String,
    amount: BigDecimal,
    taxAmount: BigDecimal,
    taxRate: String,
    color: Color,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    exemptionUsed: BigDecimal? = null,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = color.copy(alpha = 0.08f)
        ),
        border = BorderStroke(1.dp, color.copy(alpha = 0.2f))
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .clip(CircleShape)
                        .background(color.copy(alpha = 0.2f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        icon,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = color
                    )
                }
                Column {
                    Text(
                        text = title,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = subtitle,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                TaxDetailRow(
                    label = "Gains",
                    value = amount.formatIndianCurrency(compact = true)
                )

                exemptionUsed?.let { exemption ->
                    TaxDetailRow(
                        label = "Exemption",
                        value = "-${exemption.formatIndianCurrency(compact = true)}",
                        valueColor = Color(0xFF22C55E)
                    )
                }

                HorizontalDivider(color = color.copy(alpha = 0.2f))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Tax @ $taxRate",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = taxAmount.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = color
                    )
                }
            }
        }
    }
}

@Composable
fun TaxDetailRow(
    label: String,
    value: String,
    valueColor: Color = MaterialTheme.colorScheme.onSurface
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontWeight = FontWeight.Medium,
            color = valueColor
        )
    }
}

@Composable
fun PremiumHarvestingSection(
    opportunities: List<TaxHarvestOpportunity>,
    onHarvest: (TaxHarvestOpportunity) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            SectionHeader(
                title = "Tax-Loss Harvesting",
                icon = Icons.Outlined.Savings
            )

            if (opportunities.isNotEmpty()) {
                val totalSavings = opportunities.sumOf { it.potentialSavings }
                Surface(
                    color = Color(0xFF22C55E).copy(alpha = 0.15f),
                    shape = RoundedCornerShape(8.dp)
                ) {
                    Text(
                        text = "Save ${totalSavings.formatIndianCurrency(compact = true)}",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFF22C55E),
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                    )
                }
            }
        }

        if (opportunities.isEmpty()) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = Color(0xFF22C55E).copy(alpha = 0.08f)
                ),
                border = BorderStroke(1.dp, Color(0xFF22C55E).copy(alpha = 0.2f))
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(20.dp),
                    horizontalArrangement = Arrangement.spacedBy(16.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(48.dp)
                            .clip(CircleShape)
                            .background(Color(0xFF22C55E).copy(alpha = 0.2f)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            Icons.Default.CheckCircle,
                            contentDescription = null,
                            modifier = Modifier.size(24.dp),
                            tint = Color(0xFF22C55E)
                        )
                    }
                    Column {
                        Text(
                            text = "No Harvesting Opportunities",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = "Your portfolio has no unrealized losses to harvest",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                opportunities.forEach { opportunity ->
                    PremiumHarvestCard(
                        opportunity = opportunity,
                        onHarvest = { onHarvest(opportunity) }
                    )
                }
            }
        }
    }
}

@Composable
fun PremiumHarvestCard(
    opportunity: TaxHarvestOpportunity,
    onHarvest: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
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
                // Symbol Badge
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(Color(0xFFEF4444).copy(alpha = 0.15f)),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = opportunity.symbol.take(2),
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        color = Color(0xFFEF4444)
                    )
                }

                Column {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = opportunity.symbol,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold
                        )
                        TaxBadge(
                            type = if (opportunity.isLongTerm) "LTCG" else "STCG",
                            isLongTerm = opportunity.isLongTerm
                        )
                    }

                    Spacer(modifier = Modifier.height(4.dp))

                    Row(
                        horizontalArrangement = Arrangement.spacedBy(16.dp)
                    ) {
                        Column {
                            Text(
                                text = "Unrealized Loss",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = opportunity.unrealizedLoss.formatIndianCurrency(compact = true),
                                style = MaterialTheme.typography.bodySmall,
                                fontWeight = FontWeight.Medium,
                                color = Color(0xFFEF4444)
                            )
                        }

                        Column {
                            Text(
                                text = "Tax Savings",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                text = opportunity.potentialSavings.formatIndianCurrency(compact = true),
                                style = MaterialTheme.typography.bodySmall,
                                fontWeight = FontWeight.Bold,
                                color = Color(0xFF22C55E)
                            )
                        }
                    }
                }
            }

            GradientButton(
                text = "Harvest",
                onClick = onHarvest,
                gradient = Brush.linearGradient(TensorGradients.SuccessGradient),
                modifier = Modifier.width(90.dp)
            )
        }
    }
}

@Composable
fun PremiumUnrealizedGainsSection(gains: Map<String, BigDecimal>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Unrealized Gains",
            icon = Icons.Outlined.TrendingUp
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            val stcg = gains["stcg"] ?: BigDecimal.ZERO
            val ltcg = gains["ltcg"] ?: BigDecimal.ZERO

            PremiumUnrealizedCard(
                title = "STCG",
                subtitle = "< 12 months",
                amount = stcg,
                color = Color(0xFFF59E0B),
                modifier = Modifier.weight(1f)
            )
            PremiumUnrealizedCard(
                title = "LTCG",
                subtitle = "> 12 months",
                amount = ltcg,
                color = Color(0xFF22C55E),
                modifier = Modifier.weight(1f)
            )
        }
    }
}

@Composable
fun PremiumUnrealizedCard(
    title: String,
    subtitle: String,
    amount: BigDecimal,
    color: Color,
    modifier: Modifier = Modifier
) {
    val isPositive = amount >= BigDecimal.ZERO
    val valueColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Card(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = color.copy(alpha = 0.08f)
        ),
        border = BorderStroke(1.dp, color.copy(alpha = 0.2f))
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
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
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Text(
                text = subtitle,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            AnimatedCounter(
                value = amount.toDouble(),
                prefix = "₹",
                style = MaterialTheme.typography.titleLarge.copy(
                    fontWeight = FontWeight.Bold,
                    color = valueColor
                )
            )
        }
    }
}

@Composable
fun PremiumRealizedGainsSection(gains: List<RealizedGain>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Realized Gains",
            icon = Icons.Outlined.AttachMoney
        )

        if (gains.isEmpty()) {
            EmptyState(
                icon = Icons.Outlined.AttachMoney,
                title = "No Realized Gains",
                message = "Realized gains will appear after you sell holdings"
            )
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                )
            ) {
                Column {
                    gains.take(5).forEachIndexed { index, gain ->
                        PremiumRealizedGainRow(gain = gain)
                        if (index < gains.size - 1 && index < 4) {
                            HorizontalDivider(
                                modifier = Modifier.padding(horizontal = 16.dp),
                                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                            )
                        }
                    }

                    if (gains.size > 5) {
                        TextButton(
                            onClick = { /* View all */ },
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(8.dp)
                        ) {
                            Text("View All ${gains.size} Transactions")
                            Icon(
                                Icons.Default.ChevronRight,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun PremiumRealizedGainRow(gain: RealizedGain) {
    val isProfit = gain.gainAmount >= BigDecimal.ZERO
    val gainColor = if (isProfit) Color(0xFF22C55E) else Color(0xFFEF4444)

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
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(gainColor.copy(alpha = 0.15f)),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = gain.symbol.take(2),
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Bold,
                    color = gainColor
                )
            }

            Column {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = gain.symbol,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    TaxBadge(
                        type = if (gain.isLongTerm) "LTCG" else "STCG",
                        isLongTerm = gain.isLongTerm
                    )
                }
                Text(
                    text = gain.saleDate.format(DateTimeFormatter.ofPattern("dd MMM yyyy")),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Column(horizontalAlignment = Alignment.End) {
            Text(
                text = gain.gainAmount.formatIndianCurrency(compact = true),
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Bold,
                color = gainColor
            )
            Row(
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    if (isProfit) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                    contentDescription = null,
                    modifier = Modifier.size(12.dp),
                    tint = gainColor
                )
                Text(
                    text = if (isProfit) "Profit" else "Loss",
                    style = MaterialTheme.typography.labelSmall,
                    color = gainColor
                )
            }
        }
    }
}

@Composable
fun PremiumTaxCalendarSection(deadlines: List<TaxDeadline>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionHeader(
            title = "Tax Calendar",
            icon = Icons.Outlined.CalendarMonth
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
            )
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(0.dp)
            ) {
                deadlines.forEachIndexed { index, deadline ->
                    TaxTimelineItem(
                        deadline = deadline,
                        isLast = index == deadlines.size - 1
                    )
                }
            }
        }
    }
}

@Composable
fun TaxTimelineItem(
    deadline: TaxDeadline,
    isLast: Boolean
) {
    val today = LocalDate.now()
    val isPast = deadline.date.isBefore(today)
    val isUpcoming = !isPast && deadline.date.isBefore(today.plusDays(30))
    val daysUntil = ChronoUnit.DAYS.between(today, deadline.date)

    val statusColor = when {
        isPast -> Color(0xFF22C55E)
        isUpcoming -> Color(0xFFF59E0B)
        else -> MaterialTheme.colorScheme.primary
    }

    Row(modifier = Modifier.fillMaxWidth()) {
        // Timeline indicator
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier = Modifier.width(40.dp)
        ) {
            Box(
                modifier = Modifier
                    .size(20.dp)
                    .clip(CircleShape)
                    .background(
                        if (isPast) statusColor
                        else statusColor.copy(alpha = 0.2f)
                    )
                    .then(
                        if (!isPast) Modifier.border(
                            width = 2.dp,
                            color = statusColor,
                            shape = CircleShape
                        ) else Modifier
                    ),
                contentAlignment = Alignment.Center
            ) {
                if (isPast) {
                    Icon(
                        Icons.Default.Check,
                        contentDescription = null,
                        modifier = Modifier.size(12.dp),
                        tint = Color.White
                    )
                }
            }

            if (!isLast) {
                Box(
                    modifier = Modifier
                        .width(2.dp)
                        .height(60.dp)
                        .background(
                            if (isPast) statusColor.copy(alpha = 0.5f)
                            else MaterialTheme.colorScheme.outlineVariant
                        )
                )
            }
        }

        // Content
        Column(
            modifier = Modifier
                .weight(1f)
                .padding(start = 12.dp, bottom = if (isLast) 0.dp else 16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = deadline.title,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = if (isUpcoming) FontWeight.Bold else FontWeight.SemiBold,
                        color = if (isPast)
                            MaterialTheme.colorScheme.onSurfaceVariant
                        else MaterialTheme.colorScheme.onSurface
                    )
                    Text(
                        text = deadline.description,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = deadline.date.format(DateTimeFormatter.ofPattern("dd MMM")),
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Medium,
                        color = statusColor
                    )

                    if (!isPast && daysUntil <= 30) {
                        Surface(
                            color = statusColor.copy(alpha = 0.15f),
                            shape = RoundedCornerShape(4.dp)
                        ) {
                            Text(
                                text = if (daysUntil == 0L) "Today" else "${daysUntil}d left",
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.Bold,
                                color = statusColor,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}
