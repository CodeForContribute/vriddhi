package com.tensorportfolio.presentation.screens.analytics

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.time.LocalDate
import java.time.format.DateTimeFormatter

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
                title = { Text("Tax Center") },
                actions = {
                    // Fiscal Year Selector
                    Box {
                        TextButton(
                            onClick = { expanded = true }
                        ) {
                            Text(uiState.selectedFiscalYear)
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
                                    }
                                )
                            }
                        }
                    }
                }
            )
        }
    ) { padding ->
        if (uiState.isLoading) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        } else {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                // Tax Summary Section
                item {
                    TaxSummarySection(summary = uiState.taxSummary)
                }

                // Tax-Loss Harvesting Section
                item {
                    TaxHarvestingSection(
                        opportunities = uiState.harvestOpportunities,
                        onHarvest = onHarvestOpportunity
                    )
                }

                // Realized Gains Section
                item {
                    RealizedGainsSection(gains = uiState.realizedGains)
                }

                // Unrealized Gains Section
                item {
                    UnrealizedGainsSection(gains = uiState.unrealizedGainsByType)
                }

                // Tax Calendar Section
                item {
                    TaxCalendarSection(deadlines = uiState.taxDeadlines)
                }
            }
        }
    }
}

@Composable
fun TaxSummarySection(summary: TaxSummary?) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Tax Summary",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (summary != null) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                TaxTypeCard(
                    title = "Short Term",
                    subtitle = "Gains < 12 months",
                    amount = summary.stcgAmount,
                    taxAmount = summary.stcgTax,
                    taxRate = "15%",
                    color = Color(0xFFFF9800),
                    modifier = Modifier.weight(1f)
                )
                TaxTypeCard(
                    title = "Long Term",
                    subtitle = "Gains > 12 months",
                    amount = summary.ltcgAmount,
                    taxAmount = summary.ltcgTax,
                    taxRate = "10%",
                    color = Color(0xFF4CAF50),
                    exemptionUsed = summary.ltcgExemptionUsed,
                    modifier = Modifier.weight(1f)
                )
            }

            // Total Tax Liability
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer
                )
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
                            text = "Total Tax Liability",
                            style = MaterialTheme.typography.bodyMedium
                        )
                        Text(
                            text = "Estimated for FY",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.7f)
                        )
                    }
                    Text(
                        text = (summary.stcgTax + summary.ltcgTax).formatIndianCurrency(),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onPrimaryContainer
                    )
                }
            }
        } else {
            Text(
                text = "No tax data available",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun TaxTypeCard(
    title: String,
    subtitle: String,
    amount: BigDecimal,
    taxAmount: BigDecimal,
    taxRate: String,
    color: Color,
    exemptionUsed: BigDecimal? = null,
    modifier: Modifier = Modifier
) {
    Card(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(RoundedCornerShape(4.dp))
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

            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Gains",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = amount.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.Medium
                    )
                }

                if (exemptionUsed != null) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(
                            text = "Exemption",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Text(
                            text = "-${exemptionUsed.formatIndianCurrency(compact = true)}",
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.Medium,
                            color = Color(0xFF4CAF50)
                        )
                    }
                }

                HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Tax @ $taxRate",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = taxAmount.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Bold,
                        color = color
                    )
                }
            }
        }
    }
}

@Composable
fun TaxHarvestingSection(
    opportunities: List<TaxHarvestOpportunity>,
    onHarvest: (TaxHarvestOpportunity) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Tax-Loss Harvesting",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            if (opportunities.isNotEmpty()) {
                val totalSavings = opportunities.sumOf { it.potentialSavings }
                Text(
                    text = "Save ${totalSavings.formatIndianCurrency(compact = true)}",
                    style = MaterialTheme.typography.labelMedium,
                    color = Color(0xFF4CAF50)
                )
            }
        }

        if (opportunities.isEmpty()) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp)
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.CheckCircle,
                        contentDescription = null,
                        tint = Color(0xFF4CAF50)
                    )
                    Text(
                        text = "No tax-loss harvesting opportunities available",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                opportunities.forEach { opportunity ->
                    HarvestOpportunityCard(
                        opportunity = opportunity,
                        onHarvest = { onHarvest(opportunity) }
                    )
                }
            }
        }
    }
}

@Composable
fun HarvestOpportunityCard(
    opportunity: TaxHarvestOpportunity,
    onHarvest: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = opportunity.symbol,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Loss:",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = opportunity.unrealizedLoss.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFFF44336)
                    )
                }

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Tax Saving:",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = opportunity.potentialSavings.formatIndianCurrency(compact = true),
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.Medium,
                        color = Color(0xFF4CAF50)
                    )
                }
            }

            Column(horizontalAlignment = Alignment.End) {
                Text(
                    text = if (opportunity.isLongTerm) "LTCG" else "STCG",
                    style = MaterialTheme.typography.labelSmall,
                    color = if (opportunity.isLongTerm) Color(0xFF4CAF50) else Color(0xFFFF9800),
                    modifier = Modifier
                        .clip(RoundedCornerShape(4.dp))
                        .background(
                            if (opportunity.isLongTerm)
                                Color(0xFF4CAF50).copy(alpha = 0.1f)
                            else
                                Color(0xFFFF9800).copy(alpha = 0.1f)
                        )
                        .padding(horizontal = 8.dp, vertical = 4.dp)
                )

                Spacer(modifier = Modifier.height(8.dp))

                Button(
                    onClick = onHarvest,
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)
                ) {
                    Text("Harvest", style = MaterialTheme.typography.labelMedium)
                }
            }
        }
    }
}

