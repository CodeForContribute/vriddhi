import SwiftUI
import LocalAuthentication

struct SettingsView: View {
    @StateObject private var viewModel = SettingsViewModel()
    @State private var showLogoutConfirmation = false
    @State private var showDeleteAccountConfirmation = false
    @State private var showPINSetup = false
    @State private var showTOTPSetup = false

    var body: some View {
        NavigationStack {
            List {
                // Profile Section
                Section {
                    ProfileRow(user: viewModel.user)
                } header: {
                    Text("Profile")
                }

                // Connected Brokers Section
                Section {
                    ForEach(viewModel.connectedBrokers) { broker in
                        BrokerRow(broker: broker)
                    }

                    NavigationLink {
                        // Navigate to broker connection
                    } label: {
                        HStack {
                            Image(systemName: "plus.circle.fill")
                                .foregroundColor(.accentColor)
                            Text("Connect Broker")
                        }
                    }
                } header: {
                    Text("Connected Brokers")
                }

                // Security Section
                Section {
                    // Biometric Authentication
                    Toggle(isOn: $viewModel.biometricEnabled) {
                        HStack {
                            Image(systemName: viewModel.biometricType == .faceID ? "faceid" : "touchid")
                                .foregroundColor(.accentColor)
                            VStack(alignment: .leading) {
                                Text(viewModel.biometricType == .faceID ? "Face ID" : "Touch ID")
                                Text("Quick and secure login")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .onChange(of: viewModel.biometricEnabled) { _, newValue in
                        viewModel.toggleBiometric(enabled: newValue)
                    }

                    // PIN Setup
                    Button {
                        showPINSetup = true
                    } label: {
                        HStack {
                            Image(systemName: "lock.fill")
                                .foregroundColor(.accentColor)
                            VStack(alignment: .leading) {
                                Text("6-Digit PIN")
                                Text(viewModel.hasPIN ? "Change PIN" : "Set up PIN")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                            Spacer()
                            if viewModel.hasPIN {
                                Image(systemName: "checkmark.circle.fill")
                                    .foregroundColor(.green)
                            }
                            Image(systemName: "chevron.right")
                                .foregroundColor(.secondary)
                        }
                    }
                    .foregroundColor(.primary)

                    // 2FA Setup
                    Button {
                        showTOTPSetup = true
                    } label: {
                        HStack {
                            Image(systemName: "key.fill")
                                .foregroundColor(.accentColor)
                            VStack(alignment: .leading) {
                                Text("Two-Factor Authentication")
                                Text(viewModel.has2FA ? "Enabled" : "Protect your trades")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                            Spacer()
                            if viewModel.has2FA {
                                Image(systemName: "checkmark.circle.fill")
                                    .foregroundColor(.green)
                            }
                            Image(systemName: "chevron.right")
                                .foregroundColor(.secondary)
                        }
                    }
                    .foregroundColor(.primary)
                } header: {
                    Text("Security")
                } footer: {
                    Text("2FA is required for trade execution")
                }

                // Notifications Section
                Section {
                    Toggle(isOn: $viewModel.pushNotificationsEnabled) {
                        HStack {
                            Image(systemName: "bell.fill")
                                .foregroundColor(.accentColor)
                            Text("Push Notifications")
                        }
                    }
                    .onChange(of: viewModel.pushNotificationsEnabled) { _, newValue in
                        viewModel.togglePushNotifications(enabled: newValue)
                    }

                    if viewModel.pushNotificationsEnabled {
                        Toggle(isOn: $viewModel.tradeNotifications) {
                            Text("Trade Confirmations")
                        }

                        Toggle(isOn: $viewModel.priceAlerts) {
                            Text("Price Alerts")
                        }

                        Toggle(isOn: $viewModel.marketUpdates) {
                            Text("Market Updates")
                        }

                        Toggle(isOn: $viewModel.taxReminders) {
                            Text("Tax Reminders")
                        }
                    }
                } header: {
                    Text("Notifications")
                }

                // Appearance Section
                Section {
                    Picker("Theme", selection: $viewModel.selectedTheme) {
                        Text("System").tag(Theme.system)
                        Text("Light").tag(Theme.light)
                        Text("Dark").tag(Theme.dark)
                    }
                    .onChange(of: viewModel.selectedTheme) { _, newValue in
                        viewModel.setTheme(newValue)
                    }

                    Picker("Number Format", selection: $viewModel.numberFormat) {
                        Text("Indian (Lakhs, Crores)").tag(NumberFormat.indian)
                        Text("International (K, M, B)").tag(NumberFormat.international)
                    }
                } header: {
                    Text("Appearance")
                }

                // Data & Privacy Section
                Section {
                    NavigationLink {
                        // Privacy policy
                    } label: {
                        HStack {
                            Image(systemName: "hand.raised.fill")
                                .foregroundColor(.accentColor)
                            Text("Privacy Policy")
                        }
                    }

                    NavigationLink {
                        // Terms of service
                    } label: {
                        HStack {
                            Image(systemName: "doc.text.fill")
                                .foregroundColor(.accentColor)
                            Text("Terms of Service")
                        }
                    }

                    Button {
                        viewModel.exportData()
                    } label: {
                        HStack {
                            Image(systemName: "arrow.down.doc.fill")
                                .foregroundColor(.accentColor)
                            Text("Export My Data")
                        }
                    }
                    .foregroundColor(.primary)
                } header: {
                    Text("Data & Privacy")
                }

                // About Section
                Section {
                    HStack {
                        Text("Version")
                        Spacer()
                        Text(viewModel.appVersion)
                            .foregroundColor(.secondary)
                    }

                    HStack {
                        Text("Build")
                        Spacer()
                        Text(viewModel.buildNumber)
                            .foregroundColor(.secondary)
                    }

                    NavigationLink {
                        // Open source licenses
                    } label: {
                        Text("Open Source Licenses")
                    }
                } header: {
                    Text("About")
                }

                // Account Actions Section
                Section {
                    Button {
                        showLogoutConfirmation = true
                    } label: {
                        HStack {
                            Spacer()
                            Text("Log Out")
                                .foregroundColor(.red)
                            Spacer()
                        }
                    }

                    Button {
                        showDeleteAccountConfirmation = true
                    } label: {
                        HStack {
                            Spacer()
                            Text("Delete Account")
                                .foregroundColor(.red)
                            Spacer()
                        }
                    }
                }
            }
            .navigationTitle("Settings")
            .refreshable {
                await viewModel.loadSettings()
            }
        }
        .task {
            await viewModel.loadSettings()
        }
        .alert("Log Out", isPresented: $showLogoutConfirmation) {
            Button("Cancel", role: .cancel) {}
            Button("Log Out", role: .destructive) {
                viewModel.logout()
            }
        } message: {
            Text("Are you sure you want to log out?")
        }
        .alert("Delete Account", isPresented: $showDeleteAccountConfirmation) {
            Button("Cancel", role: .cancel) {}
            Button("Delete", role: .destructive) {
                viewModel.deleteAccount()
            }
        } message: {
            Text("This action cannot be undone. All your data will be permanently deleted.")
        }
        .sheet(isPresented: $showPINSetup) {
            PINSetupView(onComplete: { viewModel.hasPIN = true })
        }
        .sheet(isPresented: $showTOTPSetup) {
            TOTPSetupView(onComplete: { viewModel.has2FA = true })
        }
    }
}

// MARK: - Profile Row

struct ProfileRow: View {
    let user: UserProfile?

    var body: some View {
        HStack(spacing: 16) {
            Circle()
                .fill(Color.accentColor.opacity(0.2))
                .frame(width: 60, height: 60)
                .overlay(
                    Text(user?.initials ?? "?")
                        .font(.title2)
                        .fontWeight(.semibold)
                        .foregroundColor(.accentColor)
                )

            VStack(alignment: .leading, spacing: 4) {
                Text(user?.name ?? "Loading...")
                    .font(.headline)

                Text(user?.email ?? "")
                    .font(.subheadline)
                    .foregroundColor(.secondary)

                if let kycLevel = user?.kycLevel {
                    HStack(spacing: 4) {
                        Image(systemName: kycLevel == "full" ? "checkmark.shield.fill" : "shield.fill")
                            .font(.caption)
                        Text("KYC: \(kycLevel.capitalized)")
                            .font(.caption)
                    }
                    .foregroundColor(kycLevel == "full" ? .green : .orange)
                }
            }
        }
        .padding(.vertical, 8)
    }
}

// MARK: - Broker Row

struct BrokerRow: View {
    let broker: ConnectedBroker

    var body: some View {
        HStack {
            Image(broker.type.iconName)
                .resizable()
                .frame(width: 32, height: 32)
                .clipShape(RoundedRectangle(cornerRadius: 6))

            VStack(alignment: .leading, spacing: 2) {
                Text(broker.type.displayName)
                    .font(.subheadline)
                    .fontWeight(.medium)

                Text("Last synced: \(broker.lastSynced.formatted(date: .abbreviated, time: .shortened))")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            Circle()
                .fill(broker.isActive ? .green : .red)
                .frame(width: 8, height: 8)
        }
    }
}

// MARK: - PIN Setup View

struct PINSetupView: View {
    @Environment(\.dismiss) private var dismiss
    let onComplete: () -> Void

    @State private var pin = ""
    @State private var confirmPin = ""
    @State private var step = 1
    @State private var error: String?

    var body: some View {
        NavigationStack {
            VStack(spacing: 32) {
                VStack(spacing: 8) {
                    Text(step == 1 ? "Create PIN" : "Confirm PIN")
                        .font(.title2)
                        .fontWeight(.bold)

                    Text(step == 1 ? "Enter a 6-digit PIN" : "Re-enter your PIN to confirm")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }

                // PIN Display
                HStack(spacing: 16) {
                    ForEach(0..<6, id: \.self) { index in
                        Circle()
                            .fill(currentPIN.count > index ? Color.accentColor : Color(.systemGray4))
                            .frame(width: 16, height: 16)
                    }
                }

                if let error = error {
                    Text(error)
                        .font(.caption)
                        .foregroundColor(.red)
                }

                // Number Pad
                LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 3), spacing: 16) {
                    ForEach(1...9, id: \.self) { number in
                        NumberButton(number: "\(number)") {
                            addDigit("\(number)")
                        }
                    }

                    Spacer()

                    NumberButton(number: "0") {
                        addDigit("0")
                    }

                    Button {
                        removeDigit()
                    } label: {
                        Image(systemName: "delete.left")
                            .font(.title2)
                            .frame(width: 70, height: 70)
                    }
                }
                .padding(.horizontal, 32)

                Spacer()
            }
            .padding(.top, 32)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
        }
    }

    private var currentPIN: String {
        step == 1 ? pin : confirmPin
    }

    private func addDigit(_ digit: String) {
        error = nil

        if step == 1 && pin.count < 6 {
            pin += digit
            if pin.count == 6 {
                step = 2
            }
        } else if step == 2 && confirmPin.count < 6 {
            confirmPin += digit
            if confirmPin.count == 6 {
                verifyPIN()
            }
        }
    }

    private func removeDigit() {
        if step == 1 && !pin.isEmpty {
            pin.removeLast()
        } else if step == 2 && !confirmPin.isEmpty {
            confirmPin.removeLast()
        }
    }

    private func verifyPIN() {
        if pin == confirmPin {
            // Save PIN (hashed)
            savePIN(pin)
            onComplete()
            dismiss()
        } else {
            error = "PINs do not match"
            confirmPin = ""
        }
    }

    private func savePIN(_ pin: String) {
        // In production, hash the PIN before saving
        let hashedPIN = pin.sha256Hash()
        UserDefaults.standard.set(hashedPIN, forKey: Constants.UserDefaults.userPINHash)
    }
}

struct NumberButton: View {
    let number: String
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(number)
                .font(.title)
                .fontWeight(.medium)
                .frame(width: 70, height: 70)
                .background(Color(.systemGray6))
                .clipShape(Circle())
        }
    }
}

// MARK: - TOTP Setup View

struct TOTPSetupView: View {
    @Environment(\.dismiss) private var dismiss
    @StateObject private var viewModel = TOTPSetupViewModel()
    let onComplete: () -> Void

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                if viewModel.isLoading {
                    ProgressView()
                } else if let secret = viewModel.secret, let qrCodeURL = viewModel.qrCodeURL {
                    Text("Set Up Authenticator")
                        .font(.title2)
                        .fontWeight(.bold)

                    Text("Scan this QR code with your authenticator app (Google Authenticator, Authy, etc.)")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal)

                    // QR Code placeholder
                    AsyncImage(url: URL(string: qrCodeURL)) { image in
                        image
                            .resizable()
                            .frame(width: 200, height: 200)
                    } placeholder: {
                        RoundedRectangle(cornerRadius: 12)
                            .fill(Color(.systemGray5))
                            .frame(width: 200, height: 200)
                            .overlay(
                                ProgressView()
                            )
                    }

                    VStack(spacing: 8) {
                        Text("Or enter this code manually:")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text(secret)
                            .font(.system(.body, design: .monospaced))
                            .fontWeight(.medium)
                            .padding(12)
                            .background(Color(.systemGray6))
                            .cornerRadius(8)
                    }

                    Divider()

                    VStack(spacing: 12) {
                        Text("Enter verification code:")
                            .font(.subheadline)

                        TextField("000000", text: $viewModel.verificationCode)
                            .font(.system(.title, design: .monospaced))
                            .multilineTextAlignment(.center)
                            .keyboardType(.numberPad)
                            .frame(width: 200)
                            .textFieldStyle(.roundedBorder)

                        if let error = viewModel.error {
                            Text(error)
                                .font(.caption)
                                .foregroundColor(.red)
                        }

                        Button {
                            Task {
                                if await viewModel.verify() {
                                    onComplete()
                                    dismiss()
                                }
                            }
                        } label: {
                            Text("Verify & Enable")
                                .fontWeight(.semibold)
                                .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(viewModel.verificationCode.count != 6)
                    }
                }

                Spacer()
            }
            .padding()
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
        }
        .task {
            await viewModel.generateSecret()
        }
    }
}

