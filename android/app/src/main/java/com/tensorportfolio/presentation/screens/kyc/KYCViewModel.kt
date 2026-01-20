package com.tensorportfolio.presentation.screens.kyc

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.EmailOtpRequest
import com.tensorportfolio.data.network.EmailOtpVerifyRequest
import com.tensorportfolio.data.network.PanVerifyRequest
import com.tensorportfolio.data.network.PhoneOtpRequest
import com.tensorportfolio.data.network.PhoneOtpVerifyRequest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class KYCUiState(
    val currentStep: KYCStep = KYCStep.EMAIL,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val emailVerified: Boolean = false,
    val phoneVerified: Boolean = false,
    val panVerified: Boolean = false
)

class KYCViewModel(
    private val apiService: ApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(KYCUiState())
    val uiState: StateFlow<KYCUiState> = _uiState.asStateFlow()

    fun loadKYCStatus() {
        viewModelScope.launch {
            try {
                val response = apiService.getKycStatus()
                if (response.isSuccessful) {
                    response.body()?.let { status ->
                        val currentStep = when {
                            !status.emailVerified -> KYCStep.EMAIL
                            !status.phoneVerified -> KYCStep.PHONE
                            !status.panVerified -> KYCStep.PAN
                            else -> KYCStep.COMPLETE
                        }

                        _uiState.update {
                            it.copy(
                                currentStep = currentStep,
                                emailVerified = status.emailVerified,
                                phoneVerified = status.phoneVerified,
                                panVerified = status.panVerified
                            )
                        }
                    }
                }
            } catch (e: Exception) {
                // Ignore error on load, will start from email
            }
        }
    }

    fun sendEmailOTP(email: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val response = apiService.sendEmailOtp(EmailOtpRequest(email))
                if (response.isSuccessful) {
                    _uiState.update { it.copy(isLoading = false) }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to send OTP. Please try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun verifyEmailOTP(email: String, otp: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val response = apiService.verifyEmailOtp(EmailOtpVerifyRequest(email, otp))
                if (response.isSuccessful && response.body()?.verified == true) {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            currentStep = KYCStep.PHONE,
                            emailVerified = true
                        )
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Invalid OTP. Please try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun sendPhoneOTP(phone: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val response = apiService.sendPhoneOtp(PhoneOtpRequest("+91$phone"))
                if (response.isSuccessful) {
                    _uiState.update { it.copy(isLoading = false) }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Failed to send OTP. Please try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun verifyPhoneOTP(phone: String, otp: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val response = apiService.verifyPhoneOtp(PhoneOtpVerifyRequest("+91$phone", otp))
                if (response.isSuccessful && response.body()?.verified == true) {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            currentStep = KYCStep.PAN,
                            phoneVerified = true
                        )
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Invalid OTP. Please try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun verifyPAN(pan: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            try {
                val response = apiService.verifyPan(PanVerifyRequest(pan))
                if (response.isSuccessful && response.body()?.isValid == true) {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            currentStep = KYCStep.COMPLETE,
                            panVerified = true
                        )
                    }
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = "Invalid PAN. Please check and try again."
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = e.message ?: "Network error"
                    )
                }
            }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }
}
