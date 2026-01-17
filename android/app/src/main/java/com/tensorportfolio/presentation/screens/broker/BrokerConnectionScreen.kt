package com.tensorportfolio.presentation.screens.broker

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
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
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.ShimmerBox
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.koin.androidx.compose.koinViewModel
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit

// MARK: - Data Classes

data class BrokerInfo(
    val type: BrokerType,
    val displayName: String,
    val description: String,
    val isConnected: Boolean = false,
    val lastSync: LocalDateTime? = null,
    val holdingsCount: Int = 0
)

enum class BrokerType(val apiValue: String) {
    ZERODHA("zerodha"),
    UPSTOX("upstox"),
    GROWW("groww")
}

data class BrokerConnectionUiState(
    val brokers: List<BrokerInfo> = emptyList(),
    val isLoading: Boolean = false,
    val isSyncing: String? = null, // broker type being synced
    val authUrl: String? = null,
    val showGrowwImport: Boolean = false,
    val isAuthenticating: String? = null, // broker being authenticated
    val errorMessage: String? = null,
    val successMessage: String? = null
)

// Brand colors for brokers
object BrokerBrandColors {
    val ZerodhaPrimary = Color(0xFF387ED1)
    val ZerodhaSecondary = Color(0xFF5B9BD5)
    val ZerodhaBackground = Color(0xFFE8F4FD)

    val UpstoxPrimary = Color(0xFF7B2D92)
    val UpstoxSecondary = Color(0xFF9B4DB0)
    val UpstoxBackground = Color(0xFFF3E5F5)

    val GrowwPrimary = Color(0xFF00D09C)
    val GrowwSecondary = Color(0xFF34D9B0)
    val GrowwBackground = Color(0xFFE0F7F2)
}

// MARK: - ViewModel

