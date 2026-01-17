package com.tensorportfolio.presentation.screens.trade

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.domain.entities.Holding
import com.tensorportfolio.presentation.components.common.AnimatedCounter
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.HorizontalDivider
import com.tensorportfolio.presentation.components.common.TaxBadge
import com.tensorportfolio.presentation.components.inputs.OTPInput
import com.tensorportfolio.presentation.components.inputs.QuantityStepper
import com.tensorportfolio.presentation.theme.TensorGradients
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

    val sideColor = if (side == TradeSide.BUY) Color(0xFF22C55E) else Color(0xFFEF4444)
    val sideGradient = if (side == TradeSide.BUY) TensorGradients.SuccessGradient else TensorGradients.DangerGradient

    LaunchedEffect(symbol, holding) {
        viewModel.initialize(symbol, side, holding)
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
                                .background(sideColor.copy(alpha = 0.15f)),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                if (side == TradeSide.BUY) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                                tint = sideColor
                            )
                        }
                        Column {
                            Text(
                                text = "${side.name} $symbol",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.Close, contentDescription = "Close")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Color.Transparent
                )
            )
        }
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize()) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .verticalScroll(rememberScrollState())
            ) {
                // Premium Price Ticker Header
                PremiumPriceTicker(
                    symbol = symbol,
                    name = holding?.name,
                    currentPrice = uiState.currentPrice,
                    dayChange = uiState.dayChange,
                    dayChangePercent = uiState.dayChangePercent
                )

                Spacer(modifier = Modifier.height(8.dp))

                Column(
                    modifier = Modifier.padding(horizontal = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(20.dp)
                ) {
                    // Segmented Order Type Toggle
                    SegmentedOrderTypeToggle(
                        selectedType = uiState.orderType,
                        onTypeChange = { viewModel.setOrderType(it) },
                        limitPrice = uiState.limitPrice,
                        onLimitPriceChange = { viewModel.setLimitPrice(it) },
                        currentPrice = uiState.currentPrice
                    )

                    // Premium Quantity Input with Stepper
                    PremiumQuantityInput(
                        quantity = uiState.quantity,
                        onQuantityChange = { viewModel.setQuantity(it) },
                        maxQuantity = if (side == TradeSide.SELL) holding?.quantity else null,
                        currentPrice = uiState.currentPrice,
                        sideColor = sideColor
                    )

                    // Animated Order Preview Card
                    AnimatedVisibility(
                        visible = uiState.preview != null,
                        enter = fadeIn() + expandVertically(),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        uiState.preview?.let { preview ->
                            AnimatedTradePreviewCard(preview = preview, sideColor = sideColor)
                        }
                    }

                    // Tax Impact Card (for sell orders)
                    if (side == TradeSide.SELL) {
                        AnimatedVisibility(
                            visible = uiState.preview?.taxImpact != null,
                            enter = fadeIn() + expandVertically(),
                            exit = fadeOut() + shrinkVertically()
                        ) {
                            uiState.preview?.taxImpact?.let { taxImpact ->
                                PremiumTaxImpactCard(taxImpact = taxImpact)
                            }
                        }
                    }

                    // Error Message
                    AnimatedVisibility(
                        visible = uiState.errorMessage != null,
                        enter = fadeIn() + expandVertically(),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        uiState.errorMessage?.let { error ->
                            Card(
                                colors = CardDefaults.cardColors(
                                    containerColor = Color(0xFFEF4444).copy(alpha = 0.1f)
                                ),
                                shape = RoundedCornerShape(12.dp)
                            ) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(12.dp),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Icon(
                                        Icons.Outlined.Error,
                                        contentDescription = null,
                                        tint = Color(0xFFEF4444),
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Text(
                                        text = error,
                                        style = MaterialTheme.typography.bodySmall,
                                        color = Color(0xFFEF4444)
                                    )
                                }
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(100.dp)) // Space for bottom bar
                }
            }

            // Sticky Bottom Execute Bar
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .align(Alignment.BottomCenter)
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(
                                Color.Transparent,
                                MaterialTheme.colorScheme.surface
                            )
                        )
                    )
                    .padding(top = 24.dp)
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(MaterialTheme.colorScheme.surface)
                        .padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    // Total Amount Display
                    val quantityValue = uiState.quantity.toIntOrNull() ?: 0
                    val price = if (uiState.orderType == OrderType.LIMIT)
                        uiState.limitPrice.toBigDecimalOrNull() ?: uiState.currentPrice
                    else uiState.currentPrice
                    val estimatedValue = price?.let { it * BigDecimal(quantityValue) } ?: BigDecimal.ZERO

                    if (quantityValue > 0 && uiState.preview == null) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "Estimated Value",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            AnimatedCounter(
                                value = estimatedValue.toDouble(),
                                prefix = "₹",
                                style = MaterialTheme.typography.titleMedium.copy(
                                    fontWeight = FontWeight.Bold
                                )
                            )
                        }
                    }

                    uiState.preview?.let { preview ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "Total Amount",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            AnimatedCounter(
                                value = preview.totalAmount.toDouble(),
                                prefix = "₹",
                                style = MaterialTheme.typography.titleLarge.copy(
                                    fontWeight = FontWeight.Bold,
                                    color = sideColor
                                )
                            )
                        }
                    }

                    GradientButton(
                        text = if (uiState.preview != null)
                            "Place ${side.name} Order" else "Preview Order",
                        onClick = {
                            if (uiState.preview != null) {
                                showTOTPDialog = true
                            } else {
                                viewModel.previewTrade()
                            }
                        },
                        gradient = Brush.linearGradient(sideGradient),
                        enabled = uiState.isValidOrder && !uiState.isLoading,
                        isLoading = uiState.isLoading,
                        modifier = Modifier.fillMaxWidth()
                    )
                }
            }
        }
    }

    // Premium TOTP Dialog
    if (showTOTPDialog) {
        PremiumTOTPDialog(
            side = side,
            amount = uiState.preview?.totalAmount?.formatIndianCurrency() ?: "",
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
private fun PremiumPriceTicker(
    symbol: String,
    name: String?,
    currentPrice: BigDecimal?,
    dayChange: BigDecimal?,
    dayChangePercent: BigDecimal?
) {
    val isPositive = (dayChange ?: BigDecimal.ZERO) >= BigDecimal.ZERO
    val changeColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    // Pulse animation for live indicator
    val infiniteTransition = rememberInfiniteTransition(label = "pulse")
    val pulseAlpha by infiniteTransition.animateFloat(
        initialValue = 0.3f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulseAlpha"
    )

    Card(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
        ),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.padding(16.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            text = symbol,
                            style = MaterialTheme.typography.headlineSmall,
                            fontWeight = FontWeight.Bold
                        )
                        // Live indicator
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF22C55E).copy(alpha = pulseAlpha))
                        )
                    }
                    name?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                // Price with animation
                currentPrice?.let { price ->
                    Column(horizontalAlignment = Alignment.End) {
                        AnimatedCounter(
                            value = price.toDouble(),
                            prefix = "₹",
                            style = MaterialTheme.typography.headlineMedium.copy(
                                fontWeight = FontWeight.Bold
                            )
                        )

                        Row(
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                if (isPositive) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = changeColor
                            )
                            dayChange?.let { change ->
                                Text(
                                    text = change.formatIndianCurrency(),
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold,
                                    color = changeColor
                                )
                            }
                            dayChangePercent?.let { pct ->
                                Surface(
                                    color = changeColor.copy(alpha = 0.15f),
                                    shape = RoundedCornerShape(4.dp)
                                ) {
                                    Text(
                                        text = pct.formatPercent(),
                                        style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold,
                                        color = changeColor,
                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SegmentedOrderTypeToggle(
    selectedType: OrderType,
    onTypeChange: (OrderType) -> Unit,
    limitPrice: String,
    onLimitPriceChange: (String) -> Unit,
    currentPrice: BigDecimal?
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Order Type",
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold
        )

        // Segmented Button
        Card(
            shape = RoundedCornerShape(12.dp),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
            )
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(4.dp)
            ) {
                OrderType.entries.forEach { type ->
                    val isSelected = selectedType == type
                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .clickable { onTypeChange(type) },
                        color = if (isSelected) MaterialTheme.colorScheme.primary else Color.Transparent,
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Box(
                            modifier = Modifier.padding(vertical = 12.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    if (type == OrderType.MARKET) Icons.Outlined.Speed else Icons.Outlined.Tune,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                    tint = if (isSelected)
                                        MaterialTheme.colorScheme.onPrimary
                                    else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = type.displayName,
                                    style = MaterialTheme.typography.labelLarge,
                                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                    color = if (isSelected)
                                        MaterialTheme.colorScheme.onPrimary
                                    else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }
        }

        // Limit Price Input
        AnimatedVisibility(
            visible = selectedType == OrderType.LIMIT,
            enter = fadeIn() + expandVertically(),
            exit = fadeOut() + shrinkVertically()
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(
                    value = limitPrice,
                    onValueChange = onLimitPriceChange,
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("Limit Price") },
                    leadingIcon = {
                        Text(
                            text = "₹",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    singleLine = true,
                    shape = RoundedCornerShape(12.dp)
                )

                // Quick price suggestions
                currentPrice?.let { price ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        listOf(-2, -1, 0, 1, 2).forEach { percentOffset ->
                            val suggestedPrice = price * (BigDecimal.ONE + BigDecimal(percentOffset) / BigDecimal(100))
                            val label = when {
                                percentOffset < 0 -> "${percentOffset}%"
                                percentOffset == 0 -> "CMP"
                                else -> "+${percentOffset}%"
                            }
                            AssistChip(
                                onClick = { onLimitPriceChange(suggestedPrice.setScale(2, java.math.RoundingMode.HALF_UP).toString()) },
                                label = {
                                    Text(
                                        text = label,
                                        style = MaterialTheme.typography.labelSmall
                                    )
                                },
                                modifier = Modifier.weight(1f)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PremiumQuantityInput(
    quantity: String,
    onQuantityChange: (String) -> Unit,
    maxQuantity: BigDecimal?,
    currentPrice: BigDecimal?,
    sideColor: Color
) {
    val quantityValue = quantity.toIntOrNull() ?: 0

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Quantity",
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold
            )
            maxQuantity?.let { max ->
                TextButton(
                    onClick = { onQuantityChange(max.toInt().toString()) },
                    colors = ButtonDefaults.textButtonColors(
                        contentColor = sideColor
                    )
                ) {
                    Text(
                        text = "Available: ${max.toInt()}",
                        fontWeight = FontWeight.Medium
                    )
                }
            }
        }

        // Premium Quantity Stepper
        QuantityStepper(
            value = quantityValue,
            onValueChange = { onQuantityChange(it.toString()) },
            modifier = Modifier.fillMaxWidth(),
            minValue = 1,
            maxValue = maxQuantity?.toInt() ?: Int.MAX_VALUE,
            quickSelectValues = listOf(10, 25, 50, 100),
            accentColor = sideColor
        )
    }
}

@Composable
private fun AnimatedTradePreviewCard(preview: TradePreviewData, sideColor: Color) {
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
        )
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Icon(
                    Icons.Outlined.Receipt,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = sideColor
                )
                Text(
                    text = "Order Summary",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            AnimatedPreviewRow(
                label = "Trade Value",
                value = preview.tradeValue,
                delay = 0,
                isBold = true,
                color = sideColor
            )

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))

            // Charges section
            Text(
                text = "Charges & Fees",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            AnimatedPreviewRow("Brokerage", preview.brokerage, delay = 50)
            AnimatedPreviewRow("STT", preview.stt, delay = 100)
            AnimatedPreviewRow("Exchange Charges", preview.exchangeCharges, delay = 150)
            AnimatedPreviewRow("GST", preview.gst, delay = 200)
            AnimatedPreviewRow("Stamp Duty", preview.stampDuty, delay = 250)
            AnimatedPreviewRow("SEBI Fees", preview.sebiFees, delay = 300)

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))

            AnimatedPreviewRow(
                label = "Total Charges",
                value = preview.totalCharges,
                delay = 350,
                isBold = true
            )
        }
    }
}

@Composable
private fun AnimatedPreviewRow(
    label: String,
    value: BigDecimal,
    delay: Int,
    isBold: Boolean = false,
    color: Color? = null
) {
    var visible by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        kotlinx.coroutines.delay(delay.toLong())
        visible = true
    }

    AnimatedVisibility(
        visible = visible,
        enter = fadeIn() + slideInHorizontally()
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = value.formatIndianCurrency(),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = if (isBold) FontWeight.SemiBold else FontWeight.Normal,
                color = color ?: MaterialTheme.colorScheme.onSurface
            )
        }
    }
}

