import Foundation

enum Constants {
    // MARK: - API Configuration

    enum API {
        static let baseURL = "https://api.tensorportfolio.com/api/v1"
        static let developmentURL = "http://localhost:8000/api/v1"
        static let timeout: TimeInterval = 30

        static var currentBaseURL: String {
            #if DEBUG
            return developmentURL
            #else
            return baseURL
            #endif
        }
    }

    // MARK: - Keychain Keys

    enum Keychain {
        static let accessToken = "com.tensorportfolio.accessToken"
        static let refreshToken = "com.tensorportfolio.refreshToken"
        static let userPIN = "com.tensorportfolio.userPIN"
        static let biometricEnabled = "com.tensorportfolio.biometricEnabled"
        static let totpSecret = "com.tensorportfolio.totpSecret"
    }

    // MARK: - UserDefaults Keys

    enum UserDefaults {
        static let isFirstLaunch = "isFirstLaunch"
        static let userId = "userId"
        static let userEmail = "userEmail"
        static let userName = "userName"
        static let isDarkMode = "isDarkMode"
        static let activePortfolioId = "activePortfolioId"
        static let lastSyncDate = "lastSyncDate"
        static let kycLevel = "kycLevel"
    }

    // MARK: - Notification Names

    enum Notification {
        static let authStateChanged = Foundation.Notification.Name("authStateChanged")
        static let portfolioUpdated = Foundation.Notification.Name("portfolioUpdated")
        static let brokerConnected = Foundation.Notification.Name("brokerConnected")
        static let brokerDisconnected = Foundation.Notification.Name("brokerDisconnected")
    }

    // MARK: - App Configuration

    enum App {
        static let bundleId = "com.tensorportfolio.ios"
        static let appVersion = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0.0"
        static let buildNumber = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "1"

        // PIN configuration
        static let pinLength = 6
        static let maxPinAttempts = 5
        static let pinLockoutDuration: TimeInterval = 30 // seconds

        // OTP configuration
        static let otpLength = 6
        static let otpValiditySeconds = 300 // 5 minutes
    }

    // MARK: - Indian Market Configuration

    enum IndianMarket {
        static let currencyCode = "INR"
        static let currencySymbol = "₹"
        static let marketOpenTime = "09:15"
        static let marketCloseTime = "15:30"
        static let timezone = TimeZone(identifier: "Asia/Kolkata")!

        // Tax rates
        static let stcgRate: Decimal = 0.15 // 15%
        static let ltcgRate: Decimal = 0.10 // 10% above Rs 1 lakh
        static let ltcgExemptionLimit: Decimal = 125000 // Rs 1.25 lakh

        // Holding period for LTCG
        static let ltcgHoldingDays = 365
    }

    // MARK: - Supported Brokers

    enum Broker: String, CaseIterable {
        case zerodha = "zerodha"
        case upstox = "upstox"
        case groww = "groww"

        var displayName: String {
            switch self {
            case .zerodha: return "Zerodha"
            case .upstox: return "Upstox"
            case .groww: return "Groww"
            }
        }

        var supportsOAuth: Bool {
            switch self {
            case .zerodha, .upstox: return true
            case .groww: return false
            }
        }

        var iconName: String {
            return "broker_\(rawValue)"
        }
    }

    // MARK: - Risk Tolerance

    enum RiskTolerance: String, CaseIterable {
        case conservative = "conservative"
        case moderate = "moderate"
        case aggressive = "aggressive"

        var displayName: String {
            switch self {
            case .conservative: return "Conservative"
            case .moderate: return "Moderate"
            case .aggressive: return "Aggressive"
            }
        }

        var riskScore: Int {
            switch self {
            case .conservative: return 3
            case .moderate: return 5
            case .aggressive: return 8
            }
        }
    }

    // MARK: - Market Regime

    enum MarketRegime: String, CaseIterable {
        case bullLowVol = "bull_low_vol"
        case bullHighVol = "bull_high_vol"
        case bearLowVol = "bear_low_vol"
        case bearHighVol = "bear_high_vol"
        case crisis = "crisis"

        var displayName: String {
            switch self {
            case .bullLowVol: return "Bull Market - Low Volatility"
            case .bullHighVol: return "Bull Market - High Volatility"
            case .bearLowVol: return "Bear Market - Low Volatility"
            case .bearHighVol: return "Bear Market - High Volatility"
            case .crisis: return "Crisis Mode"
            }
        }

        var color: String {
            switch self {
            case .bullLowVol: return "#22C55E" // Green
            case .bullHighVol: return "#F59E0B" // Amber
            case .bearLowVol: return "#EAB308" // Yellow
            case .bearHighVol: return "#F97316" // Orange
            case .crisis: return "#EF4444" // Red
            }
        }
    }
}