class BrokerConnectionViewModel(
    private val apiService: ApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(BrokerConnectionUiState())
    val uiState: StateFlow<BrokerConnectionUiState> = _uiState.asStateFlow()

    init {
        loadBrokers()
    }

    fun loadBrokers() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            try {
                val response = apiService.getConnectedBrokers()
                if (response.isSuccessful) {
                    val connectedBrokers = response.body()?.brokers ?: emptyList()

                    val brokers = listOf(
                        BrokerInfo(
                            type = BrokerType.ZERODHA,
                            displayName = "Zerodha Kite",
                            description = "India's largest stockbroker. Connect via OAuth.",
                            isConnected = connectedBrokers.any { it.type == "zerodha" },
                            lastSync = connectedBrokers.find { it.type == "zerodha" }?.lastSync?.let {
                                LocalDateTime.parse(it, DateTimeFormatter.ISO_DATE_TIME)
                            },
                            holdingsCount = connectedBrokers.find { it.type == "zerodha" }?.holdingsCount ?: 0
                        ),
                        BrokerInfo(
                            type = BrokerType.UPSTOX,
                            displayName = "Upstox",
                            description = "Popular discount broker. Connect via OAuth.",
                            isConnected = connectedBrokers.any { it.type == "upstox" },
                            lastSync = connectedBrokers.find { it.type == "upstox" }?.lastSync?.let {
                                LocalDateTime.parse(it, DateTimeFormatter.ISO_DATE_TIME)
                            },
                            holdingsCount = connectedBrokers.find { it.type == "upstox" }?.holdingsCount ?: 0
                        ),
                        BrokerInfo(
                            type = BrokerType.GROWW,
                            displayName = "Groww",
                            description = "Import holdings via CSV export from Groww app.",
                            isConnected = connectedBrokers.any { it.type == "groww" },
                            lastSync = connectedBrokers.find { it.type == "groww" }?.lastSync?.let {
                                LocalDateTime.parse(it, DateTimeFormatter.ISO_DATE_TIME)
                            },
                            holdingsCount = connectedBrokers.find { it.type == "groww" }?.holdingsCount ?: 0
                        )
                    )

                    _uiState.update {
                        it.copy(
                            brokers = brokers,
                            isLoading = false
                        )
                    }
                } else {
                    // Set default brokers on error
                    setDefaultBrokers()
                }
            } catch (e: Exception) {
                setDefaultBrokers()
            }
        }
    }

    private fun setDefaultBrokers() {
        _uiState.update {
            it.copy(
                brokers = listOf(
                    BrokerInfo(
                        type = BrokerType.ZERODHA,
                        displayName = "Zerodha Kite",
                        description = "India's largest stockbroker. Connect via OAuth."
                    ),
                    BrokerInfo(
                        type = BrokerType.UPSTOX,
                        displayName = "Upstox",
                        description = "Popular discount broker. Connect via OAuth."
                    ),
                    BrokerInfo(
                        type = BrokerType.GROWW,
                        displayName = "Groww",
                        description = "Import holdings via CSV export from Groww app."
                    )
                ),
                isLoading = false
            )
        }
    }

    fun connectBroker(brokerType: BrokerType) {
        if (brokerType == BrokerType.GROWW) {
            _uiState.update { it.copy(showGrowwImport = true) }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isAuthenticating = brokerType.apiValue) }

            try {
                val response = apiService.connectBroker(brokerType.apiValue)
                if (response.isSuccessful) {
                    val authUrl = response.body()?.authUrl
                    if (authUrl != null) {
                        _uiState.update {
                            it.copy(
                                authUrl = authUrl,
                                isAuthenticating = null
                            )
                        }
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isAuthenticating = null,
                            errorMessage = "Failed to initiate broker connection"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isAuthenticating = null,
                        errorMessage = e.message ?: "Connection failed"
                    )
                }
            }
        }
    }

    fun disconnectBroker(brokerType: BrokerType) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            try {
                val response = apiService.disconnectBroker(brokerType.apiValue)
                if (response.isSuccessful) {
                    loadBrokers()
                    _uiState.update {
                        it.copy(successMessage = "${brokerType.name} disconnected successfully")
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to disconnect broker"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Disconnection failed"
                    )
                }
            }
        }
    }

    fun syncBroker(brokerType: BrokerType, portfolioId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isSyncing = brokerType.apiValue) }

            try {
                val response = apiService.syncBroker(brokerType.apiValue, portfolioId)
                if (response.isSuccessful) {
                    loadBrokers()
                    _uiState.update {
                        it.copy(
                            isSyncing = null,
                            successMessage = "Holdings synced successfully"
                        )
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isSyncing = null,
                            errorMessage = "Sync failed"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isSyncing = null,
                        errorMessage = e.message ?: "Sync failed"
                    )
                }
            }
        }
    }

    fun importGrowwCSV(portfolioId: String, csvContent: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, showGrowwImport = false) }

            try {
                val response = apiService.importGrowwCSV(portfolioId, csvContent)
                if (response.isSuccessful) {
                    loadBrokers()
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            successMessage = "Groww holdings imported successfully"
                        )
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "CSV import failed"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Import failed"
                    )
                }
            }
        }
    }

    fun clearAuthUrl() {
        _uiState.update { it.copy(authUrl = null) }
    }

    fun dismissGrowwImport() {
        _uiState.update { it.copy(showGrowwImport = false) }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun clearSuccess() {
        _uiState.update { it.copy(successMessage = null) }
    }

    /**
     * Handle OAuth callback from broker authorization.
     * Called when the app receives a deep link callback from the broker's OAuth flow.
     */
    fun handleOAuthCallback(broker: String, code: String, state: String?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            try {
                val response = apiService.exchangeBrokerAuthCode(broker, code, state)
                if (response.isSuccessful) {
                    // Reload brokers to reflect the new connection
                    loadBrokers()
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            successMessage = "Successfully connected to ${broker.replaceFirstChar { c -> c.uppercase() }}"
                        )
                    }
                } else {
                    val errorBody = response.errorBody()?.string()
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to complete broker connection: $errorBody"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Failed to complete broker connection"
                    )
                }
            }
        }
    }
}

