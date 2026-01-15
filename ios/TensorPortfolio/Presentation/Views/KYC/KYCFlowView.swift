import SwiftUI

struct KYCFlowView: View {
    @StateObject private var viewModel = KYCViewModel()
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Progress Header
                KYCProgressHeader(currentStep: viewModel.currentStep)

                // Content
                ScrollView {
                    VStack(spacing: 24) {
                        switch viewModel.currentStep {
                        case .email:
                            EmailVerificationStep(viewModel: viewModel)
                        case .phone:
                            PhoneVerificationStep(viewModel: viewModel)
                        case .pan:
                            PANVerificationStep(viewModel: viewModel)
                        case .complete:
                            KYCCompleteStep(viewModel: viewModel)
                        }
                    }
                    .padding(20)
                }
            }
            .navigationTitle("Verify Identity")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
            .alert("Error", isPresented: .constant(viewModel.errorMessage != nil)) {
                Button("OK") {
                    viewModel.clearError()
                }
            } message: {
                Text(viewModel.errorMessage ?? "")
            }
        }
        .task {
            await viewModel.loadKYCStatus()
        }
    }
}

// MARK: - Progress Header

struct KYCProgressHeader: View {
    let currentStep: KYCStep

    var body: some View {
        VStack(spacing: 12) {
            HStack(spacing: 0) {
                ForEach(KYCStep.allCases.dropLast(), id: \.self) { step in
                    StepIndicator(
                        step: step,
                        isActive: step == currentStep,
                        isCompleted: step.rawValue < currentStep.rawValue
                    )

                    if step != .pan {
                        StepConnector(isCompleted: step.rawValue < currentStep.rawValue)
                    }
                }
            }
            .padding(.horizontal, 20)

            Text(currentStep.description)
                .font(.subheadline)
                .foregroundColor(.secondary)
        }
        .padding(.vertical, 16)
        .background(Color(.systemBackground))
    }
}

struct StepIndicator: View {
    let step: KYCStep
    let isActive: Bool
    let isCompleted: Bool

    var backgroundColor: Color {
        if isCompleted {
            return .green
        } else if isActive {
            return .accentColor
        } else {
            return Color(.systemGray4)
        }
    }

    var body: some View {
        VStack(spacing: 4) {
            ZStack {
                Circle()
                    .fill(backgroundColor)
                    .frame(width: 36, height: 36)

                if isCompleted {
                    Image(systemName: "checkmark")
                        .font(.caption)
                        .fontWeight(.bold)
                        .foregroundColor(.white)
                } else {
                    Text("\(step.stepNumber)")
                        .font(.caption)
                        .fontWeight(.bold)
                        .foregroundColor(.white)
                }
            }

            Text(step.title)
                .font(.caption2)
                .foregroundColor(isActive ? .primary : .secondary)
        }
    }
}

struct StepConnector: View {
    let isCompleted: Bool

    var body: some View {
        Rectangle()
            .fill(isCompleted ? Color.green : Color(.systemGray4))
            .frame(height: 3)
            .frame(maxWidth: .infinity)
            .padding(.bottom, 20)
    }
}

// MARK: - Email Verification Step

struct EmailVerificationStep: View {
    @ObservedObject var viewModel: KYCViewModel
    @State private var email = ""
    @State private var otp = ""
    @State private var otpSent = false
    @FocusState private var focusedField: Field?

    enum Field {
        case email, otp
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            // Header
            VStack(alignment: .leading, spacing: 8) {
                Text("Verify Your Email")
                    .font(.title2)
                    .fontWeight(.bold)

                Text("We'll send you a 6-digit code to verify your email address")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }

            // Email Input
            VStack(alignment: .leading, spacing: 8) {
                Text("Email Address")
                    .font(.subheadline)
                    .fontWeight(.medium)

                HStack {
                    Image(systemName: "envelope")
                        .foregroundColor(.secondary)

                    TextField("your@email.com", text: $email)
                        .keyboardType(.emailAddress)
                        .textContentType(.emailAddress)
                        .autocapitalization(.none)
                        .disabled(otpSent)
                        .focused($focusedField, equals: .email)
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemGray6))
                )
            }

            if otpSent {
                // OTP Input
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("Enter OTP")
                            .font(.subheadline)
                            .fontWeight(.medium)

                        Spacer()

                        Button("Resend") {
                            Task { await viewModel.sendEmailOTP(email: email) }
                        }
                        .font(.subheadline)
                        .disabled(viewModel.isLoading)
                    }

                    OTPInputField(otp: $otp)
                        .focused($focusedField, equals: .otp)
                }
            }

            Spacer()

            // Action Button
            Button {
                Task {
                    if otpSent {
                        if await viewModel.verifyEmailOTP(email: email, otp: otp) {
                            // Move to next step
                        }
                    } else {
                        if await viewModel.sendEmailOTP(email: email) {
                            otpSent = true
                            focusedField = .otp
                        }
                    }
                }
            } label: {
                if viewModel.isLoading {
                    ProgressView()
                        .progressViewStyle(.circular)
                        .frame(maxWidth: .infinity)
                } else {
                    Text(otpSent ? "Verify Email" : "Send OTP")
                        .fontWeight(.semibold)
                        .frame(maxWidth: .infinity)
                }
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
            .disabled(otpSent ? otp.count != 6 : email.isEmpty || !email.contains("@"))
        }
    }
}

// MARK: - Phone Verification Step

struct PhoneVerificationStep: View {
    @ObservedObject var viewModel: KYCViewModel
    @State private var phone = ""
    @State private var otp = ""
    @State private var otpSent = false
    @FocusState private var focusedField: Field?

    enum Field {
        case phone, otp
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            // Header
            VStack(alignment: .leading, spacing: 8) {
                Text("Verify Your Phone")
                    .font(.title2)
                    .fontWeight(.bold)

                Text("Enter your Indian mobile number to receive a verification code")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }

            // Phone Input
            VStack(alignment: .leading, spacing: 8) {
                Text("Mobile Number")
                    .font(.subheadline)
                    .fontWeight(.medium)

                HStack {
                    Text("+91")
                        .foregroundColor(.secondary)
                        .padding(.leading, 4)

                    Divider()
                        .frame(height: 24)

                    TextField("9876543210", text: $phone)
                        .keyboardType(.phonePad)
                        .textContentType(.telephoneNumber)
                        .disabled(otpSent)
                        .focused($focusedField, equals: .phone)
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemGray6))
                )
            }

            if otpSent {
                // OTP Input
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("Enter OTP")
                            .font(.subheadline)
                            .fontWeight(.medium)

                        Spacer()

                        Button("Resend") {
                            Task { await viewModel.sendPhoneOTP(phone: phone) }
                        }
                        .font(.subheadline)
                        .disabled(viewModel.isLoading)
                    }

                    OTPInputField(otp: $otp)
                        .focused($focusedField, equals: .otp)
                }
            }

            Spacer()

            // Action Button
            Button {
                Task {
                    if otpSent {
                        if await viewModel.verifyPhoneOTP(phone: phone, otp: otp) {
                            // Move to next step
                        }
                    } else {
                        if await viewModel.sendPhoneOTP(phone: phone) {
                            otpSent = true
                            focusedField = .otp
                        }
                    }
                }
            } label: {
                if viewModel.isLoading {
                    ProgressView()
                        .progressViewStyle(.circular)
                        .frame(maxWidth: .infinity)
                } else {
                    Text(otpSent ? "Verify Phone" : "Send OTP")
                        .fontWeight(.semibold)
                        .frame(maxWidth: .infinity)
                }
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
            .disabled(otpSent ? otp.count != 6 : phone.count != 10)
        }
    }
}

// MARK: - PAN Verification Step

struct PANVerificationStep: View {
    @ObservedObject var viewModel: KYCViewModel
    @State private var pan = ""

    var isValidPAN: Bool {
        let panRegex = "^[A-Z]{5}[0-9]{4}[A-Z]{1}$"
        return pan.range(of: panRegex, options: .regularExpression) != nil
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            // Header
            VStack(alignment: .leading, spacing: 8) {
                Text("Verify PAN Card")
                    .font(.title2)
                    .fontWeight(.bold)

                Text("Enter your PAN number for tax compliance and trading eligibility")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }

            // PAN Input
            VStack(alignment: .leading, spacing: 8) {
                Text("PAN Number")
                    .font(.subheadline)
                    .fontWeight(.medium)

                HStack {
                    Image(systemName: "creditcard")
                        .foregroundColor(.secondary)

                    TextField("ABCDE1234F", text: $pan)
                        .textContentType(.name)
                        .autocapitalization(.allCharacters)
                        .onChange(of: pan) { _, newValue in
                            pan = String(newValue.uppercased().prefix(10))
                        }
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemGray6))
                )

