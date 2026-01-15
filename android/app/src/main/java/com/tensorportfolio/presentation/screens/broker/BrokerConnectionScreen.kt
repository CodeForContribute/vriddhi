package com.tensorportfolio.presentation.screens.broker

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.koin.androidx.compose.koinViewModel
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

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
    val errorMessage: String? = null,
    val successMessage: String? = null
)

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
            _uiState.update { it.copy(isLoading = true) }

            try {
                val response = apiService.connectBroker(brokerType.apiValue)
                if (response.isSuccessful) {
                    val authUrl = response.body()?.authUrl
                    if (authUrl != null) {
                        _uiState.update {
                            it.copy(
                                authUrl = authUrl,
                                isLoading = false
                            )
                        }
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to initiate broker connection"
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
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

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Connected Brokers") },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { padding ->
        if (uiState.isLoading && uiState.brokers.isEmpty()) {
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
                item {
                    // Info Card
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.primaryContainer
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Info,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                            Spacer(modifier = Modifier.width(12.dp))
                            Text(
                                text = "Connect your broker to automatically sync holdings and execute trades directly from the app.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                        }
                    }
                }

                items(uiState.brokers) { broker ->
                    BrokerCard(
                        broker = broker,
                        isSyncing = uiState.isSyncing == broker.type.apiValue,
                        onConnect = { viewModel.connectBroker(broker.type) },
                        onDisconnect = { viewModel.disconnectBroker(broker.type) },
                        onSync = { viewModel.syncBroker(broker.type, "default") },
                        onImportCSV = { csvPicker.launch("text/csv") }
                    )
                }

                item {
                    // Security Note
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.surfaceVariant
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Security,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Spacer(modifier = Modifier.width(12.dp))
                            Column {
                                Text(
                                    text = "Your data is secure",
                                    style = MaterialTheme.typography.labelLarge,
                                    fontWeight = FontWeight.Medium
                                )
                                Text(
                                    text = "We use industry-standard OAuth 2.0 for broker connections. Your credentials are never stored.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }
        }

        // Groww Import Dialog
        if (uiState.showGrowwImport) {
            GrowwImportDialog(
                onDismiss = { viewModel.dismissGrowwImport() },
                onSelectFile = { csvPicker.launch("text/*") }
            )
        }
    }
}

@Composable
private fun BrokerCard(
    broker: BrokerInfo,
    isSyncing: Boolean,
    onConnect: () -> Unit,
    onDisconnect: () -> Unit,
    onSync: () -> Unit,
    onImportCSV: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier.padding(16.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                // Broker Icon
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .clip(CircleShape)
                        .background(
                            when (broker.type) {
                                BrokerType.ZERODHA -> Color(0xFFE8F5E9)
                                BrokerType.UPSTOX -> Color(0xFFFFF3E0)
                                BrokerType.GROWW -> Color(0xFFE3F2FD)
                            }
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = broker.displayName.first().toString(),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = when (broker.type) {
                            BrokerType.ZERODHA -> Color(0xFF2E7D32)
                            BrokerType.UPSTOX -> Color(0xFFE65100)
                            BrokerType.GROWW -> Color(0xFF1565C0)
                        }
                    )
                }

                Spacer(modifier = Modifier.width(16.dp))

                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = broker.displayName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = broker.description,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }

                // Connection Status
                if (broker.isConnected) {
                    Surface(
                        color = MaterialTheme.colorScheme.primaryContainer,
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Default.CheckCircle,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp),
                                tint = MaterialTheme.colorScheme.primary
                            )
                            Spacer(modifier = Modifier.width(4.dp))
                            Text(
                                text = "Connected",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }
            }

            if (broker.isConnected) {
                Spacer(modifier = Modifier.height(12.dp))

                // Stats Row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceEvenly
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(
                            text = "${broker.holdingsCount}",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "Holdings",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }

                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(
                            text = broker.lastSync?.format(
                                DateTimeFormatter.ofPattern("dd MMM, HH:mm")
                            ) ?: "Never",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "Last Sync",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))

                // Action Buttons
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        onClick = onSync,
                        modifier = Modifier.weight(1f),
                        enabled = !isSyncing
                    ) {
                        if (isSyncing) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(16.dp),
                                strokeWidth = 2.dp
                            )
                        } else {
                            Icon(
                                Icons.Default.Sync,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp)
                            )
                        }
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Sync")
                    }

                    OutlinedButton(
                        onClick = onDisconnect,
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.error
                        )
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
                Spacer(modifier = Modifier.height(12.dp))

                // Connect Button
                Button(
                    onClick = if (broker.type == BrokerType.GROWW) onImportCSV else onConnect,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Icon(
                        imageVector = if (broker.type == BrokerType.GROWW) Icons.Default.Upload else Icons.Default.Link,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(if (broker.type == BrokerType.GROWW) "Import CSV" else "Connect")
                }
            }
        }
    }
}

@Composable
private fun GrowwImportDialog(
    onDismiss: () -> Unit,
    onSelectFile: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Import from Groww") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("To import your holdings from Groww:")

                Text("1. Open the Groww app")
                Text("2. Go to Stocks > Holdings")
                Text("3. Tap the share/export icon")
                Text("4. Select 'Export as CSV'")
                Text("5. Save the file and select it here")

                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant
                    )
                ) {
                    Row(
                        modifier = Modifier.padding(12.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            Icons.Outlined.Info,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            "Groww doesn't support OAuth. CSV import is the only way to sync holdings.",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
        },
        confirmButton = {
            Button(onClick = onSelectFile) {
                Icon(Icons.Default.Upload, contentDescription = null)
                Spacer(modifier = Modifier.width(8.dp))
                Text("Select CSV File")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}