// MARK: - Screen

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BrokerConnectionScreen(
    onNavigateBack: () -> Unit,
    viewModel: BrokerConnectionViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    val uriHandler = LocalUriHandler.current
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }

    // Handle OAuth redirect
    LaunchedEffect(uiState.authUrl) {
        uiState.authUrl?.let { url ->
            uriHandler.openUri(url)
            viewModel.clearAuthUrl()
        }
    }

    // Show error snackbar
    LaunchedEffect(uiState.errorMessage) {
        uiState.errorMessage?.let { error ->
            snackbarHostState.showSnackbar(error)
            viewModel.clearError()
        }
    }

    // Show success snackbar
    LaunchedEffect(uiState.successMessage) {
        uiState.successMessage?.let { message ->
            snackbarHostState.showSnackbar(message)
            viewModel.clearSuccess()
        }
    }

    // CSV file picker for Groww
    val csvPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        uri?.let {
            context.contentResolver.openInputStream(it)?.use { stream ->
                val content = stream.bufferedReader().readText()
                viewModel.importGrowwCSV("default", content)
            }
        }
    }

    Box(modifier = Modifier.fillMaxSize()) {
        Scaffold(
            topBar = {
                TopAppBar(
                    title = {
                        Text(
                            "Connected Brokers",
                            fontWeight = FontWeight.Bold
                        )
                    },
                    navigationIcon = {
                        IconButton(onClick = onNavigateBack) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = MaterialTheme.colorScheme.surface
                    )
                )
            },
            snackbarHost = { SnackbarHost(snackbarHostState) }
        ) { padding ->
            if (uiState.isLoading && uiState.brokers.isEmpty()) {
                // Loading state with shimmer
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(padding),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    item { ShimmerBox(modifier = Modifier.fillMaxWidth().height(100.dp)) }
                    items(3) {
                        ShimmerBox(modifier = Modifier.fillMaxWidth().height(180.dp))
                    }
                    item { ShimmerBox(modifier = Modifier.fillMaxWidth().height(120.dp)) }
                }
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(padding),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)
                ) {
                    // Hero Info Card
                    item {
                        PremiumInfoCard()
                    }

                    // Connected brokers count
                    item {
                        val connectedCount = uiState.brokers.count { it.isConnected }
                        val totalHoldings = uiState.brokers.sumOf { it.holdingsCount }

                        ConnectionSummaryCard(
                            connectedCount = connectedCount,
                            totalHoldings = totalHoldings
                        )
                    }

                    // Broker Cards
                    items(uiState.brokers) { broker ->
                        PremiumBrokerCard(
                            broker = broker,
                            isSyncing = uiState.isSyncing == broker.type.apiValue,
                            isAuthenticating = uiState.isAuthenticating == broker.type.apiValue,
                            onConnect = { viewModel.connectBroker(broker.type) },
                            onDisconnect = { viewModel.disconnectBroker(broker.type) },
                            onSync = { viewModel.syncBroker(broker.type, "default") },
                            onImportCSV = { csvPicker.launch("text/csv") }
                        )
                    }

                    // Security Trust Footer
                    item {
                        SecurityTrustFooter()
                    }
                }
            }
        }

        // OAuth Loading Overlay
        AnimatedVisibility(
            visible = uiState.isAuthenticating != null,
            enter = fadeIn(),
            exit = fadeOut()
        ) {
            OAuthLoadingOverlay(
                brokerName = when (uiState.isAuthenticating) {
                    "zerodha" -> "Zerodha Kite"
                    "upstox" -> "Upstox"
                    else -> "Broker"
                }
            )
        }

        // Groww Import Dialog
        if (uiState.showGrowwImport) {
            PremiumGrowwImportDialog(
                onDismiss = { viewModel.dismissGrowwImport() },
                onSelectFile = { csvPicker.launch("text/*") }
            )
        }
    }
}

@Composable
private fun PremiumInfoCard() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = Color.Transparent
        ),
        shape = RoundedCornerShape(16.dp)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(
                    brush = Brush.linearGradient(TensorGradients.PrimaryGradient)
                )
                .padding(20.dp)
        ) {
            // Decorative circles
            Box(
                modifier = Modifier
                    .size(80.dp)
                    .offset(x = (-20).dp, y = (-20).dp)
                    .background(Color.White.copy(alpha = 0.1f), CircleShape)
                    .blur(20.dp)
            )

            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .background(Color.White.copy(alpha = 0.2f), CircleShape),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Link,
                        contentDescription = null,
                        tint = Color.White,
                        modifier = Modifier.size(24.dp)
                    )
                }

                Spacer(modifier = Modifier.width(16.dp))

                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Link Your Broker",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = Color.White
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Connect your broker to automatically sync holdings and execute trades directly from the app.",
                        style = MaterialTheme.typography.bodySmall,
                        color = Color.White.copy(alpha = 0.9f)
                    )
                }
            }
        }
    }
}

