package com.tensorportfolio.data.network

import com.tensorportfolio.domain.entities.*
import retrofit2.Response
import retrofit2.http.*

interface ApiService {

    // ==================== Authentication ====================

    @FormUrlEncoded
    @POST("auth/login")
    suspend fun login(
        @Field("username") username: String,
        @Field("password") password: String
    ): Response<AuthToken>

    @POST("auth/register")
    suspend fun register(@Body request: RegisterRequest): Response<RegisterResponse>

    @POST("auth/refresh")
    suspend fun refreshToken(@Body request: RefreshTokenRequest): Response<AuthToken>

    @GET("auth/me")
    suspend fun getCurrentUser(): Response<User>

    @POST("auth/2fa/setup")
    suspend fun setup2FA(): Response<TwoFactorSetup>

    @POST("auth/2fa/verify")
    suspend fun verify2FA(@Body request: TwoFactorVerifyRequest): Response<TwoFactorVerify>

    @DELETE("auth/2fa")
    suspend fun disable2FA(): Response<Unit>

    // ==================== Mobile / KYC ====================

    @POST("mobile/device/register")
    suspend fun registerDevice(@Body request: DeviceRegistrationRequest): Response<DeviceRegistrationResponse>

    @DELETE("mobile/device/{deviceId}")
    suspend fun unregisterDevice(@Path("deviceId") deviceId: String): Response<Unit>

    @POST("mobile/verify/email")
    suspend fun sendEmailOtp(@Body request: EmailOtpRequest): Response<OtpResponse>

    @POST("mobile/verify/email/confirm")
    suspend fun verifyEmailOtp(@Body request: EmailOtpVerifyRequest): Response<OtpVerifyResponse>

    @POST("mobile/verify/phone")
    suspend fun sendPhoneOtp(@Body request: PhoneOtpRequest): Response<PhoneOtpResponse>

    @POST("mobile/verify/phone/confirm")
    suspend fun verifyPhoneOtp(@Body request: PhoneOtpVerifyRequest): Response<OtpVerifyResponse>

    @POST("mobile/verify/pan")
    suspend fun verifyPan(@Body request: PanVerifyRequest): Response<PanVerifyResponse>

    @GET("mobile/kyc/status")
    suspend fun getKycStatus(): Response<KycStatus>

    // ==================== Portfolio ====================

    @GET("portfolio/")
    suspend fun getPortfolios(): Response<List<Portfolio>>

    @POST("portfolio/")
    suspend fun createPortfolio(@Body request: CreatePortfolioRequest): Response<Portfolio>

    @GET("portfolio/{portfolioId}")
    suspend fun getPortfolio(@Path("portfolioId") portfolioId: String): Response<Portfolio>

    @GET("portfolio/{portfolioId}/holdings")
    suspend fun getHoldings(@Path("portfolioId") portfolioId: String): Response<List<Holding>>

    @POST("portfolio/{portfolioId}/holdings/add")
    suspend fun addHolding(
        @Path("portfolioId") portfolioId: String,
        @Body request: AddHoldingRequest
    ): Response<AddHoldingResponse>

    @GET("mobile/portfolio/{portfolioId}/summary")
    suspend fun getPortfolioSummary(@Path("portfolioId") portfolioId: String): Response<PortfolioSummary>

    @PUT("holdings/{holdingId}")
    suspend fun updateHolding(
        @Path("holdingId") holdingId: String,
        @Body request: UpdateHoldingRequest
    ): Response<Holding>

    @DELETE("holdings/{holdingId}")
    suspend fun deleteHolding(@Path("holdingId") holdingId: String): Response<Unit>

    // ==================== Market ====================

    @GET("mobile/market/regime")
    suspend fun getMarketRegime(): Response<MarketRegimeResponse>

    @GET("mobile/market/quote/{symbol}")
    suspend fun getQuote(@Path("symbol") symbol: String): Response<QuoteResponse>

    // ==================== Trade ====================

    @POST("mobile/trade/preview")
    suspend fun previewTrade(@Body request: TradePreviewRequest): Response<TradePreviewResponse>

    @POST("mobile/trade/execute")
    suspend fun executeTrade(@Body request: TradeExecuteRequest): Response<TradeExecuteResponse>

    @GET("mobile/trade/history")
    suspend fun getTradeHistory(
        @Query("portfolio_id") portfolioId: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20
    ): Response<TradeHistoryResponse>

