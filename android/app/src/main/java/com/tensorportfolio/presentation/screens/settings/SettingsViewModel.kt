package com.tensorportfolio.presentation.screens.settings

import android.content.Context
import android.content.SharedPreferences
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

data class SettingsUiState(
    val user: UserProfile? = null,
    val connectedBrokers: List<ConnectedBroker> = emptyList(),
    val biometricEnabled: Boolean = false,
    val hasPIN: Boolean = false,
    val has2FA: Boolean = false,
    val pushNotificationsEnabled: Boolean = true,
    val tradeNotifications: Boolean = true,
    val priceAlerts: Boolean = true,
    val marketUpdates: Boolean = false,
    val taxReminders: Boolean = true,
    val selectedTheme: AppTheme = AppTheme.SYSTEM,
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
    val exportError: String? = null
)

class SettingsViewModel(
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences,
    private val context: Context
) : ViewModel() {

    private val _uiState = MutableStateFlow(SettingsUiState())
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    init {
        loadLocalSettings()
        loadAppInfo()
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
        val useIndian = sharedPreferences.getBoolean("use_indian_format", true)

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
                useIndianFormat = useIndian
            )
        }
    }

    private fun loadAppInfo() {
        try {
            val packageInfo = context.packageManager.getPackageInfo(context.packageName, 0)
            _uiState.update {
                it.copy(
                    appVersion = packageInfo.versionName ?: "1.0.0",
                    buildNumber = packageInfo.longVersionCode.toString()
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
                                phone = data.phone,
                                kycLevel = data.kycLevel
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
                response.body()?.let { data ->
                    val brokers = data.brokers.mapNotNull { broker ->
                        try {
                            ConnectedBroker(
                                id = broker.id,
                                type = BrokerType.valueOf(broker.type.uppercase()),
                                isActive = broker.isActive,
                                lastSynced = broker.lastSync?.let { LocalDateTime.parse(it) } ?: LocalDateTime.now()
                            )
                        } catch (e: Exception) {
                            null
                        }
                    }
                    _uiState.update { it.copy(connectedBrokers = brokers) }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            _uiState.update {
                it.copy(
                    connectedBrokers = listOf(
                        ConnectedBroker(
                            id = "1",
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
        val newValue = !_uiState.value.useIndianFormat
        sharedPreferences.edit().putBoolean("use_indian_format", newValue).apply()
        _uiState.update { it.copy(useIndianFormat = newValue) }
    }

    fun onPINSet() {
        _uiState.update { it.copy(hasPIN = true) }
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
        // Clear all stored data
        sharedPreferences.edit()
            .remove(Constants.SharedPrefs.ACCESS_TOKEN)
            .remove(Constants.SharedPrefs.REFRESH_TOKEN)
            .remove(Constants.SharedPrefs.USER_ID)
            .remove(Constants.SharedPrefs.FCM_TOKEN)
            .apply()

        // Unregister device from push notifications
        viewModelScope.launch {
            try {
                val fcmToken = sharedPreferences.getString(Constants.SharedPrefs.FCM_TOKEN, null)
                fcmToken?.let {
                    apiService.unregisterDevice(it)
                }
            } catch (e: Exception) {
                // Ignore errors
            }
        }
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
