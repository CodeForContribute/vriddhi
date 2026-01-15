package com.tensorportfolio.presentation.screens.trade

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.domain.entities.Holding
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal

enum class TradeSide { BUY, SELL }
enum class OrderType(val displayName: String) { MARKET("Market"), LIMIT("Limit") }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TradeScreen(
    symbol: String,
    side: TradeSide,
    holding: Holding? = null,
    viewModel: TradeViewModel = koinViewModel(),
    onBack: () -> Unit = {},
    onSuccess: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()
    var showTOTPDialog by remember { mutableStateOf(false) }

    LaunchedEffect(symbol, holding) {
        viewModel.initialize(symbol, side, holding)
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("${side.name} $symbol") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.Close, contentDescription = "Close")
                    }
                }
            )
        },
        bottomBar = {
            Surface(
                shadowElevation = 8.dp
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    uiState.errorMessage?.let { error ->
                        Text(
                            text = error,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.error
                        )
                    }

                    Button(
                        onClick = {
                            if (uiState.preview != null) {
                                showTOTPDialog = true
                            } else {
                                viewModel.previewTrade()
                            }
                        },
                        modifier = Modifier.fillMaxWidth(),
                        enabled = uiState.isValidOrder && !uiState.isLoading,
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (side == TradeSide.BUY) Color(0xFF22C55E)
                            else Color(0xFFEF4444)
                        ),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        if (uiState.isLoading) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(24.dp),
                                color = MaterialTheme.colorScheme.onPrimary
                            )
                        } else {
                            Text(
                                text = if (uiState.preview != null)
                                    "Place ${side.name} Order" else "Preview Order",
                                style = MaterialTheme.typography.labelLarge
                            )
                        }
                    }
                }
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
        ) {
            // Symbol Header
            SymbolHeader(
                symbol = symbol,
                name = holding?.name,
                currentPrice = uiState.currentPrice,
                dayChange = uiState.dayChange,
                dayChangePercent = uiState.dayChangePercent
            )

            HorizontalDivider()

            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                // Order Type
                OrderTypeSelector(
                    selectedType = uiState.orderType,
                    onTypeChange = { viewModel.setOrderType(it) },
                    limitPrice = uiState.limitPrice,
                    onLimitPriceChange = { viewModel.setLimitPrice(it) }
                )

                // Quantity Input
                QuantityInput(
                    quantity = uiState.quantity,
                    onQuantityChange = { viewModel.setQuantity(it) },
                    maxQuantity = if (side == TradeSide.SELL) holding?.quantity else null,
                    currentPrice = uiState.currentPrice
                )

                // Preview Card
                uiState.preview?.let { preview ->
                    TradePreviewCard(preview = preview)
                }

                // Tax Impact (for sell orders)
                if (side == TradeSide.SELL) {
                    uiState.preview?.taxImpact?.let { taxImpact ->
                        TaxImpactCard(taxImpact = taxImpact)
                    }
                }
            }
        }
    }

    // TOTP Dialog
    if (showTOTPDialog) {
        TOTPVerificationDialog(
            onVerify = { code ->
                showTOTPDialog = false
                viewModel.executeTrade(code) { success ->
                    if (success) onSuccess()
                }
            },
            onDismiss = { showTOTPDialog = false }
        )
    }
}

