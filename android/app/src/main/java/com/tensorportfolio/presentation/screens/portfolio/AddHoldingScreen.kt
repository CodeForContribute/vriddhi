package com.tensorportfolio.presentation.screens.portfolio

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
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
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.core.utils.formatIndianCurrency
import com.tensorportfolio.presentation.components.cards.HeroCard
import com.tensorportfolio.presentation.components.common.AnimatedCurrency
import com.tensorportfolio.presentation.components.common.AvatarSize
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.StockAvatar
import com.tensorportfolio.presentation.components.inputs.QuantityStepper
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay
import org.koin.androidx.compose.koinViewModel
import java.math.BigDecimal
import java.math.RoundingMode

/**
 * Stock suggestion for autocomplete
 */
data class StockSuggestion(
    val symbol: String,
    val name: String,
    val exchange: String,
    val sector: String,
    val currentPrice: BigDecimal,
    val changePercent: Double
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AddHoldingScreen(
    viewModel: AddHoldingViewModel = koinViewModel(),
    onNavigateBack: () -> Unit = {},
    onSuccess: () -> Unit = {}
) {
    val view = LocalView.current
    val context = LocalContext.current
    val focusManager = LocalFocusManager.current
    val uiState by viewModel.uiState.collectAsState()

    // CSV file picker launcher
    val csvFileLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        uri?.let {
            context.contentResolver.openInputStream(it)?.use { stream ->
                val content = stream.bufferedReader().readText()
                viewModel.importCSV(content)
            }
        }
    }

    // Animation states
    var isVisible by remember { mutableStateOf(false) }
    var showAutoSaveIndicator by remember { mutableStateOf(false) }

    // Search state
    var isSearchFocused by remember { mutableStateOf(false) }
    var showSuggestions by remember { mutableStateOf(false) }

    // Mock suggestions (in real app, from ViewModel)
    val suggestions = remember(uiState.symbol) {
        if (uiState.symbol.length >= 2) {
            listOf(
                StockSuggestion("RELIANCE", "Reliance Industries Ltd", "NSE", "Energy", BigDecimal("2847.50"), 1.24),
                StockSuggestion("TCS", "Tata Consultancy Services", "NSE", "IT", BigDecimal("3892.15"), -0.56),
                StockSuggestion("INFY", "Infosys Limited", "NSE", "IT", BigDecimal("1567.80"), 0.89),
                StockSuggestion("HDFCBANK", "HDFC Bank Limited", "NSE", "Banking", BigDecimal("1623.40"), 0.42),
                StockSuggestion("ICICIBANK", "ICICI Bank Limited", "NSE", "Banking", BigDecimal("1089.25"), -0.18)
            ).filter {
                it.symbol.contains(uiState.symbol, ignoreCase = true) ||
                it.name.contains(uiState.symbol, ignoreCase = true)
            }
        } else emptyList()
    }

    // Entry animation
    LaunchedEffect(Unit) {
        delay(50)
        isVisible = true
    }

    // Success navigation
    LaunchedEffect(uiState.isSuccess) {
        if (uiState.isSuccess) {
            HapticUtils.success(view)
            delay(300)
            onSuccess()
        }
    }

    // CSV import success handler
    LaunchedEffect(uiState.csvImportSuccess) {
        uiState.csvImportSuccess?.let {
            HapticUtils.success(view)
            // Clear after showing success feedback
            delay(3000)
            viewModel.clearCsvImportSuccess()
        }
    }

    // Auto-save simulation
    LaunchedEffect(uiState.symbol, uiState.quantity, uiState.purchasePrice) {
        if (uiState.symbol.isNotEmpty() || uiState.purchasePrice > BigDecimal.ZERO) {
            delay(2000)
            showAutoSaveIndicator = true
            delay(2000)
            showAutoSaveIndicator = false
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
                    ) {
                        Text(
                            text = "Add Holding",
                            fontWeight = FontWeight.Bold
                        )
                        // Auto-save indicator
                        AnimatedVisibility(
                            visible = showAutoSaveIndicator,
                            enter = fadeIn() + scaleIn(),
                            exit = fadeOut() + scaleOut()
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Icon(
                                    imageVector = Icons.Default.Cloud,
                                    contentDescription = null,
                                    modifier = Modifier.size(14.dp),
                                    tint = TensorGradients.RiskLow
                                )
                                Text(
                                    text = "Draft saved",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = TensorGradients.RiskLow
                                )
                            }
                        }
                    }
                },
                navigationIcon = {
                    IconButton(onClick = {
                        HapticUtils.lightTap(view)
                        onNavigateBack()
                    }) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Back"
                        )
                    }
                },
                actions = {
                    // Import from CSV button
                    IconButton(
                        onClick = {
                            HapticUtils.lightTap(view)
                            csvFileLauncher.launch("text/*")
                        },
                        enabled = !uiState.isImportingCSV
                    ) {
                        if (uiState.isImportingCSV) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(24.dp),
                                strokeWidth = 2.dp
                            )
                        } else {
                            Icon(
                                imageVector = Icons.Outlined.FileUpload,
                                contentDescription = "Import from CSV"
                            )
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = Color.Transparent
                )
            )
        }
    ) { padding ->
        Box(modifier = Modifier.fillMaxSize()) {
            LazyColumn(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(horizontal = TensorDesignTokens.Spacing.lg),
                verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg)
            ) {
                // Search Section with Autocomplete
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(tween(300)) + slideInVertically(
                            initialOffsetY = { 20 },
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        )
                    ) {
                        SearchSection(
                            symbol = uiState.symbol,
                            onSymbolChange = {
                                viewModel.updateSymbol(it)
                                showSuggestions = it.length >= 2
                            },
                            symbolError = uiState.symbolError,
                            isLoadingQuote = uiState.isLoadingQuote,
                            isSearchFocused = isSearchFocused,
                            onFocusChanged = { isSearchFocused = it },
                            suggestions = suggestions,
                            showSuggestions = showSuggestions && isSearchFocused,
                            onSuggestionSelected = { suggestion ->
                                HapticUtils.selection(view)
                                viewModel.updateSymbol(suggestion.symbol)
                                viewModel.updateExchange(suggestion.exchange)
                                showSuggestions = false
                                focusManager.clearFocus()
                            },
                            onDismissSuggestions = { showSuggestions = false }
                        )
                    }
                }

                // Stock Preview Card (shown when stock is selected)
                item {
                    AnimatedVisibility(
                        visible = isVisible && uiState.currentPrice != null,
                        enter = fadeIn(tween(300, delayMillis = 100)) + expandVertically(
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        ),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        StockPreviewCard(
                            symbol = uiState.symbol,
                            currentPrice = uiState.currentPrice,
                            exchange = uiState.exchange
                        )
                    }
                }

                // Quantity Section
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(tween(300, delayMillis = 150)) + slideInVertically(
                            initialOffsetY = { 20 },
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        )
                    ) {
                        QuantitySection(
                            quantity = uiState.quantity,
                            onQuantityChange = viewModel::updateQuantity
                        )
                    }
                }

                // Purchase Price Section
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(tween(300, delayMillis = 200)) + slideInVertically(
                            initialOffsetY = { 20 },
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        )
                    ) {
                        PurchasePriceSection(
                            purchasePriceText = uiState.purchasePriceText,
                            onPurchasePriceChange = viewModel::updatePurchasePrice,
                            purchasePriceError = uiState.purchasePriceError,
                            currentPrice = uiState.currentPrice
                        )
                    }
                }

                // Investment Calculator
                item {
                    AnimatedVisibility(
                        visible = isVisible && uiState.purchasePrice > BigDecimal.ZERO,
                        enter = fadeIn(tween(300, delayMillis = 250)) + expandVertically(
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        ),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        InvestmentCalculator(
                            quantity = uiState.quantity,
                            purchasePrice = uiState.purchasePrice,
                            currentPrice = uiState.currentPrice
                        )
                    }
                }

                // Exchange Selection
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(tween(300, delayMillis = 300)) + slideInVertically(
                            initialOffsetY = { 20 },
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        )
                    ) {
                        ExchangeSection(
                            selectedExchange = uiState.exchange,
                            onExchangeChange = viewModel::updateExchange
                        )
                    }
                }

                // Error Message
                item {
                    AnimatedVisibility(
                        visible = uiState.errorMessage != null,
                        enter = fadeIn() + expandVertically(),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        uiState.errorMessage?.let { error ->
                            ErrorCard(
                                message = error,
                                onDismiss = viewModel::clearError
                            )
                        }
                    }
                }

                // Spacer
                item {
                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xl))
                }

                // Submit Button
                item {
                    AnimatedVisibility(
                        visible = isVisible,
                        enter = fadeIn(tween(300, delayMillis = 350)) + slideInVertically(
                            initialOffsetY = { 20 },
                            animationSpec = spring(
                                dampingRatio = TensorDesignTokens.Spring.bouncy,
                                stiffness = TensorDesignTokens.Spring.medium
                            )
                        )
                    ) {
                        GradientButton(
                            text = if (uiState.isSubmitting) "Adding Holding..." else "Add to Portfolio",
                            onClick = {
                                HapticUtils.mediumImpact(view)
                                viewModel.submitHolding()
                            },
                            enabled = uiState.isFormValid && !uiState.isSubmitting,
                            gradient = Brush.linearGradient(TensorGradients.SuccessGradient),
                            modifier = Modifier.fillMaxWidth(),
                            isLoading = uiState.isSubmitting
                        )
                    }
                }

                // Bottom padding
                item {
                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xxxl))
                }
            }
        }
    }
}

