import SwiftUI

// MARK: - Auth Flow View

struct AuthFlowView: View {
    @EnvironmentObject var authViewModel: AuthViewModel
    @State private var selectedTab: AuthTab = .login

    enum AuthTab: Int {
        case login = 0
        case register = 1
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Header
                VStack(spacing: 8) {
                    Image(systemName: "chart.line.uptrend.xyaxis")
                        .font(.system(size: 50))
                        .foregroundColor(.accentColor)

                    Text("Tensor Portfolio")
                        .font(.title)
                        .fontWeight(.bold)

                    Text("Optimize your investments with AI")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
                .padding(.top, 40)
                .padding(.bottom, 30)

                // Tab Picker
                Picker("", selection: $selectedTab) {
                    Text("Login").tag(AuthTab.login)
                    Text("Sign Up").tag(AuthTab.register)
                }
                .pickerStyle(.segmented)
                .padding(.horizontal)

                // Content
                TabView(selection: $selectedTab) {
                    LoginView()
                        .tag(AuthTab.login)

                    RegisterView()
                        .tag(AuthTab.register)
                }
                .tabViewStyle(.page(indexDisplayMode: .never))

                Spacer()
            }
            .background(Color(.systemGroupedBackground))
            .alert("Error", isPresented: $authViewModel.showError) {
                Button("OK", role: .cancel) {}
            } message: {
                Text(authViewModel.errorMessage ?? "An error occurred")
            }
        }
    }
}

// MARK: - Login View

struct LoginView: View {
    @EnvironmentObject var authViewModel: AuthViewModel
    @State private var showPassword: Bool = false
    @FocusState private var focusedField: Field?

    enum Field {
        case email, password
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                // Email Field
                VStack(alignment: .leading, spacing: 6) {
                    Text("Email")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    HStack {
                        Image(systemName: "envelope")
                            .foregroundColor(.secondary)

                        TextField("Enter your email", text: $authViewModel.email)
                            .keyboardType(.emailAddress)
                            .textContentType(.emailAddress)
                            .autocapitalization(.none)
                            .autocorrectionDisabled()
                            .focused($focusedField, equals: .email)
                    }
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)
                    .overlay(
                        RoundedRectangle(cornerRadius: 12)
                            .stroke(focusedField == .email ? Color.accentColor : Color.clear, lineWidth: 2)
                    )
                }

                // Password Field
                VStack(alignment: .leading, spacing: 6) {
                    Text("Password")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    HStack {
                        Image(systemName: "lock")
                            .foregroundColor(.secondary)

                        if showPassword {
                            TextField("Enter your password", text: $authViewModel.password)
                                .textContentType(.password)
                                .autocapitalization(.none)
                                .focused($focusedField, equals: .password)
                        } else {
                            SecureField("Enter your password", text: $authViewModel.password)
                                .textContentType(.password)
                                .focused($focusedField, equals: .password)
                        }

                        Button(action: { showPassword.toggle() }) {
                            Image(systemName: showPassword ? "eye.slash" : "eye")
                                .foregroundColor(.secondary)
                        }
                    }
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)
                    .overlay(
                        RoundedRectangle(cornerRadius: 12)
                            .stroke(focusedField == .password ? Color.accentColor : Color.clear, lineWidth: 2)
                    )
                }

                // Forgot Password Link
                HStack {
                    Spacer()
                    Button("Forgot Password?") {
                        // TODO: Navigate to forgot password
                    }
                    .font(.subheadline)
                }

                // Login Button
                Button {
                    Task {
                        await authViewModel.login()
                    }
                } label: {
                    HStack {
                        if authViewModel.isLoading {
                            ProgressView()
                                .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        } else {
                            Text("Login")
                                .fontWeight(.semibold)
                        }
                    }
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(Color.accentColor)
                    .foregroundColor(.white)
                    .cornerRadius(12)
                }
                .disabled(authViewModel.isLoading)

                // Demo Account
                Button {
                    authViewModel.email = "demo@tensorportfolio.com"
                    authViewModel.password = "Demo@123!"
                    Task {
                        await authViewModel.login()
                    }
                } label: {
                    Text("Try Demo Account")
                        .font(.subheadline)
                        .foregroundColor(.accentColor)
                }
                .padding(.top, 10)
            }
            .padding()
        }
        .onSubmit {
            switch focusedField {
            case .email:
                focusedField = .password
            case .password:
                Task { await authViewModel.login() }
            case .none:
                break
            }
        }
    }
}

// MARK: - Register View

struct RegisterView: View {
    @EnvironmentObject var authViewModel: AuthViewModel
    @State private var showPassword: Bool = false
    @FocusState private var focusedField: Field?

    enum Field {
        case fullName, email, phone, password, confirmPassword
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                // Full Name
                InputField(
                    title: "Full Name",
                    placeholder: "Enter your full name",
                    text: $authViewModel.registerFullName,
                    icon: "person",
                    keyboardType: .default,
                    textContentType: .name
                )