                // Validation hint
                if !pan.isEmpty && !isValidPAN {
                    HStack {
                        Image(systemName: "exclamationmark.triangle")
                        Text("Format: ABCDE1234F")
                    }
                    .font(.caption)
                    .foregroundColor(.orange)
                }
            }

            // Info Card
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 8) {
                    Image(systemName: "lock.shield")
                        .foregroundColor(.green)
                    Text("Your data is secure")
                        .font(.subheadline)
                        .fontWeight(.medium)
                }

                Text("We verify your PAN format locally. Your PAN details are encrypted and used only for tax calculations and regulatory compliance.")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
            .padding()
            .background(
                RoundedRectangle(cornerRadius: 12)
                    .fill(Color.green.opacity(0.1))
            )

            Spacer()

            // Action Button
            Button {
                Task {
                    await viewModel.verifyPAN(pan: pan)
                }
            } label: {
                if viewModel.isLoading {
                    ProgressView()
                        .progressViewStyle(.circular)
                        .frame(maxWidth: .infinity)
                } else {
                    Text("Verify PAN")
                        .fontWeight(.semibold)
                        .frame(maxWidth: .infinity)
                }
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
            .disabled(!isValidPAN || viewModel.isLoading)
        }
    }
}

// MARK: - KYC Complete Step

struct KYCCompleteStep: View {
    @ObservedObject var viewModel: KYCViewModel
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        VStack(spacing: 32) {
            Spacer()

            // Success Icon
            ZStack {
                Circle()
                    .fill(Color.green.opacity(0.15))
                    .frame(width: 120, height: 120)

                Image(systemName: "checkmark.shield.fill")
                    .font(.system(size: 60))
                    .foregroundColor(.green)
            }

            // Text
            VStack(spacing: 8) {
                Text("Verification Complete!")
                    .font(.title)
                    .fontWeight(.bold)

                Text("Your identity has been verified. You can now trade and access all features.")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
            }

            // Summary Card
            VStack(spacing: 16) {
                KYCStatusRow(icon: "envelope.fill", title: "Email", status: "Verified", isVerified: true)
                Divider()
                KYCStatusRow(icon: "phone.fill", title: "Phone", status: "Verified", isVerified: true)
                Divider()
                KYCStatusRow(icon: "creditcard.fill", title: "PAN", status: "Verified", isVerified: true)
            }
            .padding()
            .background(
                RoundedRectangle(cornerRadius: 12)
                    .fill(Color(.systemBackground))
                    .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
            )

            Spacer()

            // Done Button
            Button {
                dismiss()
            } label: {
                Text("Continue to App")
                    .fontWeight(.semibold)
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.large)
        }
    }
}

struct KYCStatusRow: View {
    let icon: String
    let title: String
    let status: String
    let isVerified: Bool

    var body: some View {
        HStack {
            Image(systemName: icon)
                .foregroundColor(.accentColor)
                .frame(width: 24)

            Text(title)
                .font(.subheadline)

            Spacer()

            HStack(spacing: 4) {
                if isVerified {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundColor(.green)
                }
                Text(status)
                    .font(.subheadline)
                    .foregroundColor(isVerified ? .green : .secondary)
            }
        }
    }
}

// MARK: - OTP Input Field

struct OTPInputField: View {
    @Binding var otp: String
    let length: Int = 6

    var body: some View {
        HStack(spacing: 8) {
            ForEach(0..<length, id: \.self) { index in
                OTPDigitBox(
                    digit: getDigit(at: index),
                    isFocused: otp.count == index
                )
            }
        }
        .overlay(
            TextField("", text: $otp)
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
                .opacity(0.01)
                .onChange(of: otp) { _, newValue in
                    otp = String(newValue.filter { $0.isNumber }.prefix(length))
                }
        )
    }

    private func getDigit(at index: Int) -> String {
        guard index < otp.count else { return "" }
        return String(otp[otp.index(otp.startIndex, offsetBy: index)])
    }
}

struct OTPDigitBox: View {
    let digit: String
    let isFocused: Bool

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 8)
                .stroke(isFocused ? Color.accentColor : Color(.systemGray4), lineWidth: isFocused ? 2 : 1)
                .frame(width: 48, height: 56)
                .background(
                    RoundedRectangle(cornerRadius: 8)
                        .fill(Color(.systemGray6))
                )

            Text(digit)
                .font(.title2)
                .fontWeight(.semibold)
        }
    }
}

// MARK: - View Model