// MARK: - View Model

@MainActor
class SettingsViewModel: ObservableObject {
    @Published var user: UserProfile?
    @Published var connectedBrokers: [ConnectedBroker] = []
    @Published var biometricEnabled = false
    @Published var hasPIN = false
    @Published var has2FA = false
    @Published var pushNotificationsEnabled = false
    @Published var tradeNotifications = true
    @Published var priceAlerts = true
    @Published var marketUpdates = false
    @Published var taxReminders = true
    @Published var selectedTheme = Theme.system
    @Published var numberFormat = NumberFormat.indian

    var biometricType: LABiometryType = .none
    var appVersion: String = ""
    var buildNumber: String = ""

    private let apiClient = APIClient.shared

    init() {
        let context = LAContext()
        _ = context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: nil)
        biometricType = context.biometryType

        appVersion = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"
        buildNumber = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "1"

        loadLocalSettings()
    }

    func loadSettings() async {
        // Load user profile
        do {
            let endpoint = MobileEndpoints.userProfile
            let profile = try await apiClient.request(endpoint: endpoint, responseType: UserProfile.self)
            user = profile
        } catch {
            print("Failed to load user profile: \(error)")
        }

        // Load connected brokers
        do {
            let endpoint = MobileEndpoints.connectedBrokers
            let response = try await apiClient.request(endpoint: endpoint, responseType: ConnectedBrokersResponse.self)
            connectedBrokers = response.brokers.map { broker in
                ConnectedBroker(
                    id: broker.id,
                    type: BrokerType(rawValue: broker.broker) ?? .zerodha,
                    isActive: broker.isActive,
                    lastSynced: ISO8601DateFormatter().date(from: broker.lastSynced) ?? Date()
                )
            }
        } catch {
            print("Failed to load brokers: \(error)")
        }

        // Check 2FA status
        do {
            let endpoint = MobileEndpoints.twoFactorStatus
            let response = try await apiClient.request(endpoint: endpoint, responseType: TwoFactorStatusResponse.self)
            has2FA = response.enabled
        } catch {
            print("Failed to check 2FA status: \(error)")
        }
    }

    private func loadLocalSettings() {
        biometricEnabled = UserDefaults.standard.bool(forKey: Constants.UserDefaults.biometricEnabled)
        hasPIN = UserDefaults.standard.string(forKey: Constants.UserDefaults.userPINHash) != nil
        pushNotificationsEnabled = UserDefaults.standard.bool(forKey: Constants.UserDefaults.pushNotificationsEnabled)
        tradeNotifications = UserDefaults.standard.bool(forKey: "tradeNotifications")
        priceAlerts = UserDefaults.standard.bool(forKey: "priceAlerts")
        marketUpdates = UserDefaults.standard.bool(forKey: "marketUpdates")
        taxReminders = UserDefaults.standard.bool(forKey: "taxReminders")

        if let themeRaw = UserDefaults.standard.string(forKey: "selectedTheme"),
           let theme = Theme(rawValue: themeRaw) {
            selectedTheme = theme
        }
    }

    func toggleBiometric(enabled: Bool) {
        UserDefaults.standard.set(enabled, forKey: Constants.UserDefaults.biometricEnabled)
    }

    func togglePushNotifications(enabled: Bool) {
        UserDefaults.standard.set(enabled, forKey: Constants.UserDefaults.pushNotificationsEnabled)

        if enabled {
            Task {
                await PushNotificationService.shared.requestAuthorization()
            }
        }
    }

    func setTheme(_ theme: Theme) {
        UserDefaults.standard.set(theme.rawValue, forKey: "selectedTheme")

        // Apply theme to app
        if let windowScene = UIApplication.shared.connectedScenes.first as? UIWindowScene {
            windowScene.windows.forEach { window in
                switch theme {
                case .system:
                    window.overrideUserInterfaceStyle = .unspecified
                case .light:
                    window.overrideUserInterfaceStyle = .light
                case .dark:
                    window.overrideUserInterfaceStyle = .dark
                }
            }
        }
    }

    func exportData() {
        // Trigger data export
        Task {
            // API call to export user data
        }
    }

    func logout() {
        // Clear all user data
        UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.accessToken)
        UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.refreshToken)
        UserDefaults.standard.removeObject(forKey: Constants.UserDefaults.userId)

        // Unregister from push notifications
        Task {
            await PushNotificationService.shared.unregisterDevice()
        }

        // Post notification to trigger logout flow
        NotificationCenter.default.post(name: .userDidLogout, object: nil)
    }

    func deleteAccount() {
        Task {
            // API call to delete account
            logout()
        }
    }
}

