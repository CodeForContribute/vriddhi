import SwiftUI

// MARK: - Biometric Prompt View

struct BiometricPromptView: View {
    @EnvironmentObject var authViewModel: AuthViewModel
    @State private var showPINEntry: Bool = false
    @State private var enteredPIN: String = ""

    var body: some View {
        VStack(spacing: 30) {
            Spacer()

            // App Logo
            VStack(spacing: 16) {
                Image(systemName: "chart.line.uptrend.xyaxis")
                    .font(.system(size: 60))
                    .foregroundColor(.accentColor)

                Text("Tensor Portfolio")
                    .font(.title)
                    .fontWeight(.bold)
            }

            Spacer()

            if showPINEntry {
                // PIN Entry
                PINEntryView(
                    pin: $enteredPIN,
                    title: "Enter PIN",
                    subtitle: "Enter your 6-digit PIN to continue",
                    isLocked: authViewModel.isLocked,
                    errorMessage: authViewModel.showError ? authViewModel.errorMessage : nil
                ) { pin in
                    Task {
                        let success = await authViewModel.authenticateWithPIN(pin)
                        if !success {
                            enteredPIN = ""
                        }
                    }
                }

                // Use Biometric button
                if BiometricManager.shared.isBiometricAvailable {
                    Button {
                        showPINEntry = false
                        Task {
                            await authViewModel.authenticateWithBiometric()
                        }
                    } label: {
                        HStack {
                            Image(systemName: biometricIcon)
                            Text("Use \(BiometricManager.shared.biometryTypeName)")
                        }
                        .foregroundColor(.accentColor)
                    }
                    .padding(.top, 20)
                }
            } else {
                // Biometric Button
                VStack(spacing: 20) {
                    Button {
                        Task {
                            await authViewModel.authenticateWithBiometric()
                        }
                    } label: {
                        VStack(spacing: 12) {
                            Image(systemName: biometricIcon)
                                .font(.system(size: 50))

                            Text("Tap to unlock with \(BiometricManager.shared.biometryTypeName)")
                                .font(.subheadline)
                        }
                        .foregroundColor(.accentColor)
                    }

                    // Use PIN button
                    Button {
                        showPINEntry = true
                    } label: {
                        Text("Use PIN instead")
                            .foregroundColor(.secondary)
                    }
                }
            }

            Spacer()

            // Logout button
            Button {
                Task {
                    await authViewModel.logout()
                }
            } label: {
                Text("Sign out")
                    .foregroundColor(.red)
            }
            .padding(.bottom, 30)
        }
        .padding()
        .onAppear {
            // Auto-trigger biometric if available
            if BiometricManager.shared.isBiometricAvailable {
                Task {
                    try? await Task.sleep(nanoseconds: 500_000_000) // 0.5s delay
                    await authViewModel.authenticateWithBiometric()
                }
            } else {
                showPINEntry = true
            }
        }
        .alert("Error", isPresented: $authViewModel.showError) {
            Button("OK", role: .cancel) {
                authViewModel.showError = false
            }
        } message: {
            Text(authViewModel.errorMessage ?? "An error occurred")
        }
    }

    private var biometricIcon: String {
        switch BiometricManager.shared.biometryType {
        case .faceID:
            return "faceid"
        case .touchID:
            return "touchid"
        default:
            return "lock.shield"
        }
    }
}

// MARK: - PIN Entry View

struct PINEntryView: View {
    @Binding var pin: String
    let title: String
    let subtitle: String
    var isLocked: Bool = false
    var errorMessage: String?
    let onComplete: (String) -> Void

    private let pinLength = Constants.App.pinLength

    var body: some View {
        VStack(spacing: 20) {
            // Title
            VStack(spacing: 8) {
                Text(title)
                    .font(.title2)
                    .fontWeight(.semibold)

                Text(subtitle)
                    .font(.subheadline)
                    .foregroundColor(.secondary)
            }

            // PIN Dots
            HStack(spacing: 16) {
                ForEach(0..<pinLength, id: \.self) { index in
                    Circle()
                        .fill(index < pin.count ? Color.accentColor : Color(.systemGray4))
                        .frame(width: 14, height: 14)
                        .scaleEffect(index < pin.count ? 1.2 : 1.0)
                        .animation(.spring(response: 0.2), value: pin.count)
                }
            }
            .padding(.vertical, 20)

            // Error message
            if let errorMessage = errorMessage {
                Text(errorMessage)
                    .font(.caption)
                    .foregroundColor(.red)
                    .multilineTextAlignment(.center)
            }

            // Number Pad
            NumberPad(pin: $pin, isDisabled: isLocked) { enteredPIN in
                if enteredPIN.count == pinLength {
                    onComplete(enteredPIN)
                }
            }
        }
    }
}

// MARK: - Number Pad

struct NumberPad: View {
    @Binding var pin: String
    var isDisabled: Bool = false
    let onPINChanged: (String) -> Void

    private let numbers = [
        ["1", "2", "3"],
        ["4", "5", "6"],
        ["7", "8", "9"],
        ["", "0", "delete"]
    ]

    var body: some View {
        VStack(spacing: 12) {
            ForEach(numbers, id: \.self) { row in
                HStack(spacing: 24) {
                    ForEach(row, id: \.self) { key in
                        NumberPadButton(key: key, isDisabled: isDisabled) {
                            handleKeyPress(key)
                        }
                    }
                }
            }
        }
    }

    private func handleKeyPress(_ key: String) {
        guard !isDisabled else { return }

        if key == "delete" {
            if !pin.isEmpty {
                pin.removeLast()
            }
        } else if !key.isEmpty && pin.count < Constants.App.pinLength {
            pin += key
        }

        onPINChanged(pin)
    }
}

struct NumberPadButton: View {
    let key: String
    var isDisabled: Bool = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Group {
                if key == "delete" {
                    Image(systemName: "delete.left")
                        .font(.title2)
                } else if key.isEmpty {
                    Color.clear
                } else {
                    Text(key)
                        .font(.title)
                        .fontWeight(.medium)
                }
            }
            .frame(width: 75, height: 75)
            .background(key.isEmpty ? Color.clear : Color(.systemGray5))
            .foregroundColor(isDisabled ? .secondary : .primary)
            .cornerRadius(37.5)
        }
        .disabled(isDisabled || key.isEmpty)
    }
}

// MARK: - Previews

#Preview("Biometric") {
    BiometricPromptView()
        .environmentObject(AuthViewModel())
}

#Preview("PIN Entry") {
    PINEntryView(
        pin: .constant("123"),
        title: "Enter PIN",
        subtitle: "Enter your 6-digit PIN",
        isLocked: false,
        errorMessage: nil
    ) { _ in }
}