                // Email
                InputField(
                    title: "Email",
                    placeholder: "Enter your email",
                    text: $authViewModel.registerEmail,
                    icon: "envelope",
                    keyboardType: .emailAddress,
                    textContentType: .emailAddress
                )

                // Phone (Optional)
                InputField(
                    title: "Phone (Optional)",
                    placeholder: "+91 9876543210",
                    text: $authViewModel.registerPhone,
                    icon: "phone",
                    keyboardType: .phonePad,
                    textContentType: .telephoneNumber
                )

                // Password
                VStack(alignment: .leading, spacing: 6) {
                    Text("Password")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    HStack {
                        Image(systemName: "lock")
                            .foregroundColor(.secondary)

                        if showPassword {
                            TextField("Create a strong password", text: $authViewModel.registerPassword)
                                .textContentType(.newPassword)
                                .autocapitalization(.none)
                        } else {
                            SecureField("Create a strong password", text: $authViewModel.registerPassword)
                                .textContentType(.newPassword)
                        }

                        Button(action: { showPassword.toggle() }) {
                            Image(systemName: showPassword ? "eye.slash" : "eye")
                                .foregroundColor(.secondary)
                        }
                    }
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)

                    // Password requirements
                    PasswordRequirementsView(password: authViewModel.registerPassword)
                }

                // Confirm Password
                VStack(alignment: .leading, spacing: 6) {
                    Text("Confirm Password")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    HStack {
                        Image(systemName: "lock")
                            .foregroundColor(.secondary)

                        SecureField("Confirm your password", text: $authViewModel.registerConfirmPassword)
                            .textContentType(.newPassword)

                        if !authViewModel.registerConfirmPassword.isEmpty {
                            Image(systemName: authViewModel.registerPassword == authViewModel.registerConfirmPassword ? "checkmark.circle.fill" : "xmark.circle.fill")
                                .foregroundColor(authViewModel.registerPassword == authViewModel.registerConfirmPassword ? .green : .red)
                        }
                    }
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)
                }

                // Terms
                Text("By signing up, you agree to our Terms of Service and Privacy Policy")
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
                    .padding(.top, 8)

                // Register Button
                Button {
                    Task {
                        await authViewModel.register()
                    }
                } label: {
                    HStack {
                        if authViewModel.isLoading {
                            ProgressView()
                                .progressViewStyle(CircularProgressViewStyle(tint: .white))
                        } else {
                            Text("Create Account")
                                .fontWeight(.semibold)
                        }
                    }
                    .frame(maxWidth: .infinity)
                    .padding()
                    .background(Color.accentColor)
                    .foregroundColor(.white)
                    .cornerRadius(12)
                }
                .disabled(authViewModel.isLoading)
            }
            .padding()
        }
    }
}

// MARK: - Input Field Component

struct InputField: View {
    let title: String
    let placeholder: String
    @Binding var text: String
    let icon: String
    var keyboardType: UIKeyboardType = .default
    var textContentType: UITextContentType?
    var isSecure: Bool = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.subheadline)
                .foregroundColor(.secondary)

            HStack {
                Image(systemName: icon)
                    .foregroundColor(.secondary)

                if isSecure {
                    SecureField(placeholder, text: $text)
                        .textContentType(textContentType)
                } else {
                    TextField(placeholder, text: $text)
                        .keyboardType(keyboardType)
                        .textContentType(textContentType)
                        .autocapitalization(keyboardType == .emailAddress ? .none : .words)
                        .autocorrectionDisabled(keyboardType == .emailAddress)
                }
            }
            .padding()
            .background(Color(.systemBackground))
            .cornerRadius(12)
        }
    }
}

// MARK: - Password Requirements View

struct PasswordRequirementsView: View {
    let password: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            RequirementRow(text: "At least 8 characters", isMet: password.count >= 8)
            RequirementRow(text: "Uppercase letter", isMet: password.range(of: "[A-Z]", options: .regularExpression) != nil)
            RequirementRow(text: "Lowercase letter", isMet: password.range(of: "[a-z]", options: .regularExpression) != nil)
            RequirementRow(text: "Number", isMet: password.range(of: "[0-9]", options: .regularExpression) != nil)
            RequirementRow(text: "Special character", isMet: password.range(of: "[!@#$%^&*(),.?\":{}|<>]", options: .regularExpression) != nil)
        }
        .font(.caption)
    }
}

struct RequirementRow: View {
    let text: String
    let isMet: Bool

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: isMet ? "checkmark.circle.fill" : "circle")
                .foregroundColor(isMet ? .green : .secondary)

            Text(text)
                .foregroundColor(isMet ? .primary : .secondary)
        }
    }
}

// MARK: - Previews

#Preview("Login") {
    AuthFlowView()
        .environmentObject(AuthViewModel())
}
