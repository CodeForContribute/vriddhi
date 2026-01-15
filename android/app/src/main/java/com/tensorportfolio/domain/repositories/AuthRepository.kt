package com.tensorportfolio.domain.repositories

import com.tensorportfolio.domain.entities.*

interface AuthRepository {
    suspend fun login(email: String, password: String): Result<AuthToken>
    suspend fun register(email: String, password: String, fullName: String, phone: String?): Result<User>
    suspend fun refreshToken(): Result<AuthToken>
    suspend fun getCurrentUser(): Result<User>
    suspend fun getKycStatus(): Result<KycStatus>
    suspend fun setup2FA(): Result<TwoFactorSetup>
    suspend fun verify2FA(code: String): Result<TwoFactorVerify>
    suspend fun logout()
    fun isAuthenticated(): Boolean
    fun getAccessToken(): String?
}

interface PortfolioRepository {
    suspend fun getPortfolios(): Result<List<Portfolio>>
    suspend fun getPortfolio(portfolioId: String): Result<Portfolio>
    suspend fun createPortfolio(name: String, description: String?, riskTolerance: String): Result<Portfolio>
    suspend fun getHoldings(portfolioId: String): Result<List<Holding>>
    suspend fun getPortfolioSummary(portfolioId: String): Result<PortfolioSummary>
    suspend fun getMarketRegime(): Result<MarketRegimeResponse>
    suspend fun getTaxLots(holdingId: String): Result<List<TaxLot>>
}
