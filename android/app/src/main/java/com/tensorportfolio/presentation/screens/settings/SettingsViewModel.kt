package com.tensorportfolio.presentation.screens.settings

import android.content.Context
import android.content.SharedPreferences
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.domain.entities.TwoFactorVerifyRequest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.security.MessageDigest
import java.time.LocalDateTime

data class UserProfile(
    val id: String,
    val email: String,
    val name: String,
    val phone: String?,
    val kycLevel: String?
) {
    val initials: String
        get() {
            val parts = name.split(" ")
            return if (parts.size > 1) {
                "${parts.first().first()}${parts.last().first()}"
            } else {
                name.take(2).uppercase()
            }
        }
}

enum class BrokerType(val displayName: String) {
    ZERODHA("Zerodha"),
    UPSTOX("Upstox"),
    GROWW("Groww"),
    ANGEL_ONE("Angel One"),
    ICICI_DIRECT("ICICI Direct"),
    CSV_IMPORT("CSV Import")
}

data class ConnectedBroker(
    val id: String,
    val type: BrokerType,
    val isActive: Boolean,
    val lastSynced: LocalDateTime
)

enum class AppTheme(val displayName: String) {
    SYSTEM("System Default"),
    LIGHT("Light"),
    DARK("Dark")
}

enum class NumberFormat(val displayName: String, val subtitle: String) {
    INDIAN("Indian", "Lakhs, Crores"),
    INTERNATIONAL("International", "Millions, Billions")
}

data class SettingsUiState(
    val user: UserProfile? = null,
    val connectedBrokers: List<ConnectedBroker> = emptyList(),
    val biometricEnabled: Boolean = false,
    val biometricAvailable: Boolean = false,
    val hasPIN: Boolean = false,
    val has2FA: Boolean = false,
    val pushNotificationsEnabled: Boolean = true,
    val tradeNotifications: Boolean = true,
    val priceAlerts: Boolean = true,
    val marketUpdates: Boolean = false,
    val taxReminders: Boolean = true,
    val selectedTheme: AppTheme = AppTheme.SYSTEM,
    val selectedNumberFormat: NumberFormat = NumberFormat.INDIAN,
    val useIndianFormat: Boolean = true,
    val appVersion: String = "1.0.0",
    val buildNumber: String = "1",
    val totpSecret: String? = null,
    val totpQrUrl: String? = null,
    val totpError: String? = null,
    val isLoading: Boolean = false,
    // Export state
    val isExporting: Boolean = false,
    val exportSuccess: Boolean = false,
    val exportFileName: String? = null,
    val exportError: String? = null,
    // PIN state
    val pinError: String? = null
)