    // ==================== Optimization ====================

    @POST("optimize/")
    suspend fun runOptimization(
        @Query("portfolio_id") portfolioId: String,
        @Query("risk_aversion") riskAversion: Double,
        @Query("tax_awareness") taxAwareness: Boolean
    ): Response<OptimizationResponse>

    @GET("optimize/{jobId}")
    suspend fun getOptimizationStatus(@Path("jobId") jobId: String): Response<OptimizationStatusResponse>

    @GET("optimize/{jobId}/result")
    suspend fun getOptimizationResult(@Path("jobId") jobId: String): Response<OptimizationResultResponse>

    // ==================== Risk ====================

    @GET("risk/metrics/{portfolioId}")
    suspend fun getRiskMetrics(@Path("portfolioId") portfolioId: String): Response<RiskMetricsResponse>

    @GET("risk/factors/{portfolioId}")
    suspend fun getFactorExposures(@Path("portfolioId") portfolioId: String): Response<FactorExposuresResponse>

    // ==================== Tax ====================

    @GET("tax/portfolio/{portfolioId}/lots")
    suspend fun getPortfolioTaxLots(
        @Path("portfolioId") portfolioId: String,
        @Query("include_closed") includeClosed: Boolean = false
    ): Response<List<TaxLot>>

    @GET("holdings/{holdingId}/tax-lots")
    suspend fun getTaxLots(@Path("holdingId") holdingId: String): Response<List<TaxLot>>

    @GET("tax/portfolio/{portfolioId}/harvest")
    suspend fun getHarvestOpportunities(@Path("portfolioId") portfolioId: String): Response<List<HarvestOpportunity>>

    // ==================== Brokers ====================

    @GET("brokers/")
    suspend fun getBrokerConnections(): Response<List<BrokerConnection>>

    @POST("brokers/connect")
    suspend fun initiateBrokerConnect(@Body request: BrokerConnectRequest): Response<BrokerConnectResponse>

    @POST("brokers/callback")
    suspend fun handleBrokerCallback(@Body request: BrokerCallbackRequest): Response<BrokerCallbackResponse>

    @DELETE("brokers/{brokerType}")
    suspend fun disconnectBroker(@Path("brokerType") brokerType: String): Response<Unit>

    @POST("brokers/{brokerType}/sync/{portfolioId}")
    suspend fun syncBrokerHoldings(
        @Path("brokerType") brokerType: String,
        @Path("portfolioId") portfolioId: String
    ): Response<SyncResponse>

    @POST("brokers/{brokerType}/connect")
    suspend fun connectBroker(
        @Path("brokerType") brokerType: String
    ): Response<BrokerAuthUrlResponse>

    @POST("brokers/{brokerType}/callback")
    suspend fun exchangeBrokerAuthCode(
        @Path("brokerType") broker: String,
        @Query("code") code: String,
        @Query("state") state: String?
    ): Response<BrokerAuthCallbackResponse>

    @POST("brokers/{brokerType}/sync/{portfolioId}")
    suspend fun syncBroker(
        @Path("brokerType") brokerType: String,
        @Path("portfolioId") portfolioId: String
    ): Response<SyncResponse>

    @POST("brokers/groww/import/{portfolioId}")
    suspend fun importGrowwCSV(
        @Path("portfolioId") portfolioId: String,
        @Body csvContent: String
    ): Response<GrowwImportResponse>

    // ==================== Notifications ====================

    @GET("notifications/")
    suspend fun getNotifications(
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20,
        @Query("unread_only") unreadOnly: Boolean = false
    ): Response<NotificationListResponse>

    @PUT("notifications/{notificationId}/read")
    suspend fun markNotificationRead(@Path("notificationId") notificationId: String): Response<Unit>

    @PUT("notifications/read-all")
    suspend fun markAllNotificationsRead(): Response<Unit>

    // ==================== User Profile ====================

    @GET("auth/me")
    suspend fun getUserProfile(): Response<UserProfileResponse>

    @GET("brokers/")
    suspend fun getConnectedBrokers(): Response<List<BrokerConnection>>

    @GET("auth/2fa/status")
    suspend fun get2FAStatus(): Response<TwoFactorStatusResponse>

    // 2FA setup/verify defined in Authentication section above

    @DELETE("user/account")
    suspend fun deleteAccount(): Response<Unit>

    @POST("user/export")
    suspend fun exportUserData(): Response<ExportDataResponse>

