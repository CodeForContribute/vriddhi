import Foundation
import SwiftUI

// MARK: - Auth View Model

@MainActor
class AuthViewModel: ObservableObject {
    // MARK: - Published Properties

    @Published var isAuthenticated: Bool = false
    @Published var isLoading: Bool = false
    @Published var requiresBiometric: Bool = false
    @Published var user: User?
    @Published var kycStatus: KYCStatus?

    @Published var errorMessage: String?
    @Published var showError: Bool = false

    // Login form
    @Published var email: String = ""
    @Published var password: String = ""

    // Register form
    @Published var registerEmail: String = ""
    @Published var registerPassword: String = ""
    @Published var registerConfirmPassword: String = ""
    @Published var registerFullName: String = ""
    @Published var registerPhone: String = ""

    // PIN
    @Published var pinAttempts: Int = 0
    @Published var isLocked: Bool = false
    @Published var lockoutEndTime: Date?

    // 2FA
    @Published var twoFactorSetup: TwoFactorSetup?
    @Published var twoFactorCode: String = ""

    // MARK: - Dependencies

    private let apiClient = APIClient.shared
    private let secureStorage = SecureStorage.shared

    // MARK: - Initialization

    init() {
        // Check initial auth state
        Task {
            await checkAuthStatus()
        }
    }

    // MARK: - Auth State

    func checkAuthStatus() {
        Task {
            if await secureStorage.getAccessToken() != nil {
                // Has token, check if biometric is required
                let biometricEnabled = await secureStorage.isBiometricEnabled()
                let hasPIN = await secureStorage.hasPIN()

                if biometricEnabled || hasPIN {
                    requiresBiometric = true
                    isAuthenticated = true
                } else {
                    // No security set up, go directly to app
                    isAuthenticated = true
                }
            } else {
                isAuthenticated = false
            }
        }
    }

    // MARK: - Login

    func login() async {
        guard validateLoginForm() else { return }

        isLoading = true
        errorMessage = nil

        do {
            let endpoint = AuthEndpoints.login(email: email, password: password)
            let response = try await apiClient.request(endpoint: endpoint, responseType: AuthToken.self)

            // Store tokens
            try await secureStorage.storeAccessToken(response.accessToken)
            try await secureStorage.storeRefreshToken(response.refreshToken)

            // Fetch user profile
            await fetchUserProfile()

            // Mark as authenticated
            isAuthenticated = true
            requiresBiometric = false

            // Clear form
            email = ""
            password = ""

        } catch {
            handleError(error)
        }

        isLoading = false
    }

    // MARK: - Register

    func register() async {
        guard validateRegisterForm() else { return }

        isLoading = true
        errorMessage = nil

        do {
            let endpoint = AuthEndpoints.register(
                email: registerEmail,
                password: registerPassword,
                fullName: registerFullName,
                phone: registerPhone.isEmpty ? nil : registerPhone
            )

            let response = try await apiClient.request(endpoint: endpoint, responseType: User.self)

            // Auto-login after registration
            email = registerEmail
            password = registerPassword
            await login()

            // Clear form
            clearRegisterForm()

        } catch {
            handleError(error)
        }

        isLoading = false
    }

    // MARK: - Logout

