package com.tensorportfolio.data.repositories

import com.tensorportfolio.data.local.secure.SecureStorage
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.domain.entities.*
import com.tensorportfolio.domain.repositories.AuthRepository

class AuthRepositoryImpl(
    private val apiService: ApiService,
    private val secureStorage: SecureStorage
) : AuthRepository {

    override suspend fun login(email: String, password: String): Result<AuthToken> {
        return try {
            val response = apiService.login(email, password)
            if (response.isSuccessful && response.body() != null) {
                val token = response.body()!!
                // Save tokens securely
                secureStorage.setAccessToken(token.accessToken)
                secureStorage.setRefreshToken(token.refreshToken)
                Result.success(token)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Login failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun register(
        email: String,
        password: String,
        fullName: String,
        phone: String?
    ): Result<RegisterResponse> {
        return try {
            val request = RegisterRequest(
                email = email,
                password = password,
                fullName = fullName,
                phone = phone
            )
            val response = apiService.register(request)
            if (response.isSuccessful && response.body() != null) {
                val registerResponse = response.body()!!
                // Save tokens securely
                secureStorage.setAccessToken(registerResponse.accessToken)
                secureStorage.setRefreshToken(registerResponse.refreshToken)
                Result.success(registerResponse)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Registration failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun refreshToken(): Result<AuthToken> {
        return try {
            val refreshToken = secureStorage.getRefreshToken()
                ?: return Result.failure(Exception("No refresh token available"))

            val request = RefreshTokenRequest(refreshToken = refreshToken)
            val response = apiService.refreshToken(request)

            if (response.isSuccessful && response.body() != null) {
                val token = response.body()!!
                // Update tokens securely
                secureStorage.setAccessToken(token.accessToken)
                secureStorage.setRefreshToken(token.refreshToken)
                Result.success(token)
            } else {
                // Clear tokens on refresh failure
                secureStorage.setAccessToken(null)
                secureStorage.setRefreshToken(null)
                Result.failure(Exception(response.errorBody()?.string() ?: "Token refresh failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getCurrentUser(): Result<User> {
        return try {
            val response = apiService.getCurrentUser()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get user"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun getKycStatus(): Result<KycStatus> {
        return try {
            val response = apiService.getKycStatus()
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to get KYC status"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun setup2FA(): Result<TwoFactorSetup> {
        return try {
            val response = apiService.setup2FA()
            if (response.isSuccessful && response.body() != null) {
                val setup = response.body()!!
                // Store TOTP secret securely
                secureStorage.setTotpSecret(setup.secret)
                Result.success(setup)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to setup 2FA"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun verify2FA(code: String): Result<TwoFactorVerify> {
        return try {
            val request = TwoFactorVerifyRequest(code = code)
            val response = apiService.verify2FA(request)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "2FA verification failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun logout() {
        // Clear all secure storage
        secureStorage.clearAll()
    }

    override fun isAuthenticated(): Boolean {
        return secureStorage.getAccessToken() != null
    }

    override fun getAccessToken(): String? {
        return secureStorage.getAccessToken()
    }
}