@MainActor
class KYCViewModel: ObservableObject {
    @Published var currentStep: KYCStep = .email
    @Published var isLoading = false
    @Published var errorMessage: String?
    @Published var kycStatus: KYCStatus?

    private let apiClient = APIClient.shared

    func loadKYCStatus() async {
        do {
            let endpoint = MobileEndpoints.kycStatus
            let status = try await apiClient.request(endpoint: endpoint, responseType: KYCStatus.self)
            kycStatus = status

            // Determine current step based on status
            if !status.emailVerified {
                currentStep = .email
            } else if !status.phoneVerified {
                currentStep = .phone
            } else if !status.panVerified {
                currentStep = .pan
            } else {
                currentStep = .complete
            }
        } catch {
            print("Failed to load KYC status: \(error)")
        }
    }

    func sendEmailOTP(email: String) async -> Bool {
        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.sendEmailOTP(email: email)
            _ = try await apiClient.request(endpoint: endpoint, responseType: OTPResponse.self)
            isLoading = false
            return true
        } catch {
            isLoading = false
            errorMessage = error.localizedDescription
            return false
        }
    }

    func verifyEmailOTP(email: String, otp: String) async -> Bool {
        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.verifyEmailOTP(email: email, otp: otp)
            let response = try await apiClient.request(endpoint: endpoint, responseType: OTPVerifyResponse.self)

            if response.verified {
                currentStep = .phone
                isLoading = false
                return true
            } else {
                isLoading = false
                errorMessage = "Invalid OTP. Please try again."
                return false
            }
        } catch {
            isLoading = false
            errorMessage = error.localizedDescription
            return false
        }
    }

    func sendPhoneOTP(phone: String) async -> Bool {
        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.sendPhoneOTP(phone: "+91\(phone)")
            _ = try await apiClient.request(endpoint: endpoint, responseType: OTPResponse.self)
            isLoading = false
            return true
        } catch {
            isLoading = false
            errorMessage = error.localizedDescription
            return false
        }
    }

    func verifyPhoneOTP(phone: String, otp: String) async -> Bool {
        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.verifyPhoneOTP(phone: "+91\(phone)", otp: otp)
            let response = try await apiClient.request(endpoint: endpoint, responseType: OTPVerifyResponse.self)

            if response.verified {
                currentStep = .pan
                isLoading = false
                return true
            } else {
                isLoading = false
                errorMessage = "Invalid OTP. Please try again."
                return false
            }
        } catch {
            isLoading = false
            errorMessage = error.localizedDescription
            return false
        }
    }

    func verifyPAN(pan: String) async {
        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.verifyPAN(pan: pan)
            let response = try await apiClient.request(endpoint: endpoint, responseType: PANVerifyResponse.self)

            if response.isValid {
                currentStep = .complete
            } else {
                errorMessage = "Invalid PAN. Please check and try again."
            }
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func clearError() {
        errorMessage = nil
    }
}

// MARK: - Supporting Types

enum KYCStep: Int, CaseIterable {
    case email = 0
    case phone = 1
    case pan = 2
    case complete = 3

    var title: String {
        switch self {
        case .email: return "Email"
        case .phone: return "Phone"
        case .pan: return "PAN"
        case .complete: return "Done"
        }
    }

    var stepNumber: Int {
        return rawValue + 1
    }

    var description: String {
        switch self {
        case .email: return "Step 1: Verify your email address"
        case .phone: return "Step 2: Verify your phone number"
        case .pan: return "Step 3: Verify your PAN card"
        case .complete: return "Verification complete!"
        }
    }
}

struct KYCStatus: Codable {
    let emailVerified: Bool
    let phoneVerified: Bool
    let panVerified: Bool
    let kycLevel: String
    let canTrade: Bool

    enum CodingKeys: String, CodingKey {
        case emailVerified = "email_verified"
        case phoneVerified = "phone_verified"
        case panVerified = "pan_verified"
        case kycLevel = "kyc_level"
        case canTrade = "can_trade"
    }
}

struct OTPResponse: Codable {
    let message: String
    let expiresIn: Int

    enum CodingKeys: String, CodingKey {
        case message
        case expiresIn = "expires_in"
    }
}

struct OTPVerifyResponse: Codable {
    let verified: Bool
}

struct PANVerifyResponse: Codable {
    let isValid: Bool
    let panMasked: String
    let holderType: String

    enum CodingKeys: String, CodingKey {
        case isValid = "is_valid"
        case panMasked = "pan_masked"
        case holderType = "holder_type"
    }
}

#Preview {
    KYCFlowView()
}