/**
 * Search section with autocomplete
 */
@Composable
private fun SearchSection(
    symbol: String,
    onSymbolChange: (String) -> Unit,
    symbolError: String?,
    isLoadingQuote: Boolean,
    isSearchFocused: Boolean,
    onFocusChanged: (Boolean) -> Unit,
    suggestions: List<StockSuggestion>,
    showSuggestions: Boolean,
    onSuggestionSelected: (StockSuggestion) -> Unit,
    onDismissSuggestions: () -> Unit
) {
    val view = LocalView.current
    val focusRequester = remember { FocusRequester() }

    Column(verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)) {
        // Section header
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            Box(
                modifier = Modifier
                    .size(32.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = Icons.Outlined.Search,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp)
                )
            }
            Column {
                Text(
                    text = "Stock Symbol",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
                Text(
                    text = "Search by ticker or company name",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        // Search field with suggestions
        Surface(
            shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = TensorDesignTokens.CardElevation.Secondary,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column {
                OutlinedTextField(
                    value = symbol,
                    onValueChange = { onSymbolChange(it.uppercase()) },
                    modifier = Modifier
                        .fillMaxWidth()
                        .focusRequester(focusRequester)
                        .onFocusChanged { onFocusChanged(it.isFocused) },
                    placeholder = {
                        Text(
                            "e.g., RELIANCE, TCS, INFY",
                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f)
                        )
                    },
                    leadingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.Search,
                            contentDescription = null,
                            tint = if (isSearchFocused) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            }
                        )
                    },
                    trailingIcon = {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (isLoadingQuote) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(20.dp),
                                    strokeWidth = 2.dp
                                )
                            } else if (symbol.isNotEmpty()) {
                                IconButton(
                                    onClick = {
                                        HapticUtils.lightTap(view)
                                        onSymbolChange("")
                                    },
                                    modifier = Modifier.size(24.dp)
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Clear,
                                        contentDescription = "Clear",
                                        modifier = Modifier.size(18.dp)
                                    )
                                }
                            }
                        }
                    },
                    singleLine = true,
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { onDismissSuggestions() }),
                    isError = symbolError != null,
                    supportingText = symbolError?.let {
                        { Text(it, color = MaterialTheme.colorScheme.error) }
                    },
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = MaterialTheme.colorScheme.primary,
                        unfocusedBorderColor = Color.Transparent
                    )
                )

                // Suggestions dropdown
                AnimatedVisibility(
                    visible = showSuggestions && suggestions.isNotEmpty(),
                    enter = fadeIn() + expandVertically(),
                    exit = fadeOut() + shrinkVertically()
                ) {
                    Divider(
                        modifier = Modifier.padding(horizontal = TensorDesignTokens.Spacing.md),
                        color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                    )
                    Column(
                        modifier = Modifier.padding(TensorDesignTokens.Spacing.sm)
                    ) {
                        suggestions.forEachIndexed { index, suggestion ->
                            SuggestionItem(
                                suggestion = suggestion,
                                onClick = { onSuggestionSelected(suggestion) },
                                delay = index * 50
                            )
                        }
                    }
                }
            }
        }

        // Popular stocks quick select
        if (symbol.isEmpty()) {
            Text(
                text = "Popular Stocks",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = TensorDesignTokens.Spacing.xs)
            )
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                val popularStocks = listOf("RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN")
                items(popularStocks) { stock ->
                    QuickSelectChip(
                        label = stock,
                        onClick = {
                            HapticUtils.selection(view)
                            onSymbolChange(stock)
                        }
                    )
                }
            }
        }
    }
}

