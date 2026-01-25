package com.tensorportfolio.core.utils

import com.tensorportfolio.BuildConfig

object Constants {

    // API Configuration
    object Api {
        /**
         * Base URL configuration for different environments:
         * - Debug: http://10.0.2.2:8000/api/v1/ (Android emulator localhost)
         * - Staging: https://staging-api.tensorportfolio.com/api/v1/
         * - Release: https://api.tensorportfolio.com/api/v1/
         *
         * The emulator address 10.0.2.2 maps to the host machine's localhost.
         * For physical devices on same network, use the host machine's IP address.
         */
        val BASE_URL: String = when {
            BuildConfig.DEBUG -> "http://10.0.2.2:8000/api/v1/"
            BuildConfig.BUILD_TYPE == "staging" -> "https://staging-api.tensorportfolio.com/api/v1/"
            else -> "https://api.tensorportfolio.com/api/v1/"
        }

        // WebSocket URL configuration
        val WS_URL: String = when {
            BuildConfig.DEBUG -> "ws://10.0.2.2:8000/api/v1/ws/stream"
            BuildConfig.BUILD_TYPE == "staging" -> "wss://staging-api.tensorportfolio.com/api/v1/ws/stream"
            else -> "wss://api.tensorportfolio.com/api/v1/ws/stream"
        }

        const val TIMEOUT_SECONDS = 30L
        const val WS_RECONNECT_MAX_ATTEMPTS = 5
        const val WS_RECONNECT_INITIAL_DELAY_MS = 1000L
    }

    // Secure Storage Keys
    object SecureStorage {
        const val ACCESS_TOKEN = "access_token"
        const val REFRESH_TOKEN = "refresh_token"
        const val USER_PIN = "user_pin"
        const val PIN_SALT = "pin_salt"
        const val BIOMETRIC_ENABLED = "biometric_enabled"
        const val TOTP_SECRET = "totp_secret"
    }

    // SharedPreferences Keys
    object Prefs {
        const val PREFS_NAME = "tensor_portfolio_prefs"
        const val IS_FIRST_LAUNCH = "is_first_launch"
        const val USER_ID = "user_id"
        const val USER_EMAIL = "user_email"
        const val USER_NAME = "user_name"
        const val IS_DARK_MODE = "is_dark_mode"
        const val ACTIVE_PORTFOLIO_ID = "active_portfolio_id"
        const val LAST_SYNC_DATE = "last_sync_date"
        const val KYC_LEVEL = "kyc_level"
        const val ACCESS_TOKEN = "access_token"
        const val REFRESH_TOKEN = "refresh_token"
        const val FCM_TOKEN = "fcm_token"
        const val BIOMETRIC_ENABLED = "biometric_enabled"
        const val PIN_HASH = "pin_hash"
        const val PUSH_NOTIFICATIONS_ENABLED = "push_notifications_enabled"
    }

    // Alias for SharedPrefs (for compatibility)
    val SharedPrefs = Prefs

    // App Configuration
    object App {
        const val PIN_LENGTH = 6
        const val MAX_PIN_ATTEMPTS = 5
        const val PIN_LOCKOUT_DURATION_MS = 30_000L // 30 seconds
        const val OTP_LENGTH = 6
        const val OTP_VALIDITY_SECONDS = 300 // 5 minutes
    }

    // Indian Market Configuration
    object IndianMarket {
        const val CURRENCY_CODE = "INR"
        const val CURRENCY_SYMBOL = "₹"
        const val MARKET_OPEN_TIME = "09:15"
        const val MARKET_CLOSE_TIME = "15:30"
        const val TIMEZONE = "Asia/Kolkata"

        // Tax rates
        const val STCG_RATE = 0.15 // 15%
        const val LTCG_RATE = 0.10 // 10% above Rs 1 lakh
        const val LTCG_EXEMPTION_LIMIT = 125000.0 // Rs 1.25 lakh

        // Holding period for LTCG
        const val LTCG_HOLDING_DAYS = 365
    }

    // Supported Brokers
    enum class Broker(val displayName: String, val supportsOAuth: Boolean) {
        ZERODHA("Zerodha", true),
        UPSTOX("Upstox", true),
        GROWW("Groww", false)
    }

    // Risk Tolerance
    enum class RiskTolerance(val displayName: String, val riskScore: Int) {
        CONSERVATIVE("Conservative", 3),
        MODERATE("Moderate", 5),
        AGGRESSIVE("Aggressive", 8)
    }

    // Market Regime
    enum class MarketRegime(
        val apiValue: String,
        val displayName: String,
        val colorHex: String
    ) {
        BULL_LOW_VOL("bull_low_vol", "Bull Market - Low Volatility", "#22C55E"),
        BULL_HIGH_VOL("bull_high_vol", "Bull Market - High Volatility", "#F59E0B"),
        BEAR_LOW_VOL("bear_low_vol", "Bear Market - Low Volatility", "#EAB308"),
        BEAR_HIGH_VOL("bear_high_vol", "Bear Market - High Volatility", "#F97316"),
        CRISIS("crisis", "Crisis Mode", "#EF4444")
    }

    // KYC Level
    enum class KycLevel(val displayName: String, val completionPercentage: Int) {
        NONE("Not Verified", 0),
        BASIC("Basic Verification", 33),
        FULL("Fully Verified", 100)
    }
}
