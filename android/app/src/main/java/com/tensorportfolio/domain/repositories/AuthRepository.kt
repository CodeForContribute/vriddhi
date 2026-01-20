package com.tensorportfolio.domain.repositories

import com.tensorportfolio.domain.entities.*

interface AuthRepository {
    suspend fun login(email: String, password: String): Result<AuthToken>
    suspend fun register(email: String, password: String, fullName: String, phone: String?): Result<RegisterResponse>
    suspend fun refreshToken(): Result<AuthToken>
    suspend fun getCurrentUser(): Result<User>
    suspend fun getKycStatus(): Result<KycStatus>
    suspend fun setup2FA(): Result<TwoFactorSetup>
    suspend fun verify2FA(code: String): Result<TwoFactorVerify>
    suspend fun logout()
    fun isAuthenticated(): Boolean
    fun getAccessToken(): String?
}
