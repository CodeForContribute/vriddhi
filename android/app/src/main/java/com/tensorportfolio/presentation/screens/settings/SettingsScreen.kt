package com.tensorportfolio.presentation.screens.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import org.koin.androidx.compose.koinViewModel
import java.time.format.DateTimeFormatter

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    onNavigateToBrokerConnect: () -> Unit = {},
    onNavigateToLogin: () -> Unit = {},
    viewModel: SettingsViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    var showLogoutDialog by remember { mutableStateOf(false) }
    var showDeleteAccountDialog by remember { mutableStateOf(false) }
    var showPINSetup by remember { mutableStateOf(false) }
    var showTOTPSetup by remember { mutableStateOf(false) }
    var showThemeDialog by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.loadSettings()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Settings") }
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
            // Profile Section
            item {
                SettingsSection(title = "Profile") {
                    ProfileCard(user = uiState.user)
                }
            }

            // Connected Brokers Section
            item {
                SettingsSection(title = "Connected Brokers") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            uiState.connectedBrokers.forEach { broker ->
                                BrokerRow(broker = broker)
                                HorizontalDivider()
                            }

                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { onNavigateToBrokerConnect() }
                                    .padding(16.dp),
                                horizontalArrangement = Arrangement.spacedBy(12.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    imageVector = Icons.Default.AddCircle,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.primary
                                )
                                Text(
                                    text = "Connect Broker",
                                    color = MaterialTheme.colorScheme.primary
                                )
                            }
                        }
                    }
                }
            }

            // Security Section
            item {
                SettingsSection(title = "Security") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            // Biometric
                            SettingsToggleRow(
                                icon = Icons.Default.Fingerprint,
                                title = "Biometric Login",
                                subtitle = "Use fingerprint or face to unlock",
                                checked = uiState.biometricEnabled,
                                onCheckedChange = { viewModel.toggleBiometric(it) }
                            )

                            HorizontalDivider()

                            // PIN
                            SettingsClickableRow(
                                icon = Icons.Default.Lock,
                                title = "6-Digit PIN",
                                subtitle = if (uiState.hasPIN) "Change PIN" else "Set up PIN",
                                showCheck = uiState.hasPIN,
                                onClick = { showPINSetup = true }
                            )

                            HorizontalDivider()

                            // 2FA
                            SettingsClickableRow(
                                icon = Icons.Default.Key,
                                title = "Two-Factor Authentication",
                                subtitle = if (uiState.has2FA) "Enabled" else "Protect your trades",
                                showCheck = uiState.has2FA,
                                onClick = { showTOTPSetup = true }
                            )
                        }
                    }

                    Text(
                        text = "2FA is required for trade execution",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 8.dp, start = 4.dp)
                    )
                }
            }

            // Notifications Section
            item {
                SettingsSection(title = "Notifications") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            SettingsToggleRow(
                                icon = Icons.Default.Notifications,
                                title = "Push Notifications",
                                subtitle = "Receive app notifications",
                                checked = uiState.pushNotificationsEnabled,
                                onCheckedChange = { viewModel.togglePushNotifications(it) }
                            )

                            if (uiState.pushNotificationsEnabled) {
                                HorizontalDivider()

                                SettingsToggleRow(
                                    title = "Trade Confirmations",
                                    checked = uiState.tradeNotifications,
                                    onCheckedChange = { viewModel.toggleTradeNotifications(it) }
                                )

                                HorizontalDivider()

                                SettingsToggleRow(
                                    title = "Price Alerts",
                                    checked = uiState.priceAlerts,
                                    onCheckedChange = { viewModel.togglePriceAlerts(it) }
                                )

                                HorizontalDivider()

                                SettingsToggleRow(
                                    title = "Market Updates",
                                    checked = uiState.marketUpdates,
                                    onCheckedChange = { viewModel.toggleMarketUpdates(it) }
                                )

                                HorizontalDivider()

                                SettingsToggleRow(
                                    title = "Tax Reminders",
                                    checked = uiState.taxReminders,
                                    onCheckedChange = { viewModel.toggleTaxReminders(it) }
                                )
                            }
                        }
                    }
                }
            }

            // Appearance Section
            item {
                SettingsSection(title = "Appearance") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            SettingsClickableRow(
                                icon = Icons.Default.Palette,
                                title = "Theme",
                                subtitle = uiState.selectedTheme.displayName,
                                onClick = { showThemeDialog = true }
                            )

                            HorizontalDivider()

                            SettingsClickableRow(
                                icon = Icons.Default.Numbers,
                                title = "Number Format",
                                subtitle = if (uiState.useIndianFormat) "Indian (Lakhs, Crores)" else "International"
                            ) {
                                viewModel.toggleNumberFormat()
                            }
                        }
                    }
                }
            }

            // Data & Privacy Section
            item {
                SettingsSection(title = "Data & Privacy") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            SettingsClickableRow(
                                icon = Icons.Default.PrivacyTip,
                                title = "Privacy Policy",
                                onClick = { /* Navigate */ }
                            )

                            HorizontalDivider()

                            SettingsClickableRow(
                                icon = Icons.Default.Description,
                                title = "Terms of Service",
                                onClick = { /* Navigate */ }
                            )

                            HorizontalDivider()

                            SettingsClickableRow(
                                icon = Icons.Default.Download,
                                title = "Export My Data",
                                onClick = { viewModel.exportData() }
                            )
                        }
                    }
                }
            }

            // About Section
            item {
                SettingsSection(title = "About") {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(16.dp),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text("Version")
                                Text(
                                    text = uiState.appVersion,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }

                            HorizontalDivider()

                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(16.dp),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text("Build")
                                Text(
                                    text = uiState.buildNumber,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }

                            HorizontalDivider()

                            SettingsClickableRow(
                                title = "Open Source Licenses",
                                onClick = { /* Navigate */ }
                            )
                        }
                    }
                }
            }

            // Account Actions
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = { showLogoutDialog = true },
                        modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer,
                            contentColor = MaterialTheme.colorScheme.error
                        )
                    ) {
                        Text("Log Out")
                    }

                    TextButton(
                        onClick = { showDeleteAccountDialog = true },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = "Delete Account",
                            color = MaterialTheme.colorScheme.error
                        )
                    }
                }
            }
        }
    }

    // Logout Confirmation Dialog
    if (showLogoutDialog) {
        AlertDialog(
            onDismissRequest = { showLogoutDialog = false },
            title = { Text("Log Out") },
            text = { Text("Are you sure you want to log out?") },
            confirmButton = {
                TextButton(
                    onClick = {
                        viewModel.logout()
                        showLogoutDialog = false
                        onNavigateToLogin()
                    }
                ) {
                    Text("Log Out", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { showLogoutDialog = false }) {
                    Text("Cancel")
                }
            }
        )
    }

    // Delete Account Confirmation Dialog
    if (showDeleteAccountDialog) {
        AlertDialog(
            onDismissRequest = { showDeleteAccountDialog = false },
            title = { Text("Delete Account") },
            text = { Text("This action cannot be undone. All your data will be permanently deleted.") },
            confirmButton = {
                TextButton(
                    onClick = {
                        viewModel.deleteAccount()
                        showDeleteAccountDialog = false
                        onNavigateToLogin()
                    }
                ) {
                    Text("Delete", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { showDeleteAccountDialog = false }) {
                    Text("Cancel")
                }
            }
        )
    }

    // Theme Selection Dialog
    if (showThemeDialog) {
        AlertDialog(
            onDismissRequest = { showThemeDialog = false },
            title = { Text("Select Theme") },
            text = {
                Column {
                    AppTheme.entries.forEach { theme ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable {
                                    viewModel.setTheme(theme)
                                    showThemeDialog = false
                                }
                                .padding(vertical = 12.dp),
                            horizontalArrangement = Arrangement.spacedBy(12.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            RadioButton(
                                selected = uiState.selectedTheme == theme,
                                onClick = {
                                    viewModel.setTheme(theme)
                                    showThemeDialog = false
                                }
                            )
                            Text(theme.displayName)
                        }
                    }
                }
            },
            confirmButton = {}
        )
    }

    // PIN Setup Sheet
    if (showPINSetup) {
        PINSetupDialog(
            onDismiss = { showPINSetup = false },
            onComplete = {
                viewModel.onPINSet()
                showPINSetup = false
            }
        )
    }

    // TOTP Setup Sheet
    if (showTOTPSetup) {
        TOTPSetupDialog(
            viewModel = viewModel,
            onDismiss = { showTOTPSetup = false },
            onComplete = {
                viewModel.on2FAEnabled()
                showTOTPSetup = false
            }
        )
    }
}

@Composable
fun SettingsSection(
    title: String,
    content: @Composable () -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.SemiBold,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        content()
    }
}