@Composable
private fun SymbolHeader(
    symbol: String,
    name: String?,
    currentPrice: BigDecimal?,
    dayChange: BigDecimal?,
    dayChangePercent: BigDecimal?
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
                text = symbol,
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            name?.let {
                Text(
                    text = it,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        currentPrice?.let { price ->
            Column(horizontalAlignment = Alignment.End) {
                Text(
                    text = price.formatIndianCurrency(),
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold
                )
                dayChange?.let { change ->
                    dayChangePercent?.let { pct ->
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                if (change >= BigDecimal.ZERO) Icons.Default.ArrowUpward
                                else Icons.Default.ArrowDownward,
                                contentDescription = null,
                                modifier = Modifier.size(14.dp),
                                tint = if (change >= BigDecimal.ZERO)
                                    Color(0xFF22C55E) else Color(0xFFEF4444)
                            )
                            Text(
                                text = "${change.formatIndianCurrency()} (${pct.formatPercent()})",
                                style = MaterialTheme.typography.labelSmall,
                                color = if (change >= BigDecimal.ZERO)
                                    Color(0xFF22C55E) else Color(0xFFEF4444)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun OrderTypeSelector(
    selectedType: OrderType,
    onTypeChange: (OrderType) -> Unit,
    limitPrice: String,
    onLimitPriceChange: (String) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Order Type",
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.Medium
        )

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OrderType.entries.forEach { type ->
                FilterChip(
                    selected = selectedType == type,
                    onClick = { onTypeChange(type) },
                    label = { Text(type.displayName) },
                    modifier = Modifier.weight(1f)
                )
            }
        }

        if (selectedType == OrderType.LIMIT) {
            OutlinedTextField(
                value = limitPrice,
                onValueChange = onLimitPriceChange,
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Limit Price") },
                prefix = { Text("") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )
        }
    }
}

@Composable
private fun QuantityInput(
    quantity: String,
    onQuantityChange: (String) -> Unit,
    maxQuantity: BigDecimal?,
    currentPrice: BigDecimal?
) {
    val quantityValue = quantity.toIntOrNull() ?: 0
    val estimatedValue = currentPrice?.let { it * BigDecimal(quantityValue) } ?: BigDecimal.ZERO

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = "Quantity",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium
            )
            maxQuantity?.let { max ->
                TextButton(
                    onClick = { onQuantityChange(max.toInt().toString()) }
                ) {
                    Text("Max: ${max.toInt()}")
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(
                onClick = {
                    val current = quantity.toIntOrNull() ?: 0
                    if (current > 1) onQuantityChange((current - 1).toString())
                }
            ) {
                Icon(Icons.Default.RemoveCircle, contentDescription = "Decrease")
            }

            OutlinedTextField(
                value = quantity,
                onValueChange = { value ->
                    val newValue = value.filter { it.isDigit() }
                    maxQuantity?.let { max ->
                        if (newValue.toIntOrNull()?.let { it <= max.toInt() } != false) {
                            onQuantityChange(newValue)
                        }
                    } ?: onQuantityChange(newValue)
                },
                modifier = Modifier.weight(1f),
                textStyle = MaterialTheme.typography.headlineSmall.copy(
                    textAlign = TextAlign.Center,
                    fontWeight = FontWeight.Bold
                ),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )

            IconButton(
                onClick = {
                    val current = quantity.toIntOrNull() ?: 0
                    val newValue = current + 1
                    maxQuantity?.let { max ->
                        if (newValue <= max.toInt()) onQuantityChange(newValue.toString())
                    } ?: onQuantityChange(newValue.toString())
                }
            ) {
                Icon(Icons.Default.AddCircle, contentDescription = "Increase")
            }
        }

        // Quick quantity buttons
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            listOf(10, 25, 50, 100).forEach { qty ->
                AssistChip(
                    onClick = { onQuantityChange(qty.toString()) },
                    label = { Text(qty.toString()) },
                    modifier = Modifier.weight(1f)
                )
            }
        }

        // Estimated value
        if (quantityValue > 0) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Estimated Value",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = estimatedValue.formatIndianCurrency(),
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }
        }
    }
}

@Composable
private fun TradePreviewCard(preview: TradePreviewData) {
    Card(
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Order Summary",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )

            PreviewRow("Trade Value", preview.tradeValue.formatIndianCurrency())

            HorizontalDivider()

            PreviewRow("Brokerage", preview.brokerage.formatIndianCurrency())
            PreviewRow("STT", preview.stt.formatIndianCurrency())
            PreviewRow("Exchange Charges", preview.exchangeCharges.formatIndianCurrency())
            PreviewRow("GST", preview.gst.formatIndianCurrency())
            PreviewRow("Stamp Duty", preview.stampDuty.formatIndianCurrency())
            PreviewRow("SEBI Fees", preview.sebiFees.formatIndianCurrency())

            HorizontalDivider()

            PreviewRow(
                "Total Charges",
                preview.totalCharges.formatIndianCurrency(),
                isBold = true
            )

            HorizontalDivider()

            PreviewRow(
                "Total Amount",
                preview.totalAmount.formatIndianCurrency(),
                isBold = true,
                isLarge = true
            )
        }
    }
}

