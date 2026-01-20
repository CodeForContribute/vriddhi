package com.tensorportfolio.domain.entities

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass
import java.time.Instant

// User Entity
@JsonClass(generateAdapter = true)
data class User(
    val id: String,
    val email: String,
    @Json(name = "full_name") val fullName: String,
    val phone: String? = null,
    val pan: String? = null,
    @Json(name = "tax_slab") val taxSlab: String,
    @Json(name = "is_active") val isActive: Boolean,
    @Json(name = "is_verified") val isVerified: Boolean,
    @Json(name = "created_at") val createdAt: Instant,
    @Json(name = "updated_at") val updatedAt: Instant? = null
)

// KYC Status
@JsonClass(generateAdapter = true)
data class KycStatus(
    @Json(name = "email_verified") val emailVerified: Boolean,
    @Json(name = "phone_verified") val phoneVerified: Boolean,
    @Json(name = "pan_verified") val panVerified: Boolean,
    @Json(name = "kyc_level") val kycLevel: String,
    @Json(name = "can_trade") val canTrade: Boolean,
    @Json(name = "missing_steps") val missingSteps: List<String>
)

// Authentication Token
@JsonClass(generateAdapter = true)
data class AuthToken(
    @Json(name = "access_token") val accessToken: String,
    @Json(name = "refresh_token") val refreshToken: String,
    @Json(name = "token_type") val tokenType: String,
    @Json(name = "expires_in") val expiresIn: Int,
    @Json(name = "refresh_expires_in") val refreshExpiresIn: Int? = null
) {
    val accessTokenExpiry: Instant
        get() = Instant.now().plusSeconds(expiresIn.toLong())
}

// Login Request
@JsonClass(generateAdapter = true)
data class LoginRequest(
    val username: String,
    val password: String
)

// Register Request
@JsonClass(generateAdapter = true)
data class RegisterRequest(
    val email: String,
    val password: String,
    @Json(name = "full_name") val fullName: String,
    val phone: String? = null
)

// Register Response (includes user and tokens)
@JsonClass(generateAdapter = true)
data class RegisterResponse(
    val user: User,
    @Json(name = "access_token") val accessToken: String,
    @Json(name = "refresh_token") val refreshToken: String,
    @Json(name = "token_type") val tokenType: String,
    @Json(name = "expires_in") val expiresIn: Int
)

// Two Factor Authentication
@JsonClass(generateAdapter = true)
data class TwoFactorSetup(
    val secret: String,
    @Json(name = "qr_code_url") val qrCodeUrl: String,
    @Json(name = "backup_codes") val backupCodes: List<String>
)

@JsonClass(generateAdapter = true)
data class TwoFactorVerify(
    val verified: Boolean,
    val message: String
)

@JsonClass(generateAdapter = true)
data class TwoFactorVerifyRequest(
    val code: String
)

// Refresh Token Request
@JsonClass(generateAdapter = true)
data class RefreshTokenRequest(
    @Json(name = "refresh_token") val refreshToken: String
)