/**
 * Stock suggestion item
 */
@Composable
private fun SuggestionItem(
    suggestion: StockSuggestion,
    onClick: () -> Unit,
    delay: Int
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.98f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    var isVisible by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        kotlinx.coroutines.delay(delay.toLong())
        isVisible = true
    }

    AnimatedVisibility(
        visible = isVisible,
        enter = fadeIn() + slideInHorizontally(initialOffsetX = { -20 })
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .scale(scale)
                .clip(RoundedCornerShape(TensorDesignTokens.Radius.md))
                .clickable(
                    interactionSource = interactionSource,
                    indication = null
                ) {
                    HapticUtils.lightTap(view)
                    onClick()
                },
            color = Color.Transparent
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(TensorDesignTokens.Spacing.md),
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md),
                verticalAlignment = Alignment.CenterVertically
            ) {
                StockAvatar(
                    symbol = suggestion.symbol,
                    size = AvatarSize.Medium
                )

                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = suggestion.symbol,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = suggestion.name,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }

                Column(horizontalAlignment = Alignment.End) {
                    Text(
                        text = suggestion.currentPrice.formatIndianCurrency(),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(2.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = if (suggestion.changePercent >= 0) {
                                Icons.AutoMirrored.Filled.TrendingUp
                            } else {
                                Icons.Default.TrendingDown
                            },
                            contentDescription = null,
                            modifier = Modifier.size(12.dp),
                            tint = if (suggestion.changePercent >= 0) {
                                TensorGradients.RiskLow
                            } else {
                                TensorGradients.RiskHigh
                            }
                        )
                        Text(
                            text = "${if (suggestion.changePercent >= 0) "+" else ""}${String.format("%.2f", suggestion.changePercent)}%",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (suggestion.changePercent >= 0) {
                                TensorGradients.RiskLow
                            } else {
                                TensorGradients.RiskHigh
                            }
                        )
                    }
                }
            }
        }
    }
}