@Composable
private fun PreviewRow(
    label: String,
    value: String,
    isBold: Boolean = false,
    isLarge: Boolean = false
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = if (isLarge) MaterialTheme.typography.bodyLarge
            else MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value,
            style = if (isLarge) MaterialTheme.typography.bodyLarge
            else MaterialTheme.typography.bodyMedium,
            fontWeight = if (isBold) FontWeight.SemiBold else FontWeight.Normal
        )
    }
}

@Composable
private fun TaxImpactCard(taxImpact: TaxImpactData) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFFF97316).copy(alpha = 0.1f)
        ),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    Icons.Default.Info,
                    contentDescription = null,
                    tint = Color(0xFFF97316)
                )
                Text(
                    text = "Tax Impact",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Type",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = taxImpact.taxTypeDisplay,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                    color = if (taxImpact.taxType == "ltcg") Color(0xFF22C55E)
                    else Color(0xFFF97316)
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Gain Amount",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = taxImpact.gainAmount.formatIndianCurrency(),
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (taxImpact.gainAmount >= BigDecimal.ZERO)
                        Color(0xFF22C55E) else Color(0xFFEF4444)
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Estimated Tax",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = taxImpact.estimatedTax.formatIndianCurrency(),
                    style = MaterialTheme.typography.bodyMedium
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Text(
                    text = "Holding Period",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${taxImpact.holdingPeriodDays} days",
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}

@Composable
private fun TOTPVerificationDialog(
    onVerify: (String) -> Unit,
    onDismiss: () -> Unit
) {
    var totpCode by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        icon = {
            Icon(
                Icons.Default.Lock,
                contentDescription = null,
                modifier = Modifier.size(48.dp),
                tint = MaterialTheme.colorScheme.primary
            )
        },
        title = {
            Text(
                text = "2FA Verification",
                textAlign = TextAlign.Center
            )
        },
        text = {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Text(
                    text = "Enter the 6-digit code from your authenticator app to confirm this trade",
                    style = MaterialTheme.typography.bodyMedium,
                    textAlign = TextAlign.Center
                )

                OutlinedTextField(
                    value = totpCode,
                    onValueChange = { if (it.length <= 6) totpCode = it.filter { c -> c.isDigit() } },
                    modifier = Modifier.fillMaxWidth(),
                    textStyle = MaterialTheme.typography.headlineSmall.copy(
                        textAlign = TextAlign.Center,
                        fontWeight = FontWeight.Bold
                    ),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )
            }
        },
        confirmButton = {
            Button(
                onClick = { onVerify(totpCode) },
                enabled = totpCode.length == 6
            ) {
                Text("Verify & Execute")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}

// Data classes
data class TradePreviewData(
    val tradeValue: BigDecimal,
    val brokerage: BigDecimal,
    val stt: BigDecimal,
    val exchangeCharges: BigDecimal,
    val gst: BigDecimal,
    val stampDuty: BigDecimal,
    val sebiFees: BigDecimal,
    val totalCharges: BigDecimal,
    val totalAmount: BigDecimal,
    val taxImpact: TaxImpactData?
)

data class TaxImpactData(
    val taxType: String,
    val taxTypeDisplay: String,
    val gainAmount: BigDecimal,
    val estimatedTax: BigDecimal,
    val holdingPeriodDays: Int
)