@Composable
fun ProfileCard(user: UserProfile?) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(60.dp)
                    .clip(CircleShape)
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = user?.initials ?: "?",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer
                )
            }

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = user?.name ?: "Loading...",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )

                Text(
                    text = user?.email ?: "",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                user?.kycLevel?.let { level ->
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = if (level == "full") Icons.Default.VerifiedUser else Icons.Default.Shield,
                            contentDescription = null,
                            modifier = Modifier.size(14.dp),
                            tint = if (level == "full") Color(0xFF4CAF50) else Color(0xFFFF9800)
                        )
                        Text(
                            text = "KYC: ${level.replaceFirstChar { it.uppercase() }}",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (level == "full") Color(0xFF4CAF50) else Color(0xFFFF9800)
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun BrokerRow(broker: ConnectedBroker) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(
            modifier = Modifier
                .size(40.dp)
                .clip(RoundedCornerShape(8.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = broker.type.name.first().toString(),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold
            )
        }

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = broker.type.displayName,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium
            )
            Text(
                text = "Last synced: ${broker.lastSynced.format(DateTimeFormatter.ofPattern("dd/MM HH:mm"))}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        Box(
            modifier = Modifier
                .size(8.dp)
                .clip(CircleShape)
                .background(if (broker.isActive) Color(0xFF4CAF50) else Color(0xFFF44336))
        )
    }
}