/**
 * Quick select chip for popular stocks
 */
@Composable
private fun QuickSelectChip(
    label: String,
    onClick: () -> Unit
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.95f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    Surface(
        modifier = Modifier
            .scale(scale)
            .clip(RoundedCornerShape(TensorDesignTokens.Radius.full))
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                onClick = onClick
            ),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.full),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        border = androidx.compose.foundation.BorderStroke(
            1.dp,
            MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
        )
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            modifier = Modifier.padding(
                horizontal = TensorDesignTokens.Spacing.md,
                vertical = TensorDesignTokens.Spacing.sm
            )
        )
    }
}

/**
 * Stock preview card after selection
 */
@Composable
private fun StockPreviewCard(
    symbol: String,
    currentPrice: BigDecimal?,
    exchange: String
) {
    HeroCard(
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.lg),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg),
            verticalAlignment = Alignment.CenterVertically
        ) {
            StockAvatar(
                symbol = symbol,
                size = AvatarSize.XLarge
            )

            Column(modifier = Modifier.weight(1f)) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = symbol,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold
                    )
                    Surface(
                        shape = RoundedCornerShape(TensorDesignTokens.Radius.xs),
                        color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.5f)
                    ) {
                        Text(
                            text = exchange,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.Medium,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(
                                horizontal = TensorDesignTokens.Spacing.xs,
                                vertical = 2.dp
                            )
                        )
                    }
                }
                Text(
                    text = "Current Market Price",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            Column(horizontalAlignment = Alignment.End) {
                currentPrice?.let { price ->
                    AnimatedCurrency(
                        amount = price,
                        style = MaterialTheme.typography.headlineSmall.copy(
                            fontWeight = FontWeight.Bold
                        ),
                        color = TensorGradients.RiskLow
                    )
                }
                Row(
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(TensorGradients.RiskLow)
                    )
                    Text(
                        text = "Live",
                        style = MaterialTheme.typography.labelSmall,
                        color = TensorGradients.RiskLow
                    )
                }
            }
        }
    }
}

/**
 * Quantity section with stepper
 */
@Composable
private fun QuantitySection(
    quantity: BigDecimal,
    onQuantityChange: (BigDecimal) -> Unit
) {
    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = TensorDesignTokens.CardElevation.Secondary,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.lg),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            // Section header
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                Box(
                    modifier = Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.secondaryContainer),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Numbers,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.secondary,
                        modifier = Modifier.size(18.dp)
                    )
                }
                Column {
                    Text(
                        text = "Quantity",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Number of shares you own",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            QuantityStepper(
                value = quantity,
                onValueChange = onQuantityChange,
                minValue = BigDecimal.ONE,
                quickSelectOptions = listOf(
                    BigDecimal(1),
                    BigDecimal(10),
                    BigDecimal(50),
                    BigDecimal(100)
                )
            )
        }
    }
}