@Composable
private fun ConnectionSummaryCard(
    connectedCount: Int,
    totalHoldings: Int
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Connected count card
        Card(
            modifier = Modifier.weight(1f),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f)
            ),
            shape = RoundedCornerShape(12.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = connectedCount.toString(),
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary
                )
                Text(
                    text = "Connected",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        // Total holdings card
        Card(
            modifier = Modifier.weight(1f),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.tertiaryContainer.copy(alpha = 0.3f)
            ),
            shape = RoundedCornerShape(12.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = totalHoldings.toString(),
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.tertiary
                )
                Text(
                    text = "Holdings Synced",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
private fun PremiumBrokerCard(
    broker: BrokerInfo,
    isSyncing: Boolean,
    isAuthenticating: Boolean,
    onConnect: () -> Unit,
    onDisconnect: () -> Unit,
    onSync: () -> Unit,
    onImportCSV: () -> Unit
) {
    val brandColors = when (broker.type) {
        BrokerType.ZERODHA -> Triple(
            BrokerBrandColors.ZerodhaPrimary,
            BrokerBrandColors.ZerodhaSecondary,
            BrokerBrandColors.ZerodhaBackground
        )
        BrokerType.UPSTOX -> Triple(
            BrokerBrandColors.UpstoxPrimary,
            BrokerBrandColors.UpstoxSecondary,
            BrokerBrandColors.UpstoxBackground
        )
        BrokerType.GROWW -> Triple(
            BrokerBrandColors.GrowwPrimary,
            BrokerBrandColors.GrowwSecondary,
            BrokerBrandColors.GrowwBackground
        )
    }

    val (primaryColor, secondaryColor, backgroundColor) = brandColors

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        ),
        shape = RoundedCornerShape(16.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp)
    ) {
        Column {
            // Brand Header
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        brush = Brush.linearGradient(
                            colors = listOf(primaryColor, secondaryColor)
                        )
                    )
                    .padding(16.dp)
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    // Logo placeholder
                    Box(
                        modifier = Modifier
                            .size(48.dp)
                            .background(Color.White, RoundedCornerShape(12.dp)),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = broker.displayName.first().toString(),
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                            color = primaryColor
                        )
                    }

                    Spacer(modifier = Modifier.width(16.dp))

                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = broker.displayName,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = Color.White
                        )
                        Text(
                            text = broker.description,
                            style = MaterialTheme.typography.bodySmall,
                            color = Color.White.copy(alpha = 0.9f),
                            maxLines = 2
                        )
                    }

                    // Connection Status Badge
                    if (broker.isConnected) {
                        ConnectionStatusBadge()
                    }
                }
            }

            // Content Section
            Column(
                modifier = Modifier.padding(16.dp)
            ) {
                if (broker.isConnected) {
                    // Stats Row
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceEvenly
                    ) {
                        StatItem(
                            value = "${broker.holdingsCount}",
                            label = "Holdings",
                            icon = Icons.Outlined.Inventory2
                        )

                        Box(
                            modifier = Modifier
                                .width(1.dp)
                                .height(40.dp)
                                .background(MaterialTheme.colorScheme.outlineVariant)
                        )

                        StatItem(
                            value = formatLastSync(broker.lastSync),
                            label = "Last Sync",
                            icon = Icons.Outlined.AccessTime
                        )
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    // Action Buttons
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        // Sync Button
                        OutlinedButton(
                            onClick = onSync,
                            modifier = Modifier.weight(1f),
                            enabled = !isSyncing,
                            colors = ButtonDefaults.outlinedButtonColors(
                                contentColor = primaryColor
                            ),
                            border = ButtonDefaults.outlinedButtonBorder.copy(
                                brush = Brush.linearGradient(listOf(primaryColor, secondaryColor))
                            ),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            if (isSyncing) {
                                val infiniteTransition = rememberInfiniteTransition(label = "sync")
                                val rotation by infiniteTransition.animateFloat(
                                    initialValue = 0f,
                                    targetValue = 360f,
                                    animationSpec = infiniteRepeatable(
                                        animation = tween(1000, easing = LinearEasing),
                                        repeatMode = RepeatMode.Restart
                                    ),
                                    label = "rotation"
                                )
                                Icon(
                                    Icons.Default.Sync,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp).rotate(rotation)
                                )
                            } else {
                                Icon(
                                    Icons.Default.Sync,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(if (isSyncing) "Syncing..." else "Sync Now")
                        }

                        // Disconnect Button
                        OutlinedButton(
                            onClick = onDisconnect,
                            modifier = Modifier.weight(1f),
                            colors = ButtonDefaults.outlinedButtonColors(
                                contentColor = MaterialTheme.colorScheme.error
                            ),
                            shape = RoundedCornerShape(12.dp)
                        ) {
                            Icon(
                                Icons.Default.LinkOff,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Disconnect")
                        }
                    }
                } else {
                    // Not connected state
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        // Features list
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceEvenly
                        ) {
                            FeatureChip(icon = Icons.Outlined.Sync, text = "Auto Sync")
                            FeatureChip(icon = Icons.Outlined.Security, text = "Secure")
                            FeatureChip(icon = Icons.Outlined.Speed, text = "Real-time")
                        }

                        Spacer(modifier = Modifier.height(16.dp))

                        // Connect Button
                        GradientButton(
                            text = if (broker.type == BrokerType.GROWW) "Import CSV" else "Connect ${broker.displayName}",
                            onClick = if (broker.type == BrokerType.GROWW) onImportCSV else onConnect,
                            modifier = Modifier.fillMaxWidth(),
                            enabled = !isAuthenticating,
                            isLoading = isAuthenticating,
                            gradientColors = listOf(primaryColor, secondaryColor)
                        )

                        if (broker.type == BrokerType.GROWW) {
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                text = "Groww doesn't support OAuth",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ConnectionStatusBadge() {
    val infiniteTransition = rememberInfiniteTransition(label = "pulse")
    val scale by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.1f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "scale"
    )

    Surface(
        color = Color(0xFF22C55E),
        shape = RoundedCornerShape(8.dp),
        modifier = Modifier.scale(scale)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(8.dp)
                    .background(Color.White, CircleShape)
            )
            Spacer(modifier = Modifier.width(6.dp))
            Text(
                text = "Connected",
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                color = Color.White
            )
        }
    }
}