    // ==================== Reports ====================

    @GET("reports/types")
    suspend fun getReportTypes(): Response<ReportTypesResponse>

    @POST("reports/portfolio/{portfolioId}/generate")
    suspend fun generateReport(
        @Path("portfolioId") portfolioId: String,
        @Body request: GenerateReportRequest
    ): Response<ReportMetadataResponse>

    @GET("reports/portfolio/{portfolioId}/list")
    suspend fun getPortfolioReports(
        @Path("portfolioId") portfolioId: String,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20
    ): Response<ReportListResponse>

    @Streaming
    @GET("reports/portfolio/{portfolioId}/download/{reportType}")
    suspend fun downloadReport(
        @Path("portfolioId") portfolioId: String,
        @Path("reportType") reportType: String,
        @Query("format") format: String = "pdf"
    ): Response<okhttp3.ResponseBody>

    @GET("reports/{reportId}/status")
    suspend fun getReportStatus(@Path("reportId") reportId: String): Response<ReportStatusResponse>

    // ==================== Tax Center ====================

    @GET("tax/portfolio/{portfolioId}/summary")
    suspend fun getTaxSummary(@Path("portfolioId") portfolioId: String): Response<TaxSummaryResponse>

    // getHarvestOpportunities defined in Tax section above

    @GET("tax/portfolio/{portfolioId}/realized")
    suspend fun getRealizedGains(@Path("portfolioId") portfolioId: String): Response<RealizedGainsResponse>

    @GET("tax/portfolio/{portfolioId}/unrealized")
    suspend fun getUnrealizedGains(@Path("portfolioId") portfolioId: String): Response<UnrealizedGainsResponse>
}