/**
 * Purchase price section
 */
@Composable
private fun PurchasePriceSection(
    purchasePriceText: String,
    onPurchasePriceChange: (String) -> Unit,
    purchasePriceError: String?,
    currentPrice: BigDecimal?
) {
    val view = LocalView.current

    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = TensorDesignTokens.CardElevation.Secondary,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.lg),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            // Section header
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                Box(
                    modifier = Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.tertiaryContainer),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Outlined.CurrencyRupee,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.tertiary,
                        modifier = Modifier.size(18.dp)
                    )
                }
                Column {
                    Text(
                        text = "Purchase Price",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Price per share at purchase",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            OutlinedTextField(
                value = purchasePriceText,
                onValueChange = onPurchasePriceChange,
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("Enter purchase price per share") },
                prefix = {
                    Text(
                        "INR ",
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        fontWeight = FontWeight.Medium
                    )
                },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                singleLine = true,
                shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
                isError = purchasePriceError != null,
                supportingText = purchasePriceError?.let {
                    { Text(it, color = MaterialTheme.colorScheme.error) }
                }
            )

            // Quick set to current price
            currentPrice?.let { price ->
                Surface(
                    modifier = Modifier
                        .clip(RoundedCornerShape(TensorDesignTokens.Radius.sm))
                        .clickable {
                            HapticUtils.selection(view)
                            onPurchasePriceChange(price.setScale(2, RoundingMode.HALF_UP).toString())
                        },
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.sm),
                    color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(TensorDesignTokens.Spacing.md),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Bolt,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = MaterialTheme.colorScheme.primary
                            )
                            Text(
                                text = "Use current market price",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                        Text(
                            text = price.formatIndianCurrency(),
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            }
        }
    }
}

/**
 * Investment calculator showing totals and P&L
 */
@Composable
private fun InvestmentCalculator(
    quantity: BigDecimal,
    purchasePrice: BigDecimal,
    currentPrice: BigDecimal?
) {
    val totalInvestment = purchasePrice * quantity
    val currentValue = currentPrice?.multiply(quantity)
    val unrealizedPnL = currentValue?.subtract(totalInvestment)
    val pnlPercent = if (totalInvestment > BigDecimal.ZERO && unrealizedPnL != null) {
        unrealizedPnL.divide(totalInvestment, 4, RoundingMode.HALF_UP)
            .multiply(BigDecimal(100))
            .setScale(2, RoundingMode.HALF_UP)
    } else null

    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = TensorDesignTokens.CardElevation.Primary,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.lg),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg)
        ) {
            // Header
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                Icon(
                    imageVector = Icons.Outlined.Calculate,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary
                )
                Text(
                    text = "Investment Calculator",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            // Stats grid
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
            ) {
                // Total Investment
                CalculatorStat(
                    label = "Total Investment",
                    value = totalInvestment,
                    modifier = Modifier.weight(1f)
                )

                // Current Value
                if (currentValue != null) {
                    CalculatorStat(
                        label = "Current Value",
                        value = currentValue,
                        valueColor = if (unrealizedPnL != null && unrealizedPnL >= BigDecimal.ZERO) {
                            TensorGradients.RiskLow
                        } else {
                            TensorGradients.RiskHigh
                        },
                        modifier = Modifier.weight(1f)
                    )
                }
            }

            // Unrealized P&L
            if (unrealizedPnL != null && pnlPercent != null) {
                Divider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "Unrealized P&L",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    Row(
                        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        val isProfit = unrealizedPnL >= BigDecimal.ZERO
                        val color = if (isProfit) TensorGradients.RiskLow else TensorGradients.RiskHigh

                        AnimatedCurrency(
                            amount = if (isProfit) unrealizedPnL else unrealizedPnL.abs().negate(),
                            style = MaterialTheme.typography.titleMedium.copy(
                                fontWeight = FontWeight.Bold
                            ),
                            color = color,
                            showSign = true
                        )

                        Surface(
                            shape = RoundedCornerShape(TensorDesignTokens.Radius.xs),
                            color = color.copy(alpha = 0.15f)
                        ) {
                            Text(
                                text = "${if (isProfit) "+" else ""}${pnlPercent}%",
                                style = MaterialTheme.typography.labelMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = color,
                                modifier = Modifier.padding(
                                    horizontal = TensorDesignTokens.Spacing.sm,
                                    vertical = 2.dp
                                )
                            )
                        }
                    }
                }
            }
        }
    }
}