@Composable
fun RealizedGainsSection(gains: List<RealizedGain>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Realized Gains",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        if (gains.isEmpty()) {
            Text(
                text = "No realized gains this fiscal year",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        } else {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp)
            ) {
                Column {
                    // Header
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .background(MaterialTheme.colorScheme.surfaceVariant)
                            .padding(horizontal = 12.dp, vertical = 8.dp)
                    ) {
                        Text(
                            text = "Symbol",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.weight(1f)
                        )
                        Text(
                            text = "Type",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.width(60.dp)
                        )
                        Text(
                            text = "Gain",
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.width(80.dp)
                        )
                    }

                    gains.take(5).forEach { gain ->
                        RealizedGainRow(gain = gain)
                        HorizontalDivider()
                    }

                    if (gains.size > 5) {
                        TextButton(
                            onClick = { /* View all */ },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text("View All ${gains.size} Transactions")
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun RealizedGainRow(gain: RealizedGain) {
    val gainColor = if (gain.gainAmount >= BigDecimal.ZERO) Color(0xFF4CAF50) else Color(0xFFF44336)
    val typeColor = if (gain.isLongTerm) Color(0xFF4CAF50) else Color(0xFFFF9800)

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = gain.symbol,
                style = MaterialTheme.typography.bodyMedium
            )
            Text(
                text = gain.saleDate.format(DateTimeFormatter.ofPattern("dd/MM/yyyy")),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        Text(
            text = if (gain.isLongTerm) "LTCG" else "STCG",
            style = MaterialTheme.typography.labelSmall,
            color = typeColor,
            modifier = Modifier.width(60.dp)
        )

        Text(
            text = gain.gainAmount.formatIndianCurrency(compact = true),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
            color = gainColor,
            modifier = Modifier.width(80.dp)
        )
    }
}

@Composable
fun UnrealizedGainsSection(gains: Map<String, BigDecimal>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Unrealized Gains by Tax Type",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            UnrealizedGainCard(
                title = "STCG",
                subtitle = "< 12 months",
                amount = gains["stcg"] ?: BigDecimal.ZERO,
                color = Color(0xFFFF9800),
                modifier = Modifier.weight(1f)
            )
            UnrealizedGainCard(
                title = "LTCG",
                subtitle = "> 12 months",
                amount = gains["ltcg"] ?: BigDecimal.ZERO,
                color = Color(0xFF4CAF50),
                modifier = Modifier.weight(1f)
            )
        }
    }
}

@Composable
fun UnrealizedGainCard(
    title: String,
    subtitle: String,
    amount: BigDecimal,
    color: Color,
    modifier: Modifier = Modifier
) {
    val textColor = if (amount >= BigDecimal.ZERO) Color(0xFF4CAF50) else Color(0xFFF44336)

    Card(
        modifier = modifier,
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(8.dp)
                        .clip(RoundedCornerShape(4.dp))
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

            Text(
                text = amount.formatIndianCurrency(compact = true),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = textColor
            )
        }
    }
}

@Composable
fun TaxCalendarSection(deadlines: List<TaxDeadline>) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Tax Calendar",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(12.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                deadlines.forEach { deadline ->
                    TaxDeadlineRow(deadline = deadline)
                }
            }
        }
    }
}

@Composable
fun TaxDeadlineRow(deadline: TaxDeadline) {
    val isPast = deadline.date.isBefore(LocalDate.now())
    val isUpcoming = !isPast && deadline.date.isBefore(LocalDate.now().plusDays(30))

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = if (isPast) Icons.Default.CheckCircle else Icons.Default.DateRange,
            contentDescription = null,
            tint = when {
                isPast -> Color(0xFF4CAF50)
                isUpcoming -> Color(0xFFFF9800)
                else -> MaterialTheme.colorScheme.onSurfaceVariant
            },
            modifier = Modifier.size(20.dp)
        )

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = deadline.title,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = if (isUpcoming) FontWeight.Medium else FontWeight.Normal
            )
            Text(
                text = deadline.description,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Text(
            text = deadline.date.format(DateTimeFormatter.ofPattern("dd MMM")),
            style = MaterialTheme.typography.labelMedium,
            color = when {
                isPast -> MaterialTheme.colorScheme.onSurfaceVariant
                isUpcoming -> Color(0xFFFF9800)
                else -> MaterialTheme.colorScheme.onSurface
            }
        )
    }
}