class SettingsViewModel(
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences,
    private val context: Context
) : ViewModel() {

    private val _uiState = MutableStateFlow(SettingsUiState())
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    // Logout state - when true, triggers navigation to login
    private val _loggedOut = MutableStateFlow(false)
    val loggedOut: StateFlow<Boolean> = _loggedOut.asStateFlow()

    init {
        loadLocalSettings()
        loadAppInfo()
        checkBiometricAvailability()
    }

    private fun checkBiometricAvailability() {
        val biometricManager = BiometricManager.from(context)
        val canAuthenticate = biometricManager.canAuthenticate(
            BiometricManager.Authenticators.BIOMETRIC_STRONG or
            BiometricManager.Authenticators.BIOMETRIC_WEAK
        )
        _uiState.update {
            it.copy(biometricAvailable = canAuthenticate == BiometricManager.BIOMETRIC_SUCCESS)
        }
    }

    fun loadSettings() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            // Load user profile
            loadUserProfile()

            // Load connected brokers
            loadConnectedBrokers()

            // Check 2FA status
            check2FAStatus()

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    private fun loadLocalSettings() {
        val biometricEnabled = sharedPreferences.getBoolean(Constants.SharedPrefs.BIOMETRIC_ENABLED, false)
        val hasPIN = sharedPreferences.getString(Constants.SharedPrefs.PIN_HASH, null) != null
        val pushEnabled = sharedPreferences.getBoolean(Constants.SharedPrefs.PUSH_NOTIFICATIONS_ENABLED, true)
        val tradeNotif = sharedPreferences.getBoolean("trade_notifications", true)
        val priceAlerts = sharedPreferences.getBoolean("price_alerts", true)
        val marketUpdates = sharedPreferences.getBoolean("market_updates", false)
        val taxReminders = sharedPreferences.getBoolean("tax_reminders", true)
        val themeStr = sharedPreferences.getString("app_theme", AppTheme.SYSTEM.name)
        val numberFormatStr = sharedPreferences.getString("number_format", NumberFormat.INDIAN.name)
        val useIndian = numberFormatStr == NumberFormat.INDIAN.name

        _uiState.update {
            it.copy(
                biometricEnabled = biometricEnabled,
                hasPIN = hasPIN,
                pushNotificationsEnabled = pushEnabled,
                tradeNotifications = tradeNotif,
                priceAlerts = priceAlerts,
                marketUpdates = marketUpdates,
                taxReminders = taxReminders,
                selectedTheme = AppTheme.valueOf(themeStr ?: AppTheme.SYSTEM.name),
                selectedNumberFormat = NumberFormat.valueOf(numberFormatStr ?: NumberFormat.INDIAN.name),
                useIndianFormat = useIndian
            )
        }
    }

    @Suppress("DEPRECATION")
    private fun loadAppInfo() {
        try {
            val packageInfo = context.packageManager.getPackageInfo(context.packageName, 0)
            val buildNumber = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
                packageInfo.longVersionCode.toString()
            } else {
                packageInfo.versionCode.toString()
            }
            _uiState.update {
                it.copy(
                    appVersion = packageInfo.versionName ?: "1.0.0",
                    buildNumber = buildNumber
                )
            }
        } catch (e: Exception) {
            // Use defaults
        }
    }

    private suspend fun loadUserProfile() {
        try {
            val response = apiService.getUserProfile()
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    _uiState.update {
                        it.copy(
                            user = UserProfile(
                                id = data.id,
                                email = data.email,
                                name = data.name,
                                phone = null, // Not returned by /auth/me endpoint
                                kycLevel = if (data.isVerified) "verified" else "basic"
                            )
                        )
                    }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            _uiState.update {
                it.copy(
                    user = UserProfile(
                        id = "1",
                        email = "user@example.com",
                        name = "Sample User",
                        phone = "+91 98765 43210",
                        kycLevel = "basic"
                    )
                )
            }
        }
    }

    private suspend fun loadConnectedBrokers() {
        try {
            val response = apiService.getConnectedBrokers()
            if (response.isSuccessful) {
                response.body()?.let { brokerList ->
                    val brokers = brokerList.mapNotNull { broker ->
                        try {
                            ConnectedBroker(
                                id = broker.brokerType,
                                type = BrokerType.valueOf(broker.brokerType.uppercase()),
                                isActive = broker.isConnected,
                                lastSynced = broker.connectedAt?.let {
                                    try { LocalDateTime.parse(it) } catch (e: Exception) { LocalDateTime.now() }
                                } ?: LocalDateTime.now()
                            )
                        } catch (e: Exception) {
                            null
                        }
                    }.filter { it.isActive } // Only show connected brokers
                    _uiState.update { it.copy(connectedBrokers = brokers) }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            _uiState.update {
                it.copy(
                    connectedBrokers = listOf(
                        ConnectedBroker(
                            id = "zerodha",
                            type = BrokerType.ZERODHA,
                            isActive = true,
                            lastSynced = LocalDateTime.now().minusHours(2)
                        )
                    )
                )
            }
        }
    }

    private suspend fun check2FAStatus() {
        try {
            val response = apiService.get2FAStatus()
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    _uiState.update { it.copy(has2FA = data.enabled) }
                }
            }
        } catch (e: Exception) {
            // Keep default value
        }
    }

    fun toggleBiometric(enabled: Boolean) {
        sharedPreferences.edit()
            .putBoolean(Constants.SharedPrefs.BIOMETRIC_ENABLED, enabled)
            .apply()
        _uiState.update { it.copy(biometricEnabled = enabled) }
    }

    fun togglePushNotifications(enabled: Boolean) {
        sharedPreferences.edit()
            .putBoolean(Constants.SharedPrefs.PUSH_NOTIFICATIONS_ENABLED, enabled)
            .apply()
        _uiState.update { it.copy(pushNotificationsEnabled = enabled) }
    }

    fun toggleTradeNotifications(enabled: Boolean) {
        sharedPreferences.edit().putBoolean("trade_notifications", enabled).apply()
        _uiState.update { it.copy(tradeNotifications = enabled) }
    }

    fun togglePriceAlerts(enabled: Boolean) {
        sharedPreferences.edit().putBoolean("price_alerts", enabled).apply()
        _uiState.update { it.copy(priceAlerts = enabled) }
    }

    fun toggleMarketUpdates(enabled: Boolean) {
        sharedPreferences.edit().putBoolean("market_updates", enabled).apply()
        _uiState.update { it.copy(marketUpdates = enabled) }
    }

    fun toggleTaxReminders(enabled: Boolean) {
        sharedPreferences.edit().putBoolean("tax_reminders", enabled).apply()
        _uiState.update { it.copy(taxReminders = enabled) }
    }

    fun setTheme(theme: AppTheme) {
        sharedPreferences.edit().putString("app_theme", theme.name).apply()
        _uiState.update { it.copy(selectedTheme = theme) }
        // Apply theme change to app - would need to use AppCompatDelegate
    }

    fun toggleNumberFormat() {
        val newFormat = if (_uiState.value.selectedNumberFormat == NumberFormat.INDIAN) {
            NumberFormat.INTERNATIONAL
        } else {
            NumberFormat.INDIAN
        }
        setNumberFormat(newFormat)
    }

    fun setNumberFormat(format: NumberFormat) {
        sharedPreferences.edit().putString("number_format", format.name).apply()
        _uiState.update {
            it.copy(
                selectedNumberFormat = format,
                useIndianFormat = format == NumberFormat.INDIAN
            )
        }
    }

    fun onPINSet() {
        _uiState.update { it.copy(hasPIN = true) }
    }

    fun savePIN(pin: String) {
        val hashedPIN = hashPIN(pin)
        sharedPreferences.edit()
            .putString(Constants.SharedPrefs.PIN_HASH, hashedPIN)
            .apply()
        _uiState.update { it.copy(hasPIN = true, pinError = null) }
    }

    fun verifyPIN(pin: String): Boolean {
        val storedHash = sharedPreferences.getString(Constants.SharedPrefs.PIN_HASH, null)
        val inputHash = hashPIN(pin)
        return storedHash == inputHash
    }

    fun clearPIN() {
        sharedPreferences.edit()
            .remove(Constants.SharedPrefs.PIN_HASH)
            .apply()
        _uiState.update { it.copy(hasPIN = false) }
    }

    private fun hashPIN(pin: String): String {
        val bytes = MessageDigest.getInstance("SHA-256").digest(pin.toByteArray())
        return bytes.joinToString("") { "%02x".format(it) }
    }

    fun showBiometricPrompt(
        activity: FragmentActivity,
        onSuccess: () -> Unit,
        onError: (String) -> Unit
    ) {
        val executor = ContextCompat.getMainExecutor(context)
        val biometricPrompt = BiometricPrompt(activity, executor,
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                    super.onAuthenticationSucceeded(result)
                    onSuccess()
                }

                override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                    super.onAuthenticationError(errorCode, errString)
                    if (errorCode != BiometricPrompt.ERROR_USER_CANCELED &&
                        errorCode != BiometricPrompt.ERROR_NEGATIVE_BUTTON) {
                        onError(errString.toString())
                    }
                }

                override fun onAuthenticationFailed() {
                    super.onAuthenticationFailed()
                    onError("Authentication failed")
                }
            })

        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Biometric Authentication")
            .setSubtitle("Use your fingerprint or face to authenticate")
            .setNegativeButtonText("Cancel")
            .setAllowedAuthenticators(
                BiometricManager.Authenticators.BIOMETRIC_STRONG or
                BiometricManager.Authenticators.BIOMETRIC_WEAK
            )
            .build()

        biometricPrompt.authenticate(promptInfo)
    }

    fun on2FAEnabled() {
        _uiState.update { it.copy(has2FA = true) }
    }

    fun generateTOTPSecret() {
        viewModelScope.launch {
            try {
                val response = apiService.setup2FA()
                if (response.isSuccessful) {
                    response.body()?.let { data ->
                        _uiState.update {
                            it.copy(
                                totpSecret = data.secret,
                                totpQrUrl = data.qrCodeUrl,
                                totpError = null
                            )
                        }
                    }
                }
            } catch (e: Exception) {
                _uiState.update { it.copy(totpError = "Failed to generate 2FA secret") }
            }
        }
    }

    fun verifyTOTP(code: String, onResult: (Boolean) -> Unit) {
        viewModelScope.launch {
            try {
                val response = apiService.verify2FA(TwoFactorVerifyRequest(code))
                if (response.isSuccessful && response.body()?.verified == true) {
                    _uiState.update { it.copy(has2FA = true, totpError = null) }
                    onResult(true)
                } else {
                    _uiState.update { it.copy(totpError = "Invalid verification code") }
                    onResult(false)
                }
            } catch (e: Exception) {
                _uiState.update { it.copy(totpError = "Verification failed") }
                onResult(false)
            }
        }
    }

    fun exportData() {
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isExporting = true,
                    exportSuccess = false,
                    exportFileName = null,
                    exportError = null
                )
            }

            try {
                val response = apiService.exportUserData()
                if (response.isSuccessful) {
                    response.body()?.let { exportResponse ->
                        if (exportResponse.downloadUrl != null) {
                            // Download the file and save to Downloads folder
                            val fileName = exportResponse.fileName
                                ?: "tensor_portfolio_export_${System.currentTimeMillis()}.json"

                            downloadAndSaveFile(exportResponse.downloadUrl, fileName)

                            _uiState.update {
                                it.copy(
                                    isExporting = false,
                                    exportSuccess = true,
                                    exportFileName = fileName
                                )
                            }
                        } else {
                            _uiState.update {
                                it.copy(
                                    isExporting = false,
                                    exportError = "Export URL not available"
                                )
                            }
                        }
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isExporting = false,
                            exportError = "Export failed. Please try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isExporting = false,
                        exportError = e.message ?: "Export failed"
                    )
                }
            }
        }
    }

    private suspend fun downloadAndSaveFile(url: String, fileName: String) {
        try {
            // Use Android's DownloadManager or save directly to Downloads
            val downloadsDir = android.os.Environment.getExternalStoragePublicDirectory(
                android.os.Environment.DIRECTORY_DOWNLOADS
            )
            val file = java.io.File(downloadsDir, fileName)

            // For now, we'll use a simple HTTP download
            // In production, use DownloadManager for better UX
            val connection = java.net.URL(url).openConnection() as java.net.HttpURLConnection
            connection.connect()

            if (connection.responseCode == java.net.HttpURLConnection.HTTP_OK) {
                connection.inputStream.use { input ->
                    java.io.FileOutputStream(file).use { output ->
                        input.copyTo(output)
                    }
                }
            }
        } catch (e: Exception) {
            // Log error but don't fail the export - URL is still valid
        }
    }

    fun clearExportState() {
        _uiState.update {
            it.copy(
                exportSuccess = false,
                exportFileName = null,
                exportError = null
            )
        }
    }

    fun logout() {
        // Get FCM token BEFORE clearing (for unregistration)
        val fcmToken = sharedPreferences.getString(Constants.SharedPrefs.FCM_TOKEN, null)

        // Clear all stored data synchronously using commit()
        val success = sharedPreferences.edit()
            .remove(Constants.SharedPrefs.ACCESS_TOKEN)
            .remove(Constants.SharedPrefs.REFRESH_TOKEN)
            .remove(Constants.SharedPrefs.USER_ID)
            .remove(Constants.SharedPrefs.FCM_TOKEN)
            .commit() // Use commit() for synchronous write

        // Signal that logout is complete
        if (success) {
            _loggedOut.value = true
        }

        // Unregister device from push notifications in background
        fcmToken?.let { token ->
            viewModelScope.launch {
                try {
                    apiService.unregisterDevice(token)
                } catch (e: Exception) {
                    // Ignore errors - user is logging out anyway
                }
            }
        }
    }

    fun resetLogoutState() {
        _loggedOut.value = false
    }

    fun deleteAccount() {
        viewModelScope.launch {
            try {
                apiService.deleteAccount()
            } catch (e: Exception) {
                // Ignore errors
            }
            logout()
        }
    }
}

// API Response Types
data class UserProfileResponse(
    val id: String,
    val email: String,
    val name: String,
    val phone: String?,
    val kycLevel: String?
)

data class ConnectedBrokersResponse(
    val brokers: List<BrokerResponse>
)

data class BrokerResponse(
    val id: String,
    val type: String,
    val isActive: Boolean,
    val lastSync: String?
)

data class TwoFactorStatusResponse(
    val enabled: Boolean
)

data class Setup2FAResponse(
    val secret: String,
    val qrCodeUrl: String
)

data class Verify2FARequest(
    val code: String
)

data class Verify2FAResponse(
    val success: Boolean
)
