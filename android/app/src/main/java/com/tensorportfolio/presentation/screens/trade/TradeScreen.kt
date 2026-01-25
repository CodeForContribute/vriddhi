package com.tensorportfolio.presentation.screens.trade

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.*
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.TrendingUp
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.platform.LocalContext
import androidx.fragment.app.FragmentActivity
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.core.utils.formatPercent
import com.tensorportfolio.data.local.secure.BiometricAuthManager
import com.tensorportfolio.domain.entities.Holding
import kotlinx.coroutines.launch
import com.tensorportfolio.presentation.components.common.*
import com.tensorportfolio.presentation.components.inputs.OTPInput
import com.tensorportfolio.presentation.components.inputs.QuantityStepper
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import kotlin.math.cos
import kotlin.math.sin
import kotlin.random.Random

enum class TradeSide { BUY, SELL }
enum class OrderType(val displayName: String) { MARKET("Market"), LIMIT("Limit") }
enum class TradeWizardStep { SELECT, REVIEW, CONFIRM }

/**
 * Premium TradeScreen with 3-step wizard flow, animations, and premium interactions
 */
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
    val view = LocalView.current
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()
    val uiState by viewModel.uiState.collectAsState()

    // Get BiometricAuthManager from Koin
    val biometricAuthManager: BiometricAuthManager = org.koin.compose.koinInject()

    // Wizard state
    var currentStep by remember { mutableStateOf(TradeWizardStep.SELECT) }
    var showTOTPDialog by remember { mutableStateOf(false) }
    var showSuccessAnimation by remember { mutableStateOf(false) }

    val sideColor = if (side == TradeSide.BUY) Color(0xFF22C55E) else Color(0xFFEF4444)
    val sideGradient = if (side == TradeSide.BUY) TensorGradients.SuccessGradient else TensorGradients.DangerGradient

    LaunchedEffect(symbol, holding) {
        viewModel.initialize(symbol, side, holding)
    }

    // Handle success animation completion
    LaunchedEffect(showSuccessAnimation) {
        if (showSuccessAnimation) {
            delay(3000)
            onSuccess()
        }
    }

    Box(modifier = Modifier.fillMaxSize()) {
        Scaffold(
            topBar = {
                PremiumTradeTopBar(
                    symbol = symbol,
                    side = side,
                    currentStep = currentStep,
                    sideColor = sideColor,
                    onBack = {
                        HapticUtils.lightTap(view)
                        when (currentStep) {
                            TradeWizardStep.SELECT -> onBack()
                            TradeWizardStep.REVIEW -> currentStep = TradeWizardStep.SELECT
                            TradeWizardStep.CONFIRM -> currentStep = TradeWizardStep.REVIEW
                        }
                    }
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
                    // Progress Indicator
                    WizardProgressIndicator(
                        currentStep = currentStep,
                        sideColor = sideColor,
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                    )

                    // Step Content with animations
                    AnimatedContent(
                        targetState = currentStep,
                        transitionSpec = {
                            if (targetState.ordinal > initialState.ordinal) {
                                slideInHorizontally { it } + fadeIn() togetherWith
                                    slideOutHorizontally { -it } + fadeOut()
                            } else {
                                slideInHorizontally { -it } + fadeIn() togetherWith
                                    slideOutHorizontally { it } + fadeOut()
                            }
                        },
                        label = "stepContent"
                    ) { step ->
                        when (step) {
                            TradeWizardStep.SELECT -> SelectOrderStep(
                                symbol = symbol,
                                name = holding?.name,
                                uiState = uiState,
                                side = side,
                                holding = holding,
                                sideColor = sideColor,
                                viewModel = viewModel
                            )
                            TradeWizardStep.REVIEW -> ReviewOrderStep(
                                uiState = uiState,
                                side = side,
                                sideColor = sideColor
                            )
                            TradeWizardStep.CONFIRM -> ConfirmOrderStep(
                                uiState = uiState,
                                side = side,
                                sideColor = sideColor,
                                onTOTPSubmit = { code ->
                                    viewModel.executeTrade(code) { success ->
                                        if (success) {
                                            HapticUtils.success(view)
                                            showSuccessAnimation = true
                                        }
                                    }
                                },
                                onBiometricAuth = {
                                    val activity = context as? FragmentActivity
                                    if (activity != null) {
                                        coroutineScope.launch {
                                            val result = biometricAuthManager.authenticate(
                                                activity = activity,
                                                title = "Confirm Trade",
                                                subtitle = "Authenticate to execute ${side.name.lowercase()} order",
                                                negativeButtonText = "Use OTP"
                                            )
                                            when (result) {
                                                is BiometricAuthManager.BiometricResult.Success -> {
                                                    viewModel.executeTrade("biometric_verified") { success ->
                                                        if (success) {
                                                            HapticUtils.success(view)
                                                            showSuccessAnimation = true
                                                        }
                                                    }
                                                }
                                                is BiometricAuthManager.BiometricResult.UserCancelled,
                                                is BiometricAuthManager.BiometricResult.UserFallback -> {
                                                    // User cancelled or wants to use OTP
                                                }
                                                is BiometricAuthManager.BiometricResult.Error -> {
                                                    // Show error - could pass this to UI state
                                                }
                                            }
                                        }
                                    }
                                },
                                isBiometricAvailable = biometricAuthManager.isBiometricAvailable
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(120.dp))
                }

                // Bottom Action Bar
                PremiumBottomActionBar(
                    currentStep = currentStep,
                    uiState = uiState,
                    side = side,
                    sideColor = sideColor,
                    sideGradient = sideGradient,
                    onProceed = {
                        HapticUtils.mediumImpact(view)
                        when (currentStep) {
                            TradeWizardStep.SELECT -> {
                                viewModel.previewTrade()
                                currentStep = TradeWizardStep.REVIEW
                            }
                            TradeWizardStep.REVIEW -> {
                                currentStep = TradeWizardStep.CONFIRM
                            }
                            TradeWizardStep.CONFIRM -> {
                                // Handled in ConfirmOrderStep
                            }
                        }
                    },
                    modifier = Modifier.align(Alignment.BottomCenter)
                )
            }
        }

        // Success Animation Overlay
        if (showSuccessAnimation) {
            TradeSuccessOverlay(
                side = side,
                amount = uiState.preview?.totalAmount?.formatIndianCurrency() ?: "",
                symbol = symbol,
                quantity = uiState.quantity.toIntOrNull() ?: 0,
                sideColor = sideColor
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PremiumTradeTopBar(
    symbol: String,
    side: TradeSide,
    currentStep: TradeWizardStep,
    sideColor: Color,
    onBack: () -> Unit
) {
    TopAppBar(
        title = {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                // Animated side indicator
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .clip(CircleShape)
                        .background(sideColor.copy(alpha = 0.15f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        if (side == TradeSide.BUY) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
                        contentDescription = null,
                        modifier = Modifier.size(22.dp),
                        tint = sideColor
                    )
                }
                Column {
                    Text(
                        text = "${side.name} $symbol",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = when (currentStep) {
                            TradeWizardStep.SELECT -> "Configure Order"
                            TradeWizardStep.REVIEW -> "Review Details"
                            TradeWizardStep.CONFIRM -> "Confirm & Execute"
                        },
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        },
        navigationIcon = {
            IconButton(onClick = onBack) {
                Icon(
                    if (currentStep == TradeWizardStep.SELECT) Icons.Default.Close
                    else Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "Back"
                )
            }
        },
        actions = {
            // Market Status Indicator
            MarketStatusIndicator()
        },
        colors = TopAppBarDefaults.topAppBarColors(
            containerColor = Color.Transparent
        )
    )
}

@Composable
private fun MarketStatusIndicator() {
    // Pulse animation for live indicator
    val infiniteTransition = rememberInfiniteTransition(label = "marketPulse")
    val pulseAlpha by infiniteTransition.animateFloat(
        initialValue = 0.4f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulseAlpha"
    )

    Surface(
        shape = RoundedCornerShape(16.dp),
        color = Color(0xFF22C55E).copy(alpha = 0.1f)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(8.dp)
                    .clip(CircleShape)
                    .background(Color(0xFF22C55E).copy(alpha = pulseAlpha))
            )
            Text(
                text = "LIVE",
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.Bold,
                color = Color(0xFF22C55E)
            )
        }
    }
}

@Composable
private fun WizardProgressIndicator(
    currentStep: TradeWizardStep,
    sideColor: Color,
    modifier: Modifier = Modifier
) {
    val steps = listOf(
        "Select" to Icons.Outlined.Edit,
        "Review" to Icons.Outlined.Visibility,
        "Confirm" to Icons.Outlined.CheckCircle
    )

    val currentIndex = currentStep.ordinal
    val animatedProgress by animateFloatAsState(
        targetValue = currentIndex.toFloat() / (steps.size - 1),
        animationSpec = spring(stiffness = Spring.StiffnessLow),
        label = "progress"
    )

    GlassmorphismCard(
        modifier = modifier.fillMaxWidth(),
        backgroundColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
        borderColor = sideColor.copy(alpha = 0.2f)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Step indicators
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                steps.forEachIndexed { index, (label, icon) ->
                    val isCompleted = index < currentIndex
                    val isCurrent = index == currentIndex

                    val scale by animateFloatAsState(
                        targetValue = if (isCurrent) 1.1f else 1f,
                        animationSpec = spring(stiffness = Spring.StiffnessLow),
                        label = "stepScale$index"
                    )

                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        modifier = Modifier.scale(scale)
                    ) {
                        Box(
                            modifier = Modifier
                                .size(36.dp)
                                .clip(CircleShape)
                                .background(
                                    when {
                                        isCompleted -> sideColor
                                        isCurrent -> sideColor.copy(alpha = 0.15f)
                                        else -> MaterialTheme.colorScheme.surfaceVariant
                                    }
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            if (isCompleted) {
                                Icon(
                                    Icons.Default.Check,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                    tint = Color.White
                                )
                            } else {
                                Icon(
                                    icon,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                    tint = if (isCurrent) sideColor
                                        else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            text = label,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = if (isCurrent) FontWeight.Bold else FontWeight.Medium,
                            color = if (isCurrent || isCompleted) sideColor
                                else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            // Progress bar
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(4.dp)
                    .clip(RoundedCornerShape(2.dp))
                    .background(MaterialTheme.colorScheme.surfaceVariant)
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth(animatedProgress)
                        .fillMaxHeight()
                        .clip(RoundedCornerShape(2.dp))
                        .background(
                            brush = Brush.horizontalGradient(
                                colors = listOf(sideColor, sideColor.copy(alpha = 0.7f))
                            )
                        )
                )
            }
        }
    }
}

@Composable
private fun SelectOrderStep(
    symbol: String,
    name: String?,
    uiState: TradeUiState,
    side: TradeSide,
    holding: Holding?,
    sideColor: Color,
    viewModel: TradeViewModel
) {
    val view = LocalView.current

    Column(
        modifier = Modifier.padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        // Premium Price Ticker with mini chart
        PremiumPriceTickerWithChart(
            symbol = symbol,
            name = name,
            currentPrice = uiState.currentPrice,
            dayChange = uiState.dayChange,
            dayChangePercent = uiState.dayChangePercent,
            sideColor = sideColor
        )

        // Segmented Order Type Toggle
        PremiumOrderTypeToggle(
            selectedType = uiState.orderType,
            onTypeChange = {
                HapticUtils.selection(view)
                viewModel.setOrderType(it)
            },
            limitPrice = uiState.limitPrice,
            onLimitPriceChange = { viewModel.setLimitPrice(it) },
            currentPrice = uiState.currentPrice,
            sideColor = sideColor
        )

        // Premium Quantity Input with AI suggestion
        PremiumQuantityInput(
            quantity = uiState.quantity,
            onQuantityChange = { viewModel.setQuantity(it) },
            maxQuantity = if (side == TradeSide.SELL) holding?.quantity else null,
            currentPrice = uiState.currentPrice,
            sideColor = sideColor,
            aiSuggestion = calculateAISuggestion(holding, side)
        )

        // Error Message
        AnimatedVisibility(
            visible = uiState.errorMessage != null,
            enter = fadeIn() + expandVertically(),
            exit = fadeOut() + shrinkVertically()
        ) {
            uiState.errorMessage?.let { error ->
                PremiumErrorCard(message = error)
            }
        }
    }
}

@Composable
private fun ReviewOrderStep(
    uiState: TradeUiState,
    side: TradeSide,
    sideColor: Color
) {
    Column(
        modifier = Modifier.padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Order Summary Card
        uiState.preview?.let { preview ->
            PremiumOrderSummaryCard(preview = preview, sideColor = sideColor)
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

        // Important notices
        PremiumNoticeCard(
            icon = Icons.Outlined.Info,
            title = "Order Execution",
            message = if (uiState.orderType == OrderType.MARKET)
                "Market orders are executed at the best available price during market hours."
            else
                "Limit orders will be executed only when the market price reaches your specified limit."
        )
    }
}

@Composable
private fun ConfirmOrderStep(
    uiState: TradeUiState,
    side: TradeSide,
    sideColor: Color,
    onTOTPSubmit: (String) -> Unit,
    onBiometricAuth: () -> Unit = {},
    isBiometricAvailable: Boolean = false
) {
    val view = LocalView.current
    var totpCode by remember { mutableStateOf("") }
    var useBiometric by remember { mutableStateOf(isBiometricAvailable) }

    Column(
        modifier = Modifier.padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Security Icon
        Box(
            modifier = Modifier
                .size(80.dp)
                .clip(CircleShape)
                .background(
                    Brush.linearGradient(
                        if (side == TradeSide.BUY) TensorGradients.SuccessGradient
                        else TensorGradients.DangerGradient
                    )
                ),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                Icons.Default.Security,
                contentDescription = null,
                modifier = Modifier.size(40.dp),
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
                text = "Enter 2FA code or use biometric to confirm",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
            )
        }

        // Order Summary Mini Card
        uiState.preview?.let { preview ->
            GlassmorphismCard(
                modifier = Modifier.fillMaxWidth(),
                backgroundColor = sideColor.copy(alpha = 0.1f),
                borderColor = sideColor.copy(alpha = 0.3f)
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
                            text = "${side.name} ${uiState.quantity} shares",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.Medium
                        )
                        Text(
                            text = "Total Amount",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Text(
                        text = preview.totalAmount.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = sideColor
                    )
                }
            }
        }

        // Biometric Option - only show if biometric is available
        if (isBiometricAvailable) {
            GlassmorphismCard(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable {
                        HapticUtils.lightTap(view)
                        useBiometric = !useBiometric
                    },
                backgroundColor = if (useBiometric) sideColor.copy(alpha = 0.1f)
                    else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                borderColor = if (useBiometric) sideColor.copy(alpha = 0.3f)
                    else MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(16.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Fingerprint,
                        contentDescription = null,
                        modifier = Modifier.size(28.dp),
                        tint = if (useBiometric) sideColor else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Use Biometric",
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = "Use fingerprint or Face ID to confirm",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    RadioButton(
                        selected = useBiometric,
                        onClick = { useBiometric = !useBiometric },
                        colors = RadioButtonDefaults.colors(
                            selectedColor = sideColor
                        )
                    )
                }
            }
        }

        // OTP Input
        AnimatedVisibility(
            visible = !useBiometric,
            enter = fadeIn() + expandVertically(),
            exit = fadeOut() + shrinkVertically()
        ) {
            Column(
                verticalArrangement = Arrangement.spacedBy(12.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = "Enter 6-digit code",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                OTPInput(
                    value = totpCode,
                    onValueChange = { totpCode = it },
                    length = 6,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        // Execute Button
        GradientButton(
            text = if (useBiometric) "Verify with Biometric" else "Verify & Execute",
            onClick = {
                HapticUtils.mediumImpact(view)
                if (useBiometric) {
                    // Trigger actual biometric authentication
                    onBiometricAuth()
                } else {
                    onTOTPSubmit(totpCode)
                }
            },
            enabled = (useBiometric && isBiometricAvailable) || totpCode.length == 6,
            gradient = Brush.linearGradient(
                if (side == TradeSide.BUY) TensorGradients.SuccessGradient
                else TensorGradients.DangerGradient
            ),
            modifier = Modifier.fillMaxWidth(),
            icon = if (useBiometric) Icons.Default.Fingerprint else Icons.Default.Check
        )
    }
}

@Composable
private fun PremiumPriceTickerWithChart(
    symbol: String,
    name: String?,
    currentPrice: BigDecimal?,
    dayChange: BigDecimal?,
    dayChangePercent: BigDecimal?,
    sideColor: Color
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

    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        backgroundColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        borderColor = sideColor.copy(alpha = 0.2f)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    StockAvatar(
                        symbol = symbol,
                        size = AvatarSize.Medium
                    )
                    Column {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                text = symbol,
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold
                            )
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
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }

                // Price with animation
                currentPrice?.let { price ->
                    Column(horizontalAlignment = Alignment.End) {
                        AnimatedCurrency(
                            amount = price,
                            style = MaterialTheme.typography.headlineSmall,
                            fontWeight = FontWeight.Bold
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
                                    style = MaterialTheme.typography.bodySmall,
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

            Spacer(modifier = Modifier.height(12.dp))

            // Mini intraday chart
            MiniIntradayChart(
                isPositive = isPositive,
                color = changeColor,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(48.dp)
            )
        }
    }
}

@Composable
private fun MiniIntradayChart(
    isPositive: Boolean,
    color: Color,
    modifier: Modifier = Modifier
) {
    // Generate sample intraday data
    val chartData = remember {
        val baseValue = 100f
        (0..50).map { index ->
            baseValue + (kotlin.random.Random.nextFloat() - 0.5f) * 10 +
                (if (isPositive) index * 0.1f else -index * 0.1f)
        }
    }

    Canvas(modifier = modifier) {
        if (chartData.isEmpty()) return@Canvas

        val minValue = chartData.minOrNull() ?: 0f
        val maxValue = chartData.maxOrNull() ?: 100f
        val valueRange = (maxValue - minValue).coerceAtLeast(1f)

        val path = Path()
        val fillPath = Path()

        chartData.forEachIndexed { index, value ->
            val x = (index.toFloat() / (chartData.size - 1)) * size.width
            val y = size.height - ((value - minValue) / valueRange * size.height)

            if (index == 0) {
                path.moveTo(x, y)
                fillPath.moveTo(x, size.height)
                fillPath.lineTo(x, y)
            } else {
                path.lineTo(x, y)
                fillPath.lineTo(x, y)
            }
        }

        fillPath.lineTo(size.width, size.height)
        fillPath.close()

        // Draw fill
        drawPath(
            path = fillPath,
            brush = Brush.verticalGradient(
                colors = listOf(color.copy(alpha = 0.2f), Color.Transparent)
            )
        )

        // Draw line
        drawPath(
            path = path,
            color = color,
            style = Stroke(width = 2.dp.toPx())
        )
    }
}

@Composable
private fun PremiumOrderTypeToggle(
    selectedType: OrderType,
    onTypeChange: (OrderType) -> Unit,
    limitPrice: String,
    onLimitPriceChange: (String) -> Unit,
    currentPrice: BigDecimal?,
    sideColor: Color
) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            text = "Order Type",
            style = MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.SemiBold
        )

        // Segmented Button
        GlassmorphismCard(
            backgroundColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
            borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(4.dp)
            ) {
                OrderType.entries.forEach { type ->
                    val isSelected = selectedType == type
                    val interactionSource = remember { MutableInteractionSource() }
                    val isPressed by interactionSource.collectIsPressedAsState()
                    val scale by animateFloatAsState(
                        targetValue = if (isPressed) 0.97f else 1f,
                        animationSpec = spring(stiffness = Spring.StiffnessHigh),
                        label = "scale"
                    )

                    val backgroundColor by animateColorAsState(
                        targetValue = if (isSelected) sideColor else Color.Transparent,
                        animationSpec = tween(200),
                        label = "bgColor"
                    )

                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .scale(scale)
                            .clickable(
                                interactionSource = interactionSource,
                                indication = null
                            ) { onTypeChange(type) },
                        color = backgroundColor,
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
                                    tint = if (isSelected) Color.White
                                        else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Text(
                                    text = type.displayName,
                                    style = MaterialTheme.typography.labelLarge,
                                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                    color = if (isSelected) Color.White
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
                    shape = RoundedCornerShape(12.dp),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = sideColor,
                        cursorColor = sideColor
                    )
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
                                onClick = {
                                    onLimitPriceChange(suggestedPrice.setScale(2, java.math.RoundingMode.HALF_UP).toString())
                                },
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
    sideColor: Color,
    aiSuggestion: Int?
) {
    val view = LocalView.current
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
                    onClick = {
                        HapticUtils.lightTap(view)
                        onQuantityChange(max.toInt().toString())
                    },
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

        // AI Suggestion
        aiSuggestion?.let { suggestion ->
            AnimatedVisibility(
                visible = quantityValue == 0,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                GlassmorphismCard(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable {
                            HapticUtils.lightTap(view)
                            onQuantityChange(suggestion.toString())
                        },
                    backgroundColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f),
                    borderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(12.dp),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Box(
                            modifier = Modifier
                                .size(32.dp)
                                .clip(CircleShape)
                                .background(
                                    Brush.linearGradient(TensorGradients.PrimaryGradient)
                                ),
                            contentAlignment = Alignment.Center
                        ) {
                            Icon(
                                Icons.Default.AutoAwesome,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = Color.White
                            )
                        }
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "AI Suggestion",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary
                            )
                            Text(
                                text = "$suggestion shares",
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = FontWeight.SemiBold
                            )
                        }
                        Icon(
                            Icons.Default.ChevronRight,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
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

        // Estimated value
        currentPrice?.let { price ->
            if (quantityValue > 0) {
                val estimatedValue = price * BigDecimal(quantityValue)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Estimated Value",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        text = estimatedValue.formatIndianCurrency(),
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = FontWeight.SemiBold,
                        color = sideColor
                    )
                }
            }
        }
    }
}

@Composable
private fun PremiumOrderSummaryCard(preview: TradePreviewData, sideColor: Color) {
    var isExpanded by remember { mutableStateOf(false) }

    GlassmorphismCard(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { isExpanded = !isExpanded },
        backgroundColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
        borderColor = sideColor.copy(alpha = 0.2f)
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
                Icon(
                    if (isExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            SummaryRow("Trade Value", preview.tradeValue, bold = true, color = sideColor)

            AnimatedVisibility(
                visible = isExpanded,
                enter = fadeIn() + expandVertically(),
                exit = fadeOut() + shrinkVertically()
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))

                    Text(
                        text = "Charges & Fees",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    SummaryRow("Brokerage", preview.brokerage)
                    SummaryRow("STT", preview.stt)
                    SummaryRow("Exchange Charges", preview.exchangeCharges)
                    SummaryRow("GST", preview.gst)
                    SummaryRow("Stamp Duty", preview.stampDuty)
                    SummaryRow("SEBI Fees", preview.sebiFees)
                }
            }

            HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))

            SummaryRow("Total Charges", preview.totalCharges, bold = true)
            SummaryRow("Total Amount", preview.totalAmount, bold = true, color = sideColor, large = true)
        }
    }
}

@Composable
private fun SummaryRow(
    label: String,
    value: BigDecimal,
    bold: Boolean = false,
    color: Color? = null,
    large: Boolean = false
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = if (large) MaterialTheme.typography.bodyLarge else MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value.formatIndianCurrency(),
            style = if (large) MaterialTheme.typography.titleMedium else MaterialTheme.typography.bodyMedium,
            fontWeight = if (bold) FontWeight.SemiBold else FontWeight.Normal,
            color = color ?: MaterialTheme.colorScheme.onSurface
        )
    }
}

@Composable
private fun PremiumTaxImpactCard(taxImpact: TaxImpactData) {
    val isLTCG = taxImpact.taxType == "ltcg"
    val taxColor = if (isLTCG) Color(0xFF22C55E) else Color(0xFFF97316)

    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        backgroundColor = taxColor.copy(alpha = 0.08f),
        borderColor = taxColor.copy(alpha = 0.3f)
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

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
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

@Composable
private fun PremiumNoticeCard(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    message: String
) {
    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        backgroundColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
        borderColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Icon(
                icon,
                contentDescription = null,
                modifier = Modifier.size(20.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PremiumErrorCard(message: String) {
    GlassmorphismCard(
        modifier = Modifier.fillMaxWidth(),
        backgroundColor = Color(0xFFEF4444).copy(alpha = 0.1f),
        borderColor = Color(0xFFEF4444).copy(alpha = 0.3f)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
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
                text = message,
                style = MaterialTheme.typography.bodySmall,
                color = Color(0xFFEF4444)
            )
        }
    }
}

@Composable
private fun PremiumBottomActionBar(
    currentStep: TradeWizardStep,
    uiState: TradeUiState,
    side: TradeSide,
    sideColor: Color,
    sideGradient: List<Color>,
    onProceed: () -> Unit,
    modifier: Modifier = Modifier
) {
    val view = LocalView.current

    if (currentStep == TradeWizardStep.CONFIRM) return // Confirm step has its own button

    Surface(
        modifier = modifier.fillMaxWidth(),
        shadowElevation = 16.dp,
        color = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // Estimated/Total amount
            val quantityValue = uiState.quantity.toIntOrNull() ?: 0
            val price = if (uiState.orderType == OrderType.LIMIT)
                uiState.limitPrice.toBigDecimalOrNull() ?: uiState.currentPrice
            else uiState.currentPrice
            val estimatedValue = price?.let { it * BigDecimal(quantityValue) } ?: BigDecimal.ZERO

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = when (currentStep) {
                        TradeWizardStep.SELECT -> "Estimated Value"
                        TradeWizardStep.REVIEW -> "Total Amount"
                        else -> ""
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = (uiState.preview?.totalAmount ?: estimatedValue).formatIndianCurrency(),
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = sideColor
                )
            }

            GradientButton(
                text = when (currentStep) {
                    TradeWizardStep.SELECT -> "Preview Order"
                    TradeWizardStep.REVIEW -> "Continue to Confirm"
                    else -> ""
                },
                onClick = onProceed,
                gradient = Brush.linearGradient(sideGradient),
                enabled = uiState.isValidOrder && !uiState.isLoading,
                isLoading = uiState.isLoading,
                modifier = Modifier.fillMaxWidth(),
                icon = Icons.AutoMirrored.Filled.ArrowBack.let {
                    if (currentStep == TradeWizardStep.SELECT) Icons.Default.Visibility
                    else Icons.Default.ChevronRight
                }
            )
        }
    }
}

@Composable
private fun TradeSuccessOverlay(
    side: TradeSide,
    amount: String,
    symbol: String,
    quantity: Int,
    sideColor: Color
) {
    val infiniteTransition = rememberInfiniteTransition(label = "confetti")

    // Confetti particles
    val confettiCount = 50
    val confettiParticles = remember {
        List(confettiCount) {
            ConfettiParticle(
                x = Random.nextFloat(),
                startY = -Random.nextFloat() * 0.3f,
                color = listOf(
                    Color(0xFFFF6B6B),
                    Color(0xFF4ECDC4),
                    Color(0xFFFFE66D),
                    Color(0xFF95E1D3),
                    Color(0xFFA78BFA),
                    Color(0xFF22C55E)
                ).random(),
                size = Random.nextFloat() * 8 + 4,
                speed = Random.nextFloat() * 2 + 1,
                rotation = Random.nextFloat() * 360
            )
        }
    }

    val animatedProgress by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(3000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "confettiProgress"
    )

    // Entry animation
    var isVisible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        isVisible = true
    }

    val scale by animateFloatAsState(
        targetValue = if (isVisible) 1f else 0f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioMediumBouncy,
            stiffness = Spring.StiffnessLow
        ),
        label = "scale"
    )

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.7f)),
        contentAlignment = Alignment.Center
    ) {
        // Confetti
        Canvas(modifier = Modifier.fillMaxSize()) {
            confettiParticles.forEach { particle ->
                val y = (particle.startY + animatedProgress * particle.speed * 1.5f) % 1.2f
                val x = particle.x + sin(y * 10 + particle.rotation) * 0.05f

                drawCircle(
                    color = particle.color,
                    radius = particle.size,
                    center = Offset(x * size.width, y * size.height)
                )
            }
        }

        // Success Card
        Card(
            modifier = Modifier
                .padding(32.dp)
                .scale(scale),
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surface
            )
        ) {
            Column(
                modifier = Modifier.padding(32.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                // Animated check icon
                Box(
                    modifier = Modifier
                        .size(80.dp)
                        .clip(CircleShape)
                        .background(
                            Brush.linearGradient(
                                if (side == TradeSide.BUY) TensorGradients.SuccessGradient
                                else TensorGradients.DangerGradient
                            )
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        Icons.Default.Check,
                        contentDescription = null,
                        modifier = Modifier.size(48.dp),
                        tint = Color.White
                    )
                }

                Text(
                    text = "Order Placed!",
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Bold
                )

                Text(
                    text = "${side.name} $quantity shares of $symbol",
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center
                )

                Text(
                    text = amount,
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = sideColor
                )

                // Post-trade suggestions
                Text(
                    text = "What's next?",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    SuggestionChip(
                        onClick = { },
                        label = { Text("View Orders") },
                        icon = {
                            Icon(
                                Icons.Outlined.Receipt,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    )
                    SuggestionChip(
                        onClick = { },
                        label = { Text("Portfolio") },
                        icon = {
                            Icon(
                                Icons.Outlined.PieChart,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                    )
                }
            }
        }
    }
}

private data class ConfettiParticle(
    val x: Float,
    val startY: Float,
    val color: Color,
    val size: Float,
    val speed: Float,
    val rotation: Float
)

private fun calculateAISuggestion(holding: Holding?, side: TradeSide): Int? {
    // Simple AI suggestion based on holding data
    return when {
        side == TradeSide.SELL && holding != null -> {
            // Suggest selling 25% of position
            (holding.quantity.toInt() / 4).coerceAtLeast(1)
        }
        side == TradeSide.BUY -> {
            // Suggest a round number based on typical investment
            25
        }
        else -> null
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