@Composable
private fun StatItem(
    value: String,
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(16.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.width(4.dp))
            Text(
                text = value,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold
            )
        }
        Spacer(modifier = Modifier.height(2.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun FeatureChip(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    text: String
) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        shape = RoundedCornerShape(8.dp)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(14.dp),
                tint = MaterialTheme.colorScheme.primary
            )
            Spacer(modifier = Modifier.width(4.dp))
            Text(
                text = text,
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
private fun SecurityTrustFooter() {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
        ),
        shape = RoundedCornerShape(16.dp)
    ) {
        Column(
            modifier = Modifier.padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = Icons.Outlined.VerifiedUser,
                    contentDescription = null,
                    tint = Color(0xFF22C55E),
                    modifier = Modifier.size(24.dp)
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "Your data is secure",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Text(
                text = "We use industry-standard OAuth 2.0 for broker connections. Your credentials are never stored on our servers.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
            )

            Spacer(modifier = Modifier.height(16.dp))

            // Security Badges
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly
            ) {
                SecurityBadge(icon = Icons.Outlined.Lock, text = "256-bit SSL")
                SecurityBadge(icon = Icons.Outlined.Shield, text = "OAuth 2.0")
                SecurityBadge(icon = Icons.Outlined.PrivacyTip, text = "SEBI Compliant")
            }
        }
    }
}