@Composable
private fun PremiumTaxImpactCard(taxImpact: TaxImpactData) {
    val isLTCG = taxImpact.taxType == "ltcg"
    val taxColor = if (isLTCG) Color(0xFF22C55E) else Color(0xFFF97316)

    Card(
        colors = CardDefaults.cardColors(
            containerColor = taxColor.copy(alpha = 0.08f)
        ),
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, taxColor.copy(alpha = 0.2f))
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
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Outlined.AccountBalance,
                        contentDescription = null,
                        modifier = Modifier.size(20.dp),
                        tint = taxColor
                    )
                    Text(
                        text = "Tax Impact",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                TaxBadge(
                    type = taxImpact.taxTypeDisplay,
                    isLongTerm = isLTCG
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                Column {
                    Text(
                        text = "Gain Amount",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = taxImpact.gainAmount.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = if (taxImpact.gainAmount >= BigDecimal.ZERO)
                            Color(0xFF22C55E) else Color(0xFFEF4444)
                    )
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = "Estimated Tax",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = taxImpact.estimatedTax.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                }
            }

            HorizontalDivider(color = taxColor.copy(alpha = 0.2f))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(16.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    Icons.Outlined.Schedule,
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "Holding period: ${taxImpact.holdingPeriodDays} days",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                if (taxImpact.holdingPeriodDays < 365) {
                    val daysToLTCG = 365 - taxImpact.holdingPeriodDays
                    Text(
                        text = "($daysToLTCG days to LTCG)",
                        style = MaterialTheme.typography.bodySmall,
                        color = Color(0xFF22C55E),
                        fontWeight = FontWeight.Medium
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumTOTPDialog(
    side: TradeSide,
    amount: String,
    onVerify: (String) -> Unit,
    onDismiss: () -> Unit
) {
    var totpCode by remember { mutableStateOf("") }
    val sideColor = if (side == TradeSide.BUY) Color(0xFF22C55E) else Color(0xFFEF4444)

    AlertDialog(
        onDismissRequest = onDismiss
    ) {
        Card(
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surface
            )
        ) {
            Column(
                modifier = Modifier.padding(24.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                // Security Icon with animation
                Box(
                    modifier = Modifier
                        .size(72.dp)
                        .clip(CircleShape)
                        .background(
                            Brush.linearGradient(TensorGradients.PrimaryGradient)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Default.Security,
                        contentDescription = null,
                        modifier = Modifier.size(36.dp),
                        tint = Color.White
                    )
                }

                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    Text(
                        text = "Verify Trade",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Enter 2FA code to confirm ${side.name.lowercase()} order",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center
                    )
                }

                // Order summary
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = sideColor.copy(alpha = 0.1f)
                    ),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(12.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "${side.name} Amount",
                            style = MaterialTheme.typography.bodyMedium
                        )
                        Text(
                            text = amount,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = sideColor
                        )
                    }
                }

                // OTP Input
                OTPInput(
                    value = totpCode,
                    onValueChange = { totpCode = it },
                    length = 6,
                    modifier = Modifier.fillMaxWidth()
                )

                // Action Buttons
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    OutlinedButton(
                        onClick = onDismiss,
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text("Cancel")
                    }

                    GradientButton(
                        text = "Verify & Execute",
                        onClick = { onVerify(totpCode) },
                        enabled = totpCode.length == 6,
                        gradient = Brush.linearGradient(
                            if (side == TradeSide.BUY) TensorGradients.SuccessGradient
                            else TensorGradients.DangerGradient
                        ),
                        modifier = Modifier.weight(1f)
                    )
                }
            }
        }
    }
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