@Composable
fun SettingsToggleRow(
    icon: ImageVector? = null,
    title: String,
    subtitle: String? = null,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        icon?.let {
            Icon(
                imageVector = it,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary
            )
        }

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyMedium
            )
            subtitle?.let {
                Text(
                    text = it,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange
        )
    }
}

@Composable
fun SettingsClickableRow(
    icon: ImageVector? = null,
    title: String,
    subtitle: String? = null,
    showCheck: Boolean = false,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        icon?.let {
            Icon(
                imageVector = it,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary
            )
        }

        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyMedium
            )
            subtitle?.let {
                Text(
                    text = it,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        if (showCheck) {
            Icon(
                imageVector = Icons.Default.CheckCircle,
                contentDescription = null,
                tint = Color(0xFF4CAF50),
                modifier = Modifier.size(20.dp)
            )
        }

        Icon(
            imageVector = Icons.Default.ChevronRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
fun PINSetupDialog(
    onDismiss: () -> Unit,
    onComplete: () -> Unit
) {
    var pin by remember { mutableStateOf("") }
    var confirmPin by remember { mutableStateOf("") }
    var step by remember { mutableIntStateOf(1) }
    var error by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (step == 1) "Create PIN" else "Confirm PIN") },
        text = {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Text(
                    text = if (step == 1) "Enter a 6-digit PIN" else "Re-enter your PIN",
                    style = MaterialTheme.typography.bodyMedium
                )

                // PIN dots
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    val currentPin = if (step == 1) pin else confirmPin
                    repeat(6) { index ->
                        Box(
                            modifier = Modifier
                                .size(16.dp)
                                .clip(CircleShape)
                                .background(
                                    if (currentPin.length > index)
                                        MaterialTheme.colorScheme.primary
                                    else
                                        MaterialTheme.colorScheme.surfaceVariant
                                )
                        )
                    }
                }

                // Number pad
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("123", "456", "789", " 0<").forEach { row ->
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            row.forEach { char ->
                                when (char) {
                                    ' ' -> Spacer(modifier = Modifier.size(60.dp))
                                    '<' -> {
                                        IconButton(
                                            onClick = {
                                                if (step == 1 && pin.isNotEmpty()) {
                                                    pin = pin.dropLast(1)
                                                } else if (step == 2 && confirmPin.isNotEmpty()) {
                                                    confirmPin = confirmPin.dropLast(1)
                                                }
                                            },
                                            modifier = Modifier.size(60.dp)
                                        ) {
                                            Icon(Icons.Default.Backspace, null)
                                        }
                                    }
                                    else -> {
                                        FilledTonalButton(
                                            onClick = {
                                                error = null
                                                if (step == 1 && pin.length < 6) {
                                                    pin += char
                                                    if (pin.length == 6) step = 2
                                                } else if (step == 2 && confirmPin.length < 6) {
                                                    confirmPin += char
                                                    if (confirmPin.length == 6) {
                                                        if (pin == confirmPin) {
                                                            onComplete()
                                                        } else {
                                                            error = "PINs do not match"
                                                            confirmPin = ""
                                                        }
                                                    }
                                                }
                                            },
                                            modifier = Modifier.size(60.dp),
                                            shape = CircleShape
                                        ) {
                                            Text(char.toString(), style = MaterialTheme.typography.titleLarge)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                error?.let {
                    Text(
                        text = it,
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.labelSmall
                    )
                }
            }
        },
        confirmButton = {},
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}

@Composable
fun TOTPSetupDialog(
    viewModel: SettingsViewModel,
    onDismiss: () -> Unit,
    onComplete: () -> Unit
) {
    val uiState by viewModel.uiState.collectAsState()
    var verificationCode by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        viewModel.generateTOTPSecret()
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Set Up 2FA") },
        text = {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                if (uiState.totpSecret != null) {
                    Text(
                        text = "Scan this code with your authenticator app",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    // QR Code placeholder
                    Box(
                        modifier = Modifier
                            .size(180.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .background(MaterialTheme.colorScheme.surfaceVariant),
                        contentAlignment = Alignment.Center
                    ) {
                        Text("QR Code")
                    }

                    Text(
                        text = "Or enter manually:",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    Text(
                        text = uiState.totpSecret ?: "",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Medium
                    )

                    HorizontalDivider()

                    OutlinedTextField(
                        value = verificationCode,
                        onValueChange = { if (it.length <= 6) verificationCode = it },
                        label = { Text("Verification Code") },
                        singleLine = true
                    )

                    uiState.totpError?.let {
                        Text(
                            text = it,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.labelSmall
                        )
                    }
                } else {
                    CircularProgressIndicator()
                }
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    viewModel.verifyTOTP(verificationCode) { success ->
                        if (success) onComplete()
                    }
                },
                enabled = verificationCode.length == 6
            ) {
                Text("Verify & Enable")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel")
            }
        }
    )
}