// MARK: - TOTP Setup ViewModel

@MainActor
class TOTPSetupViewModel: ObservableObject {
    @Published var isLoading = false
    @Published var secret: String?
    @Published var qrCodeURL: String?
    @Published var verificationCode = ""
    @Published var error: String?

    private let apiClient = APIClient.shared

    func generateSecret() async {
        isLoading = true

        do {
            let endpoint = MobileEndpoints.setup2FA
            let response = try await apiClient.request(endpoint: endpoint, responseType: TOTPSetupResponse.self)
            secret = response.secret
            qrCodeURL = response.qrCodeUrl
        } catch {
            self.error = "Failed to generate 2FA secret"
        }

        isLoading = false
    }

    func verify() async -> Bool {
        guard verificationCode.count == 6 else { return false }

        do {
            let endpoint = MobileEndpoints.verify2FA(code: verificationCode)
            let _ = try await apiClient.request(endpoint: endpoint, responseType: TOTPVerifyResponse.self)
            return true
        } catch {
            self.error = "Invalid verification code"
            return false
        }
    }
}

// MARK: - Supporting Types

struct UserProfile: Codable {
    let id: String
    let email: String
    let name: String
    let phone: String?
    let kycLevel: String

    var initials: String {
        let components = name.split(separator: " ")
        let firstInitial = components.first?.first ?? "?"
        let lastInitial = components.count > 1 ? components.last?.first : nil
        return "\(firstInitial)\(lastInitial ?? "")"
    }