@Composable
private fun SecurityBadge(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    text: String
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(40.dp)
                .background(
                    MaterialTheme.colorScheme.surface,
                    CircleShape
                ),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(20.dp),
                tint = MaterialTheme.colorScheme.primary
            )
        }
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun OAuthLoadingOverlay(brokerName: String) {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.7f)),
        contentAlignment = Alignment.Center
    ) {
        Card(
            modifier = Modifier
                .padding(32.dp)
                .fillMaxWidth(),
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surface
            )
        ) {
            Column(
                modifier = Modifier.padding(32.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                // Animated loading indicator
                val infiniteTransition = rememberInfiniteTransition(label = "loading")
                val rotation by infiniteTransition.animateFloat(
                    initialValue = 0f,
                    targetValue = 360f,
                    animationSpec = infiniteRepeatable(
                        animation = tween(1500, easing = LinearEasing),
                        repeatMode = RepeatMode.Restart
                    ),
                    label = "rotation"
                )

                Box(
                    modifier = Modifier.size(80.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Canvas(modifier = Modifier.size(80.dp)) {
                        drawArc(
                            brush = Brush.sweepGradient(
                                colors = TensorGradients.PrimaryGradient + Color.Transparent
                            ),
                            startAngle = rotation,
                            sweepAngle = 270f,
                            useCenter = false,
                            style = Stroke(width = 6.dp.toPx(), cap = StrokeCap.Round)
                        )
                    }

                    Icon(
                        imageVector = Icons.Outlined.Link,
                        contentDescription = null,
                        modifier = Modifier.size(32.dp),
                        tint = MaterialTheme.colorScheme.primary
                    )
                }

                Spacer(modifier = Modifier.height(24.dp))

                Text(
                    text = "Connecting to $brokerName",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )

                Spacer(modifier = Modifier.height(8.dp))

                Text(
                    text = "Opening authentication page...",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center
                )

                Spacer(modifier = Modifier.height(4.dp))

                Text(
                    text = "You'll be redirected to complete the login",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center
                )
            }
        }
    }
}

@Composable
private fun PremiumGrowwImportDialog(
    onDismiss: () -> Unit,
    onSelectFile: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        shape = RoundedCornerShape(24.dp),
        containerColor = MaterialTheme.colorScheme.surface,
        title = {
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .background(
                            BrokerBrandColors.GrowwBackground,
                            RoundedCornerShape(10.dp)
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "G",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = BrokerBrandColors.GrowwPrimary
                    )
                }
                Spacer(modifier = Modifier.width(12.dp))
                Text(
                    "Import from Groww",
                    fontWeight = FontWeight.Bold
                )
            }
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Text(
                    "Follow these steps to export your holdings:",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )

                // Steps
                listOf(
                    "Open the Groww app",
                    "Go to Stocks → Holdings",
                    "Tap the share/export icon",
                    "Select 'Export as CSV'",
                    "Save the file and select it here"
                ).forEachIndexed { index, step ->
                    ImportStepItem(
                        stepNumber = index + 1,
                        text = step
                    )
                }

                // Note card
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    ),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.Top
                    ) {
                        Icon(
                            Icons.Outlined.Info,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            "Groww doesn't support OAuth. CSV import is the secure way to sync your holdings.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        },
        confirmButton = {
            GradientButton(
                text = "Select CSV File",
                onClick = onSelectFile,
                gradientColors = listOf(
                    BrokerBrandColors.GrowwPrimary,
                    BrokerBrandColors.GrowwSecondary
                )
            )
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}

@Composable
private fun ImportStepItem(
    stepNumber: Int,
    text: String
) {
    Row(
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(
            modifier = Modifier
                .size(28.dp)
                .background(
                    MaterialTheme.colorScheme.primaryContainer,
                    CircleShape
                ),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = stepNumber.toString(),
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )
        }
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}

private fun formatLastSync(lastSync: LocalDateTime?): String {
    if (lastSync == null) return "Never"

    val now = LocalDateTime.now()
    val minutes = ChronoUnit.MINUTES.between(lastSync, now)
    val hours = ChronoUnit.HOURS.between(lastSync, now)
    val days = ChronoUnit.DAYS.between(lastSync, now)

    return when {
        minutes < 1 -> "Just now"
        minutes < 60 -> "${minutes}m ago"
        hours < 24 -> "${hours}h ago"
        days < 7 -> "${days}d ago"
        else -> lastSync.format(DateTimeFormatter.ofPattern("dd MMM"))
    }
}
