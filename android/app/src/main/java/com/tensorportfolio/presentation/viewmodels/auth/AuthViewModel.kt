package com.tensorportfolio.presentation.viewmodels.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.local.secure.BiometricAuthManager
import com.tensorportfolio.data.local.secure.SecureStorage
import com.tensorportfolio.domain.entities.KycStatus
import com.tensorportfolio.domain.entities.TwoFactorSetup
import com.tensorportfolio.domain.entities.User
import com.tensorportfolio.domain.repositories.AuthRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isAuthenticated: Boolean = false,
    val isLoading: Boolean = false,
    val requiresBiometric: Boolean = false,
    val user: User? = null,
    val kycStatus: KycStatus? = null,
    val twoFactorSetup: TwoFactorSetup? = null,
    val errorMessage: String? = null,
    val pinAttempts: Int = 0,
    val isLocked: Boolean = false,
    val lockoutEndTime: Long? = null
)

class AuthViewModel(
    private val authRepository: AuthRepository,
    private val secureStorage: SecureStorage,
    private val biometricAuthManager: BiometricAuthManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    // Form state
    val email = MutableStateFlow("")
    val password = MutableStateFlow("")
    val registerEmail = MutableStateFlow("")
    val registerPassword = MutableStateFlow("")
    val registerConfirmPassword = MutableStateFlow("")
    val registerFullName = MutableStateFlow("")
    val registerPhone = MutableStateFlow("")

    init {
        checkAuthStatus()
    }

    fun checkAuthStatus() {
        viewModelScope.launch {
            if (authRepository.isAuthenticated()) {
                val hasBiometric = secureStorage.isBiometricEnabled()
                val hasPIN = secureStorage.hasPIN()

                _uiState.update {
                    it.copy(
                        isAuthenticated = true,
                        requiresBiometric = hasBiometric || hasPIN
                    )
                }
            } else {
                _uiState.update {
                    it.copy(isAuthenticated = false)
                }
            }
        }
    }

    fun login() {
        viewModelScope.launch {
            if (!validateLoginForm()) return@launch

            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            val result = authRepository.login(email.value, password.value)

            result.fold(
                onSuccess = {
                    fetchUserProfile()
                    _uiState.update {
                        it.copy(
                            isAuthenticated = true,
                            requiresBiometric = false,
                            isLoading = false
                        )
                    }
                    // Clear form
                    email.value = ""
                    password.value = ""
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.message ?: "Login failed"
                        )
                    }
                }
            )
        }
    }

    fun register() {
        viewModelScope.launch {
            if (!validateRegisterForm()) return@launch

            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            val result = authRepository.register(
                email = registerEmail.value,
                password = registerPassword.value,
                fullName = registerFullName.value,
                phone = registerPhone.value.ifEmpty { null }
            )

            result.fold(
                onSuccess = { response ->
                    // Tokens are now stored during registration, no need to login again
                    clearRegisterForm()
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            isAuthenticated = true,
                            errorMessage = null
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.message ?: "Registration failed"
                        )
                    }
                }
            )
        }
    }

    fun logout() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            authRepository.logout()

            _uiState.update {
                AuthUiState() // Reset to initial state
            }
        }
    }

    fun verifyPIN(pin: String): Boolean {
        // Check lockout
        val state = _uiState.value
        if (state.isLocked) {
            val endTime = state.lockoutEndTime
            if (endTime != null && System.currentTimeMillis() < endTime) {
                val remaining = (endTime - System.currentTimeMillis()) / 1000
                _uiState.update {
                    it.copy(errorMessage = "Too many attempts. Try again in $remaining seconds")
                }
                return false
            } else {
                _uiState.update { it.copy(isLocked = false, pinAttempts = 0) }
            }
        }

        val isValid = secureStorage.verifyPIN(pin)

        if (isValid) {
            _uiState.update {
                it.copy(
                    requiresBiometric = false,
                    pinAttempts = 0,
                    errorMessage = null
                )
            }
            return true
        } else {
            val newAttempts = state.pinAttempts + 1

            if (newAttempts >= Constants.App.MAX_PIN_ATTEMPTS) {
                _uiState.update {
                    it.copy(
                        isLocked = true,
                        lockoutEndTime = System.currentTimeMillis() + Constants.App.PIN_LOCKOUT_DURATION_MS,
                        pinAttempts = newAttempts,
                        errorMessage = "Too many failed attempts. Please try again in 30 seconds"
                    )
                }
            } else {
                val remaining = Constants.App.MAX_PIN_ATTEMPTS - newAttempts
                _uiState.update {
                    it.copy(
                        pinAttempts = newAttempts,
                        errorMessage = "Invalid PIN. $remaining attempts remaining"
                    )
                }
            }
            return false
        }
    }

    fun setupPIN(pin: String, confirmPIN: String): Boolean {
        if (pin != confirmPIN) {
            _uiState.update { it.copy(errorMessage = "PINs don't match") }
            return false
        }

        if (pin.length != Constants.App.PIN_LENGTH) {
            _uiState.update { it.copy(errorMessage = "PIN must be ${Constants.App.PIN_LENGTH} digits") }
            return false
        }

        secureStorage.storePIN(pin)
        return true
    }

    fun setup2FA() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            val result = authRepository.setup2FA()

            result.fold(
                onSuccess = { setup ->
                    _uiState.update {
                        it.copy(
                            twoFactorSetup = setup,
                            isLoading = false
                        )
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.message ?: "2FA setup failed"
                        )
                    }
                }
            )
        }
    }

    fun verify2FA(code: String, onSuccess: () -> Unit) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            val result = authRepository.verify2FA(code)

            result.fold(
                onSuccess = { response ->
                    if (response.verified) {
                        _uiState.update { it.copy(isLoading = false) }
                        onSuccess()
                    } else {
                        _uiState.update {
                            it.copy(
                                isLoading = false,
                                errorMessage = response.message
                            )
                        }
                    }
                },
                onFailure = { error ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = error.message ?: "2FA verification failed"
                        )
                    }
                }
            )
        }
    }

    fun fetchUserProfile() {
        viewModelScope.launch {
            val result = authRepository.getCurrentUser()
            result.fold(
                onSuccess = { user ->
                    _uiState.update { it.copy(user = user) }
                },
                onFailure = {
                    // Non-critical: user profile fetch failure is silent
                    // The user can still use the app with cached data
                }
            )
        }
    }

    fun fetchKycStatus() {
        viewModelScope.launch {
            val result = authRepository.getKycStatus()
            result.fold(
                onSuccess = { status ->
                    _uiState.update { it.copy(kycStatus = status) }
                },
                onFailure = {
                    // Non-critical: KYC status fetch failure is silent
                }
            )
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun onBiometricSuccess() {
        _uiState.update { it.copy(requiresBiometric = false) }
    }

    val isBiometricAvailable: Boolean
        get() = biometricAuthManager.isBiometricAvailable

    private fun validateLoginForm(): Boolean {
        // Validate email
        val emailError = com.tensorportfolio.core.utils.ValidationUtils.validateEmail(email.value)
        if (emailError != null) {
            _uiState.update { it.copy(errorMessage = emailError) }
            return false
        }

        // Validate password
        if (password.value.isEmpty()) {
            _uiState.update { it.copy(errorMessage = "Please enter your password") }
            return false
        }

        return true
    }

    private fun validateRegisterForm(): Boolean {
        // Validate name
        if (registerFullName.value.isEmpty()) {
            _uiState.update { it.copy(errorMessage = "Please enter your full name") }
            return false
        }
        if (registerFullName.value.length < 2) {
            _uiState.update { it.copy(errorMessage = "Name must be at least 2 characters") }
            return false
        }

        // Validate email
        val emailError = com.tensorportfolio.core.utils.ValidationUtils.validateEmail(registerEmail.value)
        if (emailError != null) {
            _uiState.update { it.copy(errorMessage = emailError) }
            return false
        }

        // Validate password
        val passwordError = com.tensorportfolio.core.utils.ValidationUtils.validatePassword(registerPassword.value)
        if (passwordError != null) {
            _uiState.update { it.copy(errorMessage = passwordError) }
            return false
        }

        // Confirm password match
        if (registerPassword.value != registerConfirmPassword.value) {
            _uiState.update { it.copy(errorMessage = "Passwords don't match") }
            return false
        }

        return true
    }

    private fun isPasswordStrong(password: String): Boolean {
        val hasUppercase = password.any { it.isUpperCase() }
        val hasLowercase = password.any { it.isLowerCase() }
        val hasDigit = password.any { it.isDigit() }
        val hasSpecial = password.any { !it.isLetterOrDigit() }
        return hasUppercase && hasLowercase && hasDigit && hasSpecial
    }

    private fun clearRegisterForm() {
        registerEmail.value = ""
        registerPassword.value = ""
        registerConfirmPassword.value = ""
        registerFullName.value = ""
        registerPhone.value = ""
    }
}