    enum CodingKeys: String, CodingKey {
        case id
        case email
        case name
        case phone
        case kycLevel = "kyc_level"
    }
}

struct ConnectedBroker: Identifiable {
    let id: String
    let type: BrokerType
    let isActive: Bool
    let lastSynced: Date
}

enum Theme: String {
    case system, light, dark
}

enum NumberFormat: String {
    case indian, international
}

struct ConnectedBrokersResponse: Codable {
    let brokers: [BrokerResponse]
}

struct BrokerResponse: Codable {
    let id: String
    let broker: String
    let isActive: Bool
    let lastSynced: String

    enum CodingKeys: String, CodingKey {
        case id
        case broker
        case isActive = "is_active"
        case lastSynced = "last_synced"
    }
}

struct TwoFactorStatusResponse: Codable {
    let enabled: Bool
}

struct TOTPSetupResponse: Codable {
    let secret: String
    let qrCodeUrl: String

    enum CodingKeys: String, CodingKey {
        case secret
        case qrCodeUrl = "qr_code_url"
    }
}

struct TOTPVerifyResponse: Codable {
    let success: Bool
}

// MARK: - Notification Names

extension Notification.Name {
    static let userDidLogout = Notification.Name("userDidLogout")
}

// MARK: - String Extension for Hashing

extension String {
    func sha256Hash() -> String {
        let data = Data(self.utf8)
        var hash = [UInt8](repeating: 0, count: Int(CC_SHA256_DIGEST_LENGTH))

        data.withUnsafeBytes {
            _ = CC_SHA256($0.baseAddress, CC_LONG(data.count), &hash)
        }

        return hash.map { String(format: "%02x", $0) }.joined()
    }
}

// Import CommonCrypto for SHA256
import CommonCrypto

// MARK: - Mobile Endpoints Extension

extension MobileEndpoints {
    static var userProfile: Endpoint {
        return Endpoint(path: "/user/profile", method: .get)
    }

    static var connectedBrokers: Endpoint {
        return Endpoint(path: "/brokers/connected", method: .get)
    }

    static var twoFactorStatus: Endpoint {
        return Endpoint(path: "/auth/2fa/status", method: .get)
    }

    static var setup2FA: Endpoint {
        return Endpoint(path: "/auth/2fa/setup", method: .post)
    }

    static func verify2FA(code: String) -> Endpoint {
        return Endpoint(
            path: "/auth/2fa/verify",
            method: .post,
            body: ["code": code]
        )
    }
}

#Preview {
    SettingsView()
}
