package com.tensorportfolio.data.local.secure

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.tensorportfolio.core.utils.Constants

/**
 * Secure storage wrapper using EncryptedSharedPreferences.
 * All sensitive data (tokens, PINs, etc.) should be stored here.
 */
class SecureStorage(context: Context) {

    private val masterKey = MasterKey.Builder(context)
        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
        .build()

    private val securePrefs: SharedPreferences = EncryptedSharedPreferences.create(
        context,
        SECURE_PREFS_NAME,
        masterKey,
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    companion object {
        private const val SECURE_PREFS_NAME = "tensor_secure_prefs"
    }

    // Access Token
    fun getAccessToken(): String? {
        return securePrefs.getString(Constants.SecureStorage.ACCESS_TOKEN, null)
    }

    fun setAccessToken(token: String?) {
        securePrefs.edit().apply {
            if (token != null) {
                putString(Constants.SecureStorage.ACCESS_TOKEN, token)
            } else {
                remove(Constants.SecureStorage.ACCESS_TOKEN)
            }
        }.apply()
    }

    // Refresh Token
    fun getRefreshToken(): String? {
        return securePrefs.getString(Constants.SecureStorage.REFRESH_TOKEN, null)
    }

    fun setRefreshToken(token: String?) {
        securePrefs.edit().apply {
            if (token != null) {
                putString(Constants.SecureStorage.REFRESH_TOKEN, token)
            } else {
                remove(Constants.SecureStorage.REFRESH_TOKEN)
            }
        }.apply()
    }

    // User PIN
    fun getUserPin(): String? {
        return securePrefs.getString(Constants.SecureStorage.USER_PIN, null)
    }

    fun setUserPin(pin: String?) {
        securePrefs.edit().apply {
            if (pin != null) {
                putString(Constants.SecureStorage.USER_PIN, pin)
            } else {
                remove(Constants.SecureStorage.USER_PIN)
            }
        }.apply()
    }

    // PIN Salt
    fun getPinSalt(): String? {
        return securePrefs.getString(Constants.SecureStorage.PIN_SALT, null)
    }

    fun setPinSalt(salt: String?) {
        securePrefs.edit().apply {
            if (salt != null) {
                putString(Constants.SecureStorage.PIN_SALT, salt)
            } else {
                remove(Constants.SecureStorage.PIN_SALT)
            }
        }.apply()
    }

    // Biometric Enabled
    fun isBiometricEnabled(): Boolean {
        return securePrefs.getBoolean(Constants.SecureStorage.BIOMETRIC_ENABLED, false)
    }

    fun setBiometricEnabled(enabled: Boolean) {
        securePrefs.edit().putBoolean(Constants.SecureStorage.BIOMETRIC_ENABLED, enabled).apply()
    }

    // TOTP Secret
    fun getTotpSecret(): String? {
        return securePrefs.getString(Constants.SecureStorage.TOTP_SECRET, null)
    }

    fun setTotpSecret(secret: String?) {
        securePrefs.edit().apply {
            if (secret != null) {
                putString(Constants.SecureStorage.TOTP_SECRET, secret)
            } else {
                remove(Constants.SecureStorage.TOTP_SECRET)
            }
        }.apply()
    }

    // Clear all secure data (useful on logout)
    fun clearAll() {
        securePrefs.edit().clear().apply()
    }

    // Check if user has set up authentication
    fun hasAuthSetup(): Boolean {
        return getAccessToken() != null
    }

    // Check if user has PIN set
    fun hasPinSetup(): Boolean {
        return getUserPin() != null
    }

    /**
     * Check if user has a PIN.
     */
    fun hasPIN(): Boolean {
        return getUserPin() != null
    }

    /**
     * Store a PIN with salt-based hashing.
     */
    fun storePIN(pin: String) {
        val salt = java.util.UUID.randomUUID().toString()
        val hashedPin = hashPin(pin, salt)
        setUserPin(hashedPin)
        setPinSalt(salt)
    }

    /**
     * Verify a PIN against stored hash.
     */
    fun verifyPIN(pin: String): Boolean {
        val storedHash = getUserPin() ?: return false
        val salt = getPinSalt() ?: return false
        val hashedInput = hashPin(pin, salt)
        return storedHash == hashedInput
    }

    /**
     * Clear the stored PIN.
     */
    fun clearPIN() {
        setUserPin(null)
        setPinSalt(null)
    }

    private fun hashPin(pin: String, salt: String): String {
        val combined = "$salt$pin"
        val digest = java.security.MessageDigest.getInstance("SHA-256")
        val hash = digest.digest(combined.toByteArray())
        return hash.joinToString("") { "%02x".format(it) }
    }
}
