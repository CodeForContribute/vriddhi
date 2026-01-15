import SwiftUI

// MARK: - Main Tab View

struct MainTabView: View {
    @EnvironmentObject var appState: AppState
    @EnvironmentObject var authViewModel: AuthViewModel

    var body: some View {
        TabView(selection: $appState.selectedTab) {
            // Dashboard Tab
            NavigationStack {
                DashboardView()
            }
            .tabItem {
                Label("Dashboard", systemImage: "house")
            }
            .tag(AppState.Tab.dashboard)

            // Portfolio Tab
            NavigationStack {
                PortfolioView()
            }
            .tabItem {
                Label("Portfolio", systemImage: "chart.pie")
            }
            .tag(AppState.Tab.portfolio)

            // Optimize Tab
            NavigationStack {
                OptimizeView()
            }
            .tabItem {
                Label("Optimize", systemImage: "wand.and.stars")
            }
            .tag(AppState.Tab.optimize)

            // Analyze Tab
            NavigationStack {
                AnalyzeView()
            }
            .tabItem {
                Label("Analyze", systemImage: "chart.xyaxis.line")
            }
            .tag(AppState.Tab.analyze)

            // Settings Tab
            NavigationStack {
                SettingsView()
            }
            .tabItem {
                Label("Settings", systemImage: "gearshape")
            }
            .tag(AppState.Tab.settings)
        }
        .tint(.accentColor)
        .onAppear {
            // Fetch user profile and KYC status
            Task {
                await authViewModel.fetchUserProfile()
                await authViewModel.fetchKYCStatus()
            }
        }
    }
}

// MARK: - Placeholder Views

struct DashboardView: View {
    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                // Portfolio Summary Card
                VStack(alignment: .leading, spacing: 12) {
                    Text("Total Portfolio Value")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    Text("12,50,000")
                        .font(.system(size: 32, weight: .bold))

                    HStack {
                        Image(systemName: "arrow.up.right")
                        Text("+2,50,000 (25.0%)")
                    }
                    .font(.subheadline)
                    .foregroundColor(.green)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
                .background(Color(.systemBackground))
                .cornerRadius(16)

                // Day P&L Card
                HStack(spacing: 16) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Today's P&L")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text("+12,500")
                            .font(.headline)
                            .foregroundColor(.green)

                        Text("+1.01%")
                            .font(.caption)
                            .foregroundColor(.green)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)

                    VStack(alignment: .leading, spacing: 4) {
                        Text("Holdings")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text("15")
                            .font(.headline)

                        Text("stocks")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(Color(.systemBackground))
                    .cornerRadius(12)
                }

                // Market Regime
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Market Regime")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text("Bull Market - Low Volatility")
                            .font(.subheadline)
                            .fontWeight(.medium)
                    }

                    Spacer()

                    Circle()
                        .fill(Color.green)
                        .frame(width: 12, height: 12)
                }
                .padding()
                .background(Color(.systemBackground))
                .cornerRadius(12)

                // Quick Actions
                VStack(alignment: .leading, spacing: 12) {
                    Text("Quick Actions")
                        .font(.headline)

                    HStack(spacing: 12) {
                        QuickActionButton(icon: "plus", title: "Add Stock", color: .blue)
                        QuickActionButton(icon: "arrow.triangle.2.circlepath", title: "Sync", color: .green)
                        QuickActionButton(icon: "wand.and.stars", title: "Optimize", color: .purple)
                    }
                }
                .padding()
                .background(Color(.systemBackground))
                .cornerRadius(12)
            }
            .padding()
        }
        .background(Color(.systemGroupedBackground))
        .navigationTitle("Dashboard")
    }
}

struct QuickActionButton: View {
    let icon: String
    let title: String
    let color: Color

    var body: some View {
        VStack(spacing: 8) {
            Image(systemName: icon)
                .font(.title2)
                .foregroundColor(.white)
                .frame(width: 50, height: 50)
                .background(color)
                .cornerRadius(12)

            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity)
    }
}

struct PortfolioView: View {
    var body: some View {
        List {
            Section("Holdings") {
                ForEach(0..<5) { _ in
                    HoldingRow()
                }
            }
        }
        .navigationTitle("Portfolio")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button(action: {}) {
                    Image(systemName: "plus")
                }
            }
        }
    }
}

struct HoldingRow: View {
    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text("RELIANCE")
                    .font(.headline)
                Text("Reliance Industries Ltd")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                Text("1,45,000")
                    .font(.headline)

                HStack(spacing: 2) {
                    Image(systemName: "arrow.up.right")
                    Text("+28.3%")
                }
                .font(.caption)
                .foregroundColor(.green)
            }
        }
        .padding(.vertical, 4)
    }
}

struct OptimizeView: View {
    var body: some View {
        VStack {
            Text("Portfolio Optimization")
                .font(.headline)
            Text("Coming soon...")
                .foregroundColor(.secondary)
        }
        .navigationTitle("Optimize")
    }
}

struct AnalyzeView: View {
    var body: some View {
        VStack {
            Text("Risk Analytics")
                .font(.headline)
            Text("Coming soon...")
                .foregroundColor(.secondary)
        }
        .navigationTitle("Analyze")
    }
}

struct SettingsView: View {
    @EnvironmentObject var authViewModel: AuthViewModel
    @EnvironmentObject var appState: AppState

    var body: some View {
        List {
            Section("Profile") {
                HStack {
                    Image(systemName: "person.circle.fill")
                        .font(.largeTitle)
                        .foregroundColor(.accentColor)

                    VStack(alignment: .leading) {
                        Text(authViewModel.user?.fullName ?? "User")
                            .font(.headline)
                        Text(authViewModel.user?.email ?? "")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                NavigationLink("Edit Profile") {
                    Text("Edit Profile")
                }
            }

            Section("Connected Brokers") {
                ForEach(Constants.Broker.allCases, id: \.rawValue) { broker in
                    HStack {
                        Text(broker.displayName)
                        Spacer()
                        Text("Not Connected")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
            }

            Section("Security") {
                NavigationLink("Change PIN") {
                    Text("Change PIN")
                }

                Toggle("Face ID", isOn: .constant(true))

                NavigationLink("Two-Factor Authentication") {
                    Text("2FA Settings")
                }
            }

            Section("Preferences") {
                Toggle("Dark Mode", isOn: $appState.isDarkMode)
            }

            Section {
                Button("Sign Out", role: .destructive) {
                    Task {
                        await authViewModel.logout()
                    }
                }
            }

            Section {
                HStack {
                    Spacer()
                    VStack(spacing: 4) {
                        Text("Tensor Portfolio")
                            .font(.caption)
                        Text("Version \(Constants.App.appVersion) (\(Constants.App.buildNumber))")
                            .font(.caption2)
                            .foregroundColor(.secondary)
                    }
                    Spacer()
                }
            }
        }
        .navigationTitle("Settings")
    }
}

// MARK: - Previews

#Preview {
    MainTabView()
        .environmentObject(AppState())
        .environmentObject(AuthViewModel())
}
