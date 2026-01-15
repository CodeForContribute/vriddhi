import Foundation

// MARK: - User Entity

struct User: Codable, Identifiable, Equatable {
    let id: String
    let email: String
    let fullName: String
    var phone: String?
    var pan: String?
    let taxSlab: String
    let isActive: Bool
    let isVerified: Bool
    let createdAt: Date
    var updatedAt: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case email
        case fullName = "full_name"
        case phone
        case pan
        case taxSlab = "tax_slab"
        case isActive = "is_active"
        case isVerified = "is_verified"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
    }

    // Mock user for previews
    static let preview = User(
        id: "preview-user-id",
        email: "demo@tensorportfolio.com",
        fullName: "Demo User",
        phone: "+919876543210",
        pan: "ABCDE1234F",
        taxSlab: "30%",
        isActive: true,
        isVerified: true,
        createdAt: Date(),
        updatedAt: nil
    )
}

// MARK: - KYC Status

struct KYCStatus: Codable {
    let emailVerified: Bool
    let phoneVerified: Bool
    let panVerified: Bool
    let kycLevel: KYCLevel
    let canTrade: Bool
    let missingSteps: [String]

    enum CodingKeys: String, CodingKey {
        case emailVerified = "email_verified"
        case phoneVerified = "phone_verified"
        case panVerified = "pan_verified"
        case kycLevel = "kyc_level"
        case canTrade = "can_trade"
        case missingSteps = "missing_steps"
    }
}

enum KYCLevel: String, Codable {
    case none = "none"
    case basic = "basic"
    case full = "full"

    var displayName: String {
        switch self {
        case .none: return "Not Verified"
        case .basic: return "Basic Verification"
        case .full: return "Fully Verified"
        }
    }

    var completionPercentage: Int {
        switch self {
        case .none: return 0
        case .basic: return 33
        case .full: return 100
        }
    }
}

// MARK: - Authentication Token

struct AuthToken: Codable {
    let accessToken: String
    let refreshToken: String
    let tokenType: String
    let expiresIn: Int
    let refreshExpiresIn: Int?

    enum CodingKeys: String, CodingKey {
        case accessToken = "access_token"
        case refreshToken = "refresh_token"
        case tokenType = "token_type"
        case expiresIn = "expires_in"
        case refreshExpiresIn = "refresh_expires_in"
    }

    var accessTokenExpiry: Date {
        return Date().addingTimeInterval(TimeInterval(expiresIn))
    }
}

// MARK: - Login Request

struct LoginRequest: Codable {
    let username: String
    let password: String
}

// MARK: - Register Request

struct RegisterRequest: Codable {
    let email: String
    let password: String
    let fullName: String
    let phone: String?

    enum CodingKeys: String, CodingKey {
        case email
        case password
        case fullName = "full_name"
        case phone
    }
}

// MARK: - Two Factor Authentication

struct TwoFactorSetup: Codable {
    let secret: String
    let qrCodeUrl: String
    let backupCodes: [String]

    enum CodingKeys: String, CodingKey {
        case secret
        case qrCodeUrl = "qr_code_url"
        case backupCodes = "backup_codes"
    }
}

struct TwoFactorVerify: Codable {
    let verified: Bool
    let message: String
}
