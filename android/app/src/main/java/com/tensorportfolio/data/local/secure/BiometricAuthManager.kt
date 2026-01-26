package com.tensorportfolio.data.local.secure

import android.content.Context
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import kotlin.coroutines.resume
import kotlin.coroutines.suspendCoroutine

/**
 * Manages biometric authentication for the app.
 * Supports fingerprint and face recognition based on device capabilities.
 */
class BiometricAuthManager(private val context: Context) {

    private val biometricManager = BiometricManager.from(context)

    /**
     * Sealed class for biometric authentication results.
     */
    sealed class BiometricResult {
        object Success : BiometricResult()
        object UserCancelled : BiometricResult()
        object UserFallback : BiometricResult()
        data class Error(val message: String) : BiometricResult()
    }

    /**
     * Property to check if biometric authentication is available on this device.
     */
    val isBiometricAvailable: Boolean
        get() = when (biometricManager.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)) {
            BiometricManager.BIOMETRIC_SUCCESS -> true
            else -> false
        }

    /**
     * Check if biometric authentication is available on this device.
     */
    fun isBiometricAvailableCheck(): Boolean {
        return when (biometricManager.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)) {
            BiometricManager.BIOMETRIC_SUCCESS -> true
            else -> false
        }
    }

    /**
     * Check the current biometric status.
     */
    fun getBiometricStatus(): BiometricStatus {
        return when (biometricManager.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG)) {
            BiometricManager.BIOMETRIC_SUCCESS -> BiometricStatus.AVAILABLE
            BiometricManager.BIOMETRIC_ERROR_NO_HARDWARE -> BiometricStatus.NO_HARDWARE
            BiometricManager.BIOMETRIC_ERROR_HW_UNAVAILABLE -> BiometricStatus.HARDWARE_UNAVAILABLE
            BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED -> BiometricStatus.NOT_ENROLLED
            BiometricManager.BIOMETRIC_ERROR_SECURITY_UPDATE_REQUIRED -> BiometricStatus.SECURITY_UPDATE_REQUIRED
            else -> BiometricStatus.UNKNOWN
        }
    }

    /**
     * Show biometric prompt for authentication.
     *
     * @param activity The FragmentActivity to show the prompt on
     * @param title The title to display on the prompt
     * @param subtitle Optional subtitle
     * @param negativeButtonText Text for the negative button (e.g., "Use PIN")
     * @param onSuccess Callback when authentication succeeds
     * @param onError Callback when authentication fails or is cancelled
     */
    fun authenticate(
        activity: FragmentActivity,
        title: String = "Authenticate",
        subtitle: String? = null,
        negativeButtonText: String = "Cancel",
        onSuccess: () -> Unit,
        onError: (BiometricError) -> Unit
    ) {
        val executor = ContextCompat.getMainExecutor(context)

        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                super.onAuthenticationSucceeded(result)
                onSuccess()
            }

            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                super.onAuthenticationError(errorCode, errString)
                val error = when (errorCode) {
                    BiometricPrompt.ERROR_CANCELED,
                    BiometricPrompt.ERROR_USER_CANCELED -> BiometricError.CANCELLED
                    BiometricPrompt.ERROR_NEGATIVE_BUTTON -> BiometricError.NEGATIVE_BUTTON
                    BiometricPrompt.ERROR_LOCKOUT -> BiometricError.LOCKOUT
                    BiometricPrompt.ERROR_LOCKOUT_PERMANENT -> BiometricError.LOCKOUT_PERMANENT
                    BiometricPrompt.ERROR_NO_BIOMETRICS -> BiometricError.NO_BIOMETRICS
                    BiometricPrompt.ERROR_NO_DEVICE_CREDENTIAL -> BiometricError.NO_DEVICE_CREDENTIAL
                    else -> BiometricError.UNKNOWN
                }
                onError(error)
            }

            override fun onAuthenticationFailed() {
                super.onAuthenticationFailed()
                // This is called when biometric is valid but not recognized
                // The prompt will stay open for retry
            }
        }

        val biometricPrompt = BiometricPrompt(activity, executor, callback)

        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle(title)
            .apply { subtitle?.let { setSubtitle(it) } }
            .setNegativeButtonText(negativeButtonText)
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
            .build()

        biometricPrompt.authenticate(promptInfo)
    }

    /**
     * Show biometric prompt and return result via callback.
     * This is an alternative signature for Compose usage.
     */
    fun authenticateWithCallback(
        activity: FragmentActivity,
        title: String = "Authenticate",
        subtitle: String? = null,
        negativeButtonText: String = "Cancel",
        onResult: (BiometricResult) -> Unit
    ) {
        authenticate(
            activity = activity,
            title = title,
            subtitle = subtitle,
            negativeButtonText = negativeButtonText,
            onSuccess = { onResult(BiometricResult.Success) },
            onError = { error ->
                when (error) {
                    BiometricError.CANCELLED -> onResult(BiometricResult.UserCancelled)
                    BiometricError.NEGATIVE_BUTTON -> onResult(BiometricResult.UserFallback)
                    else -> onResult(BiometricResult.Error(error.name))
                }
            }
        )
    }

    /**
     * Suspend function for biometric authentication that returns BiometricResult.
     * This is the primary method to use in Compose UI with coroutines.
     */
    suspend fun authenticate(
        activity: FragmentActivity,
        title: String = "Authenticate",
        subtitle: String? = null,
        negativeButtonText: String = "Cancel"
    ): BiometricResult = suspendCoroutine { continuation ->
        val executor = ContextCompat.getMainExecutor(context)

        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                super.onAuthenticationSucceeded(result)
                continuation.resume(BiometricResult.Success)
            }

            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                super.onAuthenticationError(errorCode, errString)
                val result = when (errorCode) {
                    BiometricPrompt.ERROR_CANCELED,
                    BiometricPrompt.ERROR_USER_CANCELED -> BiometricResult.UserCancelled
                    BiometricPrompt.ERROR_NEGATIVE_BUTTON -> BiometricResult.UserFallback
                    BiometricPrompt.ERROR_LOCKOUT,
                    BiometricPrompt.ERROR_LOCKOUT_PERMANENT -> BiometricResult.Error("Too many attempts. Please try again later.")
                    BiometricPrompt.ERROR_NO_BIOMETRICS -> BiometricResult.Error("No biometrics enrolled")
                    BiometricPrompt.ERROR_NO_DEVICE_CREDENTIAL -> BiometricResult.Error("No device credential available")
                    else -> BiometricResult.Error(errString.toString())
                }
                continuation.resume(result)
            }

            override fun onAuthenticationFailed() {
                super.onAuthenticationFailed()
                // This is called when biometric is valid but not recognized
                // The prompt will stay open for retry - don't resume here
            }
        }

        val biometricPrompt = BiometricPrompt(activity, executor, callback)

        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle(title)
            .apply { subtitle?.let { setSubtitle(it) } }
            .setNegativeButtonText(negativeButtonText)
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG)
            .build()

        biometricPrompt.authenticate(promptInfo)
    }

    /**
     * Show biometric prompt with device credential fallback.
     * Allows PIN/pattern/password as fallback if biometric fails.
     */
    fun authenticateWithDeviceCredential(
        activity: FragmentActivity,
        title: String = "Authenticate",
        subtitle: String? = null,
        onSuccess: () -> Unit,
        onError: (BiometricError) -> Unit
    ) {
        val executor = ContextCompat.getMainExecutor(context)

        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                super.onAuthenticationSucceeded(result)
                onSuccess()
            }

            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) {
                super.onAuthenticationError(errorCode, errString)
                val error = when (errorCode) {
                    BiometricPrompt.ERROR_CANCELED,
                    BiometricPrompt.ERROR_USER_CANCELED -> BiometricError.CANCELLED
                    BiometricPrompt.ERROR_LOCKOUT -> BiometricError.LOCKOUT
                    BiometricPrompt.ERROR_LOCKOUT_PERMANENT -> BiometricError.LOCKOUT_PERMANENT
                    else -> BiometricError.UNKNOWN
                }
                onError(error)
            }

            override fun onAuthenticationFailed() {
                super.onAuthenticationFailed()
            }
        }

        val biometricPrompt = BiometricPrompt(activity, executor, callback)

        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle(title)
            .apply { subtitle?.let { setSubtitle(it) } }
            .setAllowedAuthenticators(
                BiometricManager.Authenticators.BIOMETRIC_STRONG or
                BiometricManager.Authenticators.DEVICE_CREDENTIAL
            )
            .build()

        biometricPrompt.authenticate(promptInfo)
    }
}

/**
 * Biometric availability status.
 */
enum class BiometricStatus {
    AVAILABLE,
    NO_HARDWARE,
    HARDWARE_UNAVAILABLE,
    NOT_ENROLLED,
    SECURITY_UPDATE_REQUIRED,
    UNKNOWN
}

/**
 * Biometric authentication errors.
 */
enum class BiometricError {
    CANCELLED,
    NEGATIVE_BUTTON,
    LOCKOUT,
    LOCKOUT_PERMANENT,
    NO_BIOMETRICS,
    NO_DEVICE_CREDENTIAL,
    UNKNOWN
}