// Additional DTOs for API

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class DeviceRegistrationRequest(
    @com.squareup.moshi.Json(name = "device_token") val deviceToken: String,
    val platform: String,
    @com.squareup.moshi.Json(name = "device_id") val deviceId: String,
    @com.squareup.moshi.Json(name = "app_version") val appVersion: String,
    @com.squareup.moshi.Json(name = "os_version") val osVersion: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class DeviceRegistrationResponse(
    @com.squareup.moshi.Json(name = "device_id") val deviceId: String,
    @com.squareup.moshi.Json(name = "registered_at") val registeredAt: java.time.Instant,
    val platform: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class EmailOtpRequest(val email: String)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class EmailOtpVerifyRequest(val email: String, val otp: String)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class PhoneOtpRequest(val phone: String)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class PhoneOtpVerifyRequest(val phone: String, val otp: String)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class PanVerifyRequest(val pan: String)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OtpResponse(
    val message: String,
    @com.squareup.moshi.Json(name = "expires_in") val expiresIn: Int
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class PhoneOtpResponse(
    val message: String,
    @com.squareup.moshi.Json(name = "expires_in") val expiresIn: Int,
    @com.squareup.moshi.Json(name = "phone_masked") val phoneMasked: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OtpVerifyResponse(
    val verified: Boolean,
    val email: String? = null,
    val phone: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class PanVerifyResponse(
    @com.squareup.moshi.Json(name = "is_valid") val isValid: Boolean,
    @com.squareup.moshi.Json(name = "pan_masked") val panMasked: String,
    @com.squareup.moshi.Json(name = "holder_type") val holderType: String,
    @com.squareup.moshi.Json(name = "name_on_pan") val nameOnPan: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class CreatePortfolioRequest(
    val name: String,
    val description: String? = null,
    @com.squareup.moshi.Json(name = "risk_tolerance") val riskTolerance: String = "moderate"
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class TradeHistoryResponse(
    val trades: List<TradeHistoryItem>,
    val total: Int,
    val page: Int,
    @com.squareup.moshi.Json(name = "page_size") val pageSize: Int,
    @com.squareup.moshi.Json(name = "has_more") val hasMore: Boolean
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class TradeHistoryItem(
    val id: String,
    val symbol: String,
    @com.squareup.moshi.Json(name = "security_name") val securityName: String,
    val side: String,
    val quantity: java.math.BigDecimal,
    val price: java.math.BigDecimal,
    val amount: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "total_charges") val totalCharges: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "trade_date") val tradeDate: java.time.Instant,
    val status: String,
    val broker: String? = null,
    @com.squareup.moshi.Json(name = "realized_gain") val realizedGain: java.math.BigDecimal? = null,
    @com.squareup.moshi.Json(name = "tax_type") val taxType: String? = null
)

// Placeholder types for other responses
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OptimizationRequest(
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    @com.squareup.moshi.Json(name = "risk_aversion") val riskAversion: Double = 1.0,
    @com.squareup.moshi.Json(name = "tax_awareness") val taxAwareness: Boolean = true
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OptimizationResponse(
    @com.squareup.moshi.Json(name = "job_id") val jobId: String,
    val status: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OptimizationStatusResponse(
    @com.squareup.moshi.Json(name = "job_id") val jobId: String,
    val status: String,
    val progress: Int? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OptimizationResultResponse(
    @com.squareup.moshi.Json(name = "job_id") val jobId: String,
    @com.squareup.moshi.Json(name = "recommended_weights") val recommendedWeights: Map<String, Double>? = null,
    @com.squareup.moshi.Json(name = "expected_return") val expectedReturn: Double,
    @com.squareup.moshi.Json(name = "expected_volatility") val expectedVolatility: Double,
    @com.squareup.moshi.Json(name = "sharpe_ratio") val sharpeRatio: Double,
    val recommendations: List<RecommendationItem> = emptyList()
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class RiskMetricsResponse(
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    @com.squareup.moshi.Json(name = "var_95") val var95: Double,
    @com.squareup.moshi.Json(name = "cvar_95") val cvar95: Double,
    val volatility: Double,
    val beta: Double,
    @com.squareup.moshi.Json(name = "sharpe_ratio") val sharpeRatio: Double,
    @com.squareup.moshi.Json(name = "max_drawdown") val maxDrawdown: Double? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class FactorExposuresResponse(
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    val exposures: Map<String, Double>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class HarvestOpportunity(
    val symbol: String,
    @com.squareup.moshi.Json(name = "unrealized_loss") val unrealizedLoss: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "tax_savings") val taxSavings: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "days_until_wash_sale_clear") val daysUntilWashSaleClear: Int? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerConnection(
    @com.squareup.moshi.Json(name = "broker_type") val brokerType: String,
    @com.squareup.moshi.Json(name = "is_connected") val isConnected: Boolean,
    @com.squareup.moshi.Json(name = "broker_user_id") val brokerUserId: String? = null,
    @com.squareup.moshi.Json(name = "broker_user_name") val brokerUserName: String? = null,
    @com.squareup.moshi.Json(name = "connected_at") val connectedAt: String? = null,
    @com.squareup.moshi.Json(name = "expires_at") val expiresAt: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerConnectRequest(
    val broker: String,
    @com.squareup.moshi.Json(name = "redirect_url") val redirectUrl: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerConnectResponse(
    @com.squareup.moshi.Json(name = "authorization_url") val authorizationUrl: String,
    val state: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerCallbackRequest(
    val broker: String,
    @com.squareup.moshi.Json(name = "auth_code") val authCode: String,
    val state: String,
    @com.squareup.moshi.Json(name = "redirect_uri") val redirectUri: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerCallbackResponse(
    val status: String,
    val broker: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class SyncResponse(
    val status: String,
    @com.squareup.moshi.Json(name = "holdings_synced") val holdingsSynced: Int
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerAuthUrlResponse(
    @com.squareup.moshi.Json(name = "auth_url") val authUrl: String,
    val state: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class GrowwImportResponse(
    val status: String,
    @com.squareup.moshi.Json(name = "holdings_imported") val holdingsImported: Int,
    val message: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class NotificationListResponse(
    val notifications: List<AppNotification>,
    val total: Int,
    val page: Int,
    @com.squareup.moshi.Json(name = "page_size") val pageSize: Int,
    @com.squareup.moshi.Json(name = "unread_count") val unreadCount: Int
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class AppNotification(
    val id: String,
    val title: String,
    val body: String,
    @com.squareup.moshi.Json(name = "notification_type") val notificationType: String,
    @com.squareup.moshi.Json(name = "is_read") val isRead: Boolean,
    @com.squareup.moshi.Json(name = "created_at") val createdAt: java.time.Instant,
    val data: Map<String, String>? = null
)

// User Profile Response Types
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class UserProfileResponse(
    val id: String,
    val email: String,
    @com.squareup.moshi.Json(name = "full_name") val name: String,
    @com.squareup.moshi.Json(name = "is_active") val isActive: Boolean = true,
    @com.squareup.moshi.Json(name = "is_verified") val isVerified: Boolean = false,
    @com.squareup.moshi.Json(name = "created_at") val createdAt: String? = null
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ConnectedBrokersResponse(
    val brokers: List<ConnectedBrokerResponse>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ConnectedBrokerResponse(
    val id: String,
    val type: String, // zerodha, upstox, groww
    @com.squareup.moshi.Json(name = "is_active") val isActive: Boolean,
    @com.squareup.moshi.Json(name = "last_sync") val lastSync: String? = null,
    @com.squareup.moshi.Json(name = "holdings_count") val holdingsCount: Int = 0
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class TwoFactorStatusResponse(
    val enabled: Boolean
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class Setup2FAResponse(
    val secret: String,
    @com.squareup.moshi.Json(name = "qr_code_url") val qrCodeUrl: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class Verify2FARequest(
    val code: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class Verify2FAResponse(
    val success: Boolean
)

// Tax Center Response Types
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class TaxSummaryResponse(
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    @com.squareup.moshi.Json(name = "stcg_amount") val stcgAmount: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "stcg_tax") val stcgTax: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "ltcg_amount") val ltcgAmount: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "ltcg_tax") val ltcgTax: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "ltcg_exemption_used") val ltcgExemptionUsed: java.math.BigDecimal
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class HarvestOpportunitiesResponse(
    val opportunities: List<HarvestOpportunityItem>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class HarvestOpportunityItem(
    val symbol: String,
    @com.squareup.moshi.Json(name = "unrealized_loss") val unrealizedLoss: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "potential_savings") val potentialSavings: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "is_long_term") val isLongTerm: Boolean,
    @com.squareup.moshi.Json(name = "holding_id") val holdingId: String
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class RealizedGainsResponse(
    val gains: List<RealizedGainItem>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class RealizedGainItem(
    val symbol: String,
    @com.squareup.moshi.Json(name = "sale_date") val saleDate: String,
    @com.squareup.moshi.Json(name = "gain_amount") val gainAmount: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "is_long_term") val isLongTerm: Boolean
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class UnrealizedGainsResponse(
    @com.squareup.moshi.Json(name = "stcg_unrealized") val stcgUnrealized: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "ltcg_unrealized") val ltcgUnrealized: java.math.BigDecimal
)

// Optimization with recommendations
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class OptimizationResultWithRecommendations(
    @com.squareup.moshi.Json(name = "job_id") val jobId: String,
    @com.squareup.moshi.Json(name = "expected_return") val expectedReturn: Double,
    @com.squareup.moshi.Json(name = "expected_volatility") val expectedVolatility: Double,
    @com.squareup.moshi.Json(name = "sharpe_ratio") val sharpeRatio: Double,
    val recommendations: List<RecommendationItem>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class RecommendationItem(
    val symbol: String,
    @com.squareup.moshi.Json(name = "current_weight") val currentWeight: Double,
    @com.squareup.moshi.Json(name = "target_weight") val targetWeight: Double,
    val action: String,
    val quantity: Int
)

// Market Quote Response
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class QuoteResponse(
    val symbol: String,
    val name: String?,
    @com.squareup.moshi.Json(name = "current_price") val currentPrice: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "day_change") val dayChange: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "day_change_percent") val dayChangePercent: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "bid_price") val bidPrice: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "ask_price") val askPrice: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "volume") val volume: Long?,
    @com.squareup.moshi.Json(name = "day_high") val dayHigh: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "day_low") val dayLow: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "fifty_two_week_high") val fiftyTwoWeekHigh: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "fifty_two_week_low") val fiftyTwoWeekLow: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "last_updated") val lastUpdated: String?
)

// User Data Export Response
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ExportDataResponse(
    val status: String,
    @com.squareup.moshi.Json(name = "download_url") val downloadUrl: String?,
    @com.squareup.moshi.Json(name = "file_name") val fileName: String?,
    @com.squareup.moshi.Json(name = "expires_at") val expiresAt: String?
)

// Broker OAuth Callback Response
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class BrokerAuthCallbackResponse(
    val success: Boolean,
    val broker: String,
    @com.squareup.moshi.Json(name = "broker_user_id") val brokerUserId: String?,
    val message: String?
)

// Add Holding Request - matches backend schema
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class AddHoldingRequest(
    val symbol: String,
    val quantity: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "purchase_price") val purchasePrice: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "purchase_date") val purchaseDate: String, // Required: YYYY-MM-DD format
    val exchange: String = "NSE",
    val brokerage: java.math.BigDecimal? = null,
    val stt: java.math.BigDecimal? = null,
    @com.squareup.moshi.Json(name = "stamp_duty") val stampDuty: java.math.BigDecimal? = null,
    @com.squareup.moshi.Json(name = "other_charges") val otherCharges: java.math.BigDecimal? = null,
    val notes: String? = null,
    @com.squareup.moshi.Json(name = "fmv_jan31_2018") val fmvJan312018: java.math.BigDecimal? = null
)

// Add Holding Response - matches backend schema
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class AddHoldingResponse(
    val id: String,
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    val symbol: String,
    @com.squareup.moshi.Json(name = "security_name") val securityName: String,
    val quantity: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "purchase_price") val purchasePrice: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "purchase_date") val purchaseDate: String,
    @com.squareup.moshi.Json(name = "cost_basis") val costBasis: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "cost_per_unit") val costPerUnit: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "trade_value") val tradeValue: java.math.BigDecimal,
    val brokerage: java.math.BigDecimal,
    val stt: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "stamp_duty") val stampDuty: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "other_charges") val otherCharges: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "total_charges") val totalCharges: java.math.BigDecimal,
    @com.squareup.moshi.Json(name = "is_ltcg_eligible") val isLtcgEligible: Boolean,
    @com.squareup.moshi.Json(name = "holding_days") val holdingDays: Int,
    @com.squareup.moshi.Json(name = "days_to_ltcg") val daysToLtcg: Int?,
    @com.squareup.moshi.Json(name = "fmv_grandfathering") val fmvGrandfathering: java.math.BigDecimal?,
    @com.squareup.moshi.Json(name = "created_at") val createdAt: String
)

// Update Holding Request
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class UpdateHoldingRequest(
    val quantity: java.math.BigDecimal? = null,
    @com.squareup.moshi.Json(name = "average_cost") val averageCost: java.math.BigDecimal? = null
)

// ==================== Reports DTOs ====================

/**
 * Available report types response.
 */
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ReportTypesResponse(
    val types: List<ReportTypeInfo>
)

@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ReportTypeInfo(
    val id: String,
    val name: String,
    val description: String,
    @com.squareup.moshi.Json(name = "supported_formats") val supportedFormats: List<String>,
    @com.squareup.moshi.Json(name = "is_premium") val isPremium: Boolean = false
)

/**
 * Request to generate a report.
 */
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class GenerateReportRequest(
    @com.squareup.moshi.Json(name = "report_type") val reportType: String,
    @com.squareup.moshi.Json(name = "start_date") val startDate: String? = null,
    @com.squareup.moshi.Json(name = "end_date") val endDate: String? = null,
    val format: String = "pdf",
    val options: Map<String, String>? = null
)

/**
 * Report metadata response after generation request.
 */
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ReportMetadataResponse(
    @com.squareup.moshi.Json(name = "report_id") val reportId: String,
    @com.squareup.moshi.Json(name = "portfolio_id") val portfolioId: String,
    @com.squareup.moshi.Json(name = "report_type") val reportType: String,
    val status: String,
    val format: String,
    @com.squareup.moshi.Json(name = "created_at") val createdAt: String,
    @com.squareup.moshi.Json(name = "download_url") val downloadUrl: String? = null,
    @com.squareup.moshi.Json(name = "expires_at") val expiresAt: String? = null,
    @com.squareup.moshi.Json(name = "file_size_bytes") val fileSizeBytes: Long? = null
)

/**
 * Report generation status response.
 */
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ReportStatusResponse(
    @com.squareup.moshi.Json(name = "report_id") val reportId: String,
    val status: String, // pending, processing, completed, failed
    val progress: Int? = null, // 0-100
    @com.squareup.moshi.Json(name = "error_message") val errorMessage: String? = null,
    @com.squareup.moshi.Json(name = "download_url") val downloadUrl: String? = null,
    @com.squareup.moshi.Json(name = "completed_at") val completedAt: String? = null
)

/**
 * List of reports for a portfolio.
 */
@com.squareup.moshi.JsonClass(generateAdapter = true)
data class ReportListResponse(
    val reports: List<ReportMetadataResponse>,
    val total: Int,
    val page: Int,
    @com.squareup.moshi.Json(name = "page_size") val pageSize: Int,
    @com.squareup.moshi.Json(name = "has_more") val hasMore: Boolean
)