    func logout() async {
        isLoading = true

        do {
            // Clear tokens
            try await secureStorage.clearAll()

            // Clear user data
            UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.userId)
            UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.userEmail)
            UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.userName)

            // Reset state
            user = nil
            kycStatus = nil
            isAuthenticated = false
            requiresBiometric = false

        } catch {
            handleError(error)
        }

        isLoading = false
    }

    // MARK: - Biometric Authentication

    func authenticateWithBiometric() async {
        do {
            let success = try await BiometricManager.shared.authenticate(
                reason: "Authenticate to access your portfolio"
            )

            if success {
                requiresBiometric = false
            }
        } catch BiometricError.userFallback {
            // User wants to use PIN - do nothing, they'll enter PIN
        } catch {
            handleError(error)
        }
    }

    // MARK: - PIN Authentication

    func authenticateWithPIN(_ pin: String) async -> Bool {
        // Check lockout
        if isLocked {
            if let endTime = lockoutEndTime, Date() < endTime {
                errorMessage = "Too many failed attempts. Try again in \(Int(endTime.timeIntervalSinceNow)) seconds"
                showError = true
                return false
            } else {
                isLocked = false
                pinAttempts = 0
            }
        }

        let isValid = await secureStorage.verifyPIN(pin)

        if isValid {
            requiresBiometric = false
            pinAttempts = 0
            return true
        } else {
            pinAttempts += 1

            if pinAttempts >= Constants.App.maxPinAttempts {
                isLocked = true
                lockoutEndTime = Date().addingTimeInterval(Constants.App.pinLockoutDuration)
                errorMessage = "Too many failed attempts. Please try again in 30 seconds"
            } else {
                errorMessage = "Invalid PIN. \(Constants.App.maxPinAttempts - pinAttempts) attempts remaining"
            }

            showError = true
            return false
        }
    }

    // MARK: - PIN Setup

    func setupPIN(_ pin: String, confirmPIN: String) async -> Bool {
        guard pin == confirmPIN else {
            errorMessage = "PINs don't match"
            showError = true
            return false
        }

        guard pin.count == Constants.App.pinLength else {
            errorMessage = "PIN must be \(Constants.App.pinLength) digits"
            showError = true
            return false
        }

        do {
            try await secureStorage.storePIN(pin)
            return true
        } catch {
            handleError(error)
            return false
        }
    }

    // MARK: - 2FA

    func setup2FA() async {
        isLoading = true

        do {
            let endpoint = AuthEndpoints.setup2FA()
            let response = try await apiClient.request(endpoint: endpoint, responseType: TwoFactorSetup.self)
            twoFactorSetup = response

            // Store TOTP secret
            try await secureStorage.storeTOTPSecret(response.secret)

        } catch {
            handleError(error)
        }

        isLoading = false
    }

    func verify2FA(code: String) async -> Bool {
        isLoading = true

        do {
            let endpoint = AuthEndpoints.verify2FA(code: code)
            let response = try await apiClient.request(endpoint: endpoint, responseType: TwoFactorVerify.self)

            isLoading = false
            return response.verified

        } catch {
            handleError(error)
            isLoading = false
            return false
        }
    }

    // MARK: - User Profile

    func fetchUserProfile() async {
        do {
            let endpoint = AuthEndpoints.me()
            user = try await apiClient.request(endpoint: endpoint, responseType: User.self)

            // Store user info
            UserDefaults.standard.set(user?.id, forKey: Constants.UserDefaults.userId)
            UserDefaults.standard.set(user?.email, forKey: Constants.UserDefaults.userEmail)
            UserDefaults.standard.set(user?.fullName, forKey: Constants.UserDefaults.userName)

        } catch {
            // Don't show error for profile fetch failure
            print("Failed to fetch user profile: \(error)")
        }
    }

    func fetchKYCStatus() async {
        do {
            let endpoint = MobileEndpoints.kycStatus()
            kycStatus = try await apiClient.request(endpoint: endpoint, responseType: KYCStatus.self)

            // Store KYC level
            UserDefaults.standard.set(kycStatus?.kycLevel.rawValue, forKey: Constants.UserDefaults.kycLevel)

        } catch {
            print("Failed to fetch KYC status: \(error)")
        }
    }

    // MARK: - Token Refresh

    func refreshTokenIfNeeded() async -> Bool {
        guard let refreshToken = await secureStorage.getRefreshToken() else {
            return false
        }

        do {
            let endpoint = AuthEndpoints.refresh(refreshToken: refreshToken)
            let response = try await apiClient.request(endpoint: endpoint, responseType: AuthToken.self)

            try await secureStorage.storeAccessToken(response.accessToken)
            try await secureStorage.storeRefreshToken(response.refreshToken)

            return true
        } catch {
            // Refresh failed, user needs to log in again
            await logout()
            return false
        }
    }

    // MARK: - Validation

    private func validateLoginForm() -> Bool {
        guard !email.isEmpty else {
            errorMessage = "Please enter your email"
            showError = true
            return false
        }

        guard email.contains("@") else {
            errorMessage = "Please enter a valid email"
            showError = true
            return false
        }

        guard !password.isEmpty else {
            errorMessage = "Please enter your password"
            showError = true
            return false
        }

        return true
    }

    private func validateRegisterForm() -> Bool {
        guard !registerFullName.isEmpty else {
            errorMessage = "Please enter your full name"
            showError = true
            return false
        }

        guard !registerEmail.isEmpty, registerEmail.contains("@") else {
            errorMessage = "Please enter a valid email"
            showError = true
            return false
        }

        guard registerPassword.count >= 8 else {
            errorMessage = "Password must be at least 8 characters"
            showError = true
            return false
        }

        guard registerPassword == registerConfirmPassword else {
            errorMessage = "Passwords don't match"
            showError = true
            return false
        }

        // Validate password strength
        let hasUppercase = registerPassword.range(of: "[A-Z]", options: .regularExpression) != nil
        let hasLowercase = registerPassword.range(of: "[a-z]", options: .regularExpression) != nil
        let hasDigit = registerPassword.range(of: "[0-9]", options: .regularExpression) != nil
        let hasSpecial = registerPassword.range(of: "[!@#$%^&*(),.?\":{}|<>]", options: .regularExpression) != nil

        guard hasUppercase && hasLowercase && hasDigit && hasSpecial else {
            errorMessage = "Password must contain uppercase, lowercase, number, and special character"
            showError = true
            return false
        }

        // Validate phone if provided
        if !registerPhone.isEmpty {
            let phonePattern = "^(\\+91)?[6-9]\\d{9}$"
            let cleanPhone = registerPhone.replacingOccurrences(of: " ", with: "").replacingOccurrences(of: "-", with: "")
            guard cleanPhone.range(of: phonePattern, options: .regularExpression) != nil else {
                errorMessage = "Please enter a valid Indian mobile number"
                showError = true
                return false
            }
        }

        return true
    }

    private func clearRegisterForm() {
        registerEmail = ""
        registerPassword = ""
        registerConfirmPassword = ""
        registerFullName = ""
        registerPhone = ""
    }

    // MARK: - Error Handling

    private func handleError(_ error: Error) {
        if let apiError = error as? APIError {
            errorMessage = apiError.errorDescription
        } else {
            errorMessage = error.localizedDescription
        }
        showError = true
    }
}