/**
 * Calculator stat item
 */
@Composable
private fun CalculatorStat(
    label: String,
    value: BigDecimal,
    modifier: Modifier = Modifier,
    valueColor: Color = MaterialTheme.colorScheme.onSurface
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xxs)
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        AnimatedCurrency(
            amount = value,
            style = MaterialTheme.typography.titleMedium.copy(
                fontWeight = FontWeight.Bold
            ),
            color = valueColor
        )
    }
}

/**
 * Exchange selection section
 */
@Composable
private fun ExchangeSection(
    selectedExchange: String,
    onExchangeChange: (String) -> Unit
) {
    val view = LocalView.current

    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = TensorDesignTokens.CardElevation.Secondary,
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(TensorDesignTokens.Spacing.lg),
            verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            // Section header
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
            ) {
                Box(
                    modifier = Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.surfaceVariant),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Business,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(18.dp)
                    )
                }
                Column {
                    Text(
                        text = "Exchange",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = "Select the stock exchange",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
            ) {
                ExchangeChip(
                    label = "NSE",
                    fullName = "National Stock Exchange",
                    isSelected = selectedExchange == "NSE",
                    onClick = {
                        HapticUtils.selection(view)
                        onExchangeChange("NSE")
                    },
                    modifier = Modifier.weight(1f)
                )
                ExchangeChip(
                    label = "BSE",
                    fullName = "Bombay Stock Exchange",
                    isSelected = selectedExchange == "BSE",
                    onClick = {
                        HapticUtils.selection(view)
                        onExchangeChange("BSE")
                    },
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }
}

/**
 * Exchange chip
 */
@Composable
private fun ExchangeChip(
    label: String,
    fullName: String,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) 0.97f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val backgroundColor by animateColorAsState(
        targetValue = if (isSelected) {
            MaterialTheme.colorScheme.primaryContainer
        } else {
            MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
        },
        animationSpec = tween(TensorDesignTokens.Motion.press),
        label = "backgroundColor"
    )

    val borderColor by animateColorAsState(
        targetValue = if (isSelected) {
            MaterialTheme.colorScheme.primary
        } else {
            Color.Transparent
        },
        animationSpec = tween(TensorDesignTokens.Motion.press),
        label = "borderColor"
    )

    Surface(
        modifier = modifier
            .scale(scale)
            .height(72.dp)
            .clip(RoundedCornerShape(TensorDesignTokens.Radius.lg))
            .then(
                if (isSelected) Modifier.border(
                    2.dp,
                    borderColor,
                    RoundedCornerShape(TensorDesignTokens.Radius.lg)
                ) else Modifier
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                onClick = onClick
            ),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = backgroundColor
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(TensorDesignTokens.Spacing.md),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xs),
                verticalAlignment = Alignment.CenterVertically
            ) {
                AnimatedVisibility(
                    visible = isSelected,
                    enter = scaleIn() + fadeIn(),
                    exit = scaleOut() + fadeOut()
                ) {
                    Icon(
                        imageVector = Icons.Default.CheckCircle,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                        tint = MaterialTheme.colorScheme.primary
                    )
                }
                Text(
                    text = label,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                    color = if (isSelected) {
                        MaterialTheme.colorScheme.primary
                    } else {
                        MaterialTheme.colorScheme.onSurface
                    }
                )
            }
            Text(
                text = fullName,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

/**
 * Error card
 */
@Composable
private fun ErrorCard(
    message: String,
    onDismiss: () -> Unit
) {
    val view = LocalView.current

    Surface(
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = MaterialTheme.colorScheme.errorContainer,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.md),
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = Icons.Outlined.ErrorOutline,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error
            )
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.weight(1f)
            )
            IconButton(
                onClick = {
                    HapticUtils.lightTap(view)
                    onDismiss()
                },
                modifier = Modifier.size(24.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Close,
                    contentDescription = "Dismiss",
                    tint = MaterialTheme.colorScheme.error,
                    modifier = Modifier.size(18.dp)
                )
            }
        }
    }
}
