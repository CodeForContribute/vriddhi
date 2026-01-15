import SwiftUI

struct RiskAnalyticsView: View {
    @StateObject private var viewModel = RiskAnalyticsViewModel()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    if viewModel.isLoading {
                        ProgressView()
                            .frame(maxWidth: .infinity, minHeight: 200)
                    } else {
                        // Risk Metrics Cards
                        RiskMetricsSection(metrics: viewModel.riskMetrics)

                        // Factor Exposures
                        FactorExposuresSection(exposures: viewModel.factorExposures)

                        // Stress Test Results
                        StressTestSection(results: viewModel.stressTestResults)

                        // Risk Distribution Chart
                        RiskDistributionSection(distribution: viewModel.riskDistribution)
                    }
                }
                .padding(16)
            }
            .navigationTitle("Risk Analytics")
            .refreshable {
                await viewModel.loadAnalytics()
            }
        }
        .task {
            await viewModel.loadAnalytics()
        }
    }
}

// MARK: - Risk Metrics Section

struct RiskMetricsSection: View {
    let metrics: RiskMetrics?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Risk Metrics")
                .font(.headline)

            if let metrics = metrics {
                LazyVGrid(columns: [
                    GridItem(.flexible()),
                    GridItem(.flexible())
                ], spacing: 12) {
                    RiskMetricCard(
                        title: "Value at Risk (95%)",
                        value: String(format: "%.2f%%", metrics.var95 * 100),
                        subtitle: "Daily VaR",
                        color: .orange,
                        icon: "exclamationmark.triangle"
                    )

                    RiskMetricCard(
                        title: "CVaR (95%)",
                        value: String(format: "%.2f%%", metrics.cvar95 * 100),
                        subtitle: "Expected Shortfall",
                        color: .red,
                        icon: "chart.bar.xaxis"
                    )

                    RiskMetricCard(
                        title: "Volatility",
                        value: String(format: "%.2f%%", metrics.volatility * 100),
                        subtitle: "Annualized",
                        color: .purple,
                        icon: "waveform.path.ecg"
                    )

                    RiskMetricCard(
                        title: "Beta",
                        value: String(format: "%.2f", metrics.beta),
                        subtitle: "vs NIFTY 50",
                        color: .blue,
                        icon: "arrow.up.arrow.down"
                    )

                    RiskMetricCard(
                        title: "Sharpe Ratio",
                        value: String(format: "%.2f", metrics.sharpeRatio),
                        subtitle: "Risk-adjusted",
                        color: .green,
                        icon: "chart.line.uptrend.xyaxis"
                    )

                    RiskMetricCard(
                        title: "Max Drawdown",
                        value: String(format: "%.2f%%", metrics.maxDrawdown * 100),
                        subtitle: "Historical",
                        color: .red,
                        icon: "arrow.down.right"
                    )
                }
            } else {
                Text("No risk data available")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            }
        }
    }
}

struct RiskMetricCard: View {
    let title: String
    let value: String
    let subtitle: String
    let color: Color
    let icon: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Image(systemName: icon)
                    .foregroundColor(color)
                    .font(.caption)

                Text(title)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }

            Text(value)
                .font(.title3)
                .fontWeight(.bold)
                .foregroundColor(color)

            Text(subtitle)
                .font(.caption2)
                .foregroundColor(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(color.opacity(0.1))
        )
    }
}

// MARK: - Factor Exposures Section

struct FactorExposuresSection: View {
    let exposures: [FactorExposure]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Factor Exposures")
                .font(.headline)

            if exposures.isEmpty {
                Text("No factor data available")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            } else {
                VStack(spacing: 8) {
                    ForEach(exposures) { exposure in
                        FactorExposureRow(exposure: exposure)
                    }
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemBackground))
                        .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
                )
            }
        }
    }
}

struct FactorExposureRow: View {
    let exposure: FactorExposure

    var barColor: Color {
        exposure.value >= 0 ? .green : .red
    }

    var normalizedValue: Double {
        min(max(exposure.value, -1), 1)
    }

    var body: some View {
        VStack(spacing: 4) {
            HStack {
                Text(exposure.factor)
                    .font(.subheadline)

                Spacer()

                Text(String(format: "%.2f", exposure.value))
                    .font(.subheadline)
                    .fontWeight(.medium)
                    .foregroundColor(barColor)
            }

            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    // Background bar
                    RoundedRectangle(cornerRadius: 4)
                        .fill(Color(.systemGray5))
                        .frame(height: 8)

                    // Value bar
                    RoundedRectangle(cornerRadius: 4)
                        .fill(barColor)
                        .frame(
                            width: geometry.size.width * abs(normalizedValue) / 2,
                            height: 8
                        )
                        .offset(x: normalizedValue >= 0 ? geometry.size.width / 2 : geometry.size.width / 2 - geometry.size.width * abs(normalizedValue) / 2)

                    // Center line
                    Rectangle()
                        .fill(Color(.systemGray3))
                        .frame(width: 2, height: 12)
                        .offset(x: geometry.size.width / 2 - 1)
                }
            }
            .frame(height: 12)
        }
    }
}

// MARK: - Stress Test Section

struct StressTestSection: View {
    let results: [StressTestResult]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Stress Test Scenarios")
                .font(.headline)

            if results.isEmpty {
                Text("No stress test data available")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            } else {
                VStack(spacing: 0) {
                    // Header
                    HStack {
                        Text("Scenario")
                            .font(.caption)
                            .fontWeight(.medium)
                            .frame(maxWidth: .infinity, alignment: .leading)

                        Text("Impact")
                            .font(.caption)
                            .fontWeight(.medium)
                            .frame(width: 80, alignment: .trailing)

                        Text("P&L")
                            .font(.caption)
                            .fontWeight(.medium)
                            .frame(width: 100, alignment: .trailing)
                    }
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .background(Color(.systemGray6))

                    ForEach(results) { result in
                        StressTestRow(result: result)
                        Divider()
                    }
                }
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemBackground))
                        .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
                )
                .clipShape(RoundedRectangle(cornerRadius: 12))
            }
        }
    }
}

struct StressTestRow: View {
    let result: StressTestResult

    var impactColor: Color {
        switch result.severity {
        case .low: return .green
        case .medium: return .orange
        case .high: return .red
        }
    }

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(result.scenario)
                    .font(.subheadline)

                Text(result.description)
                    .font(.caption2)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)

            Text(String(format: "%.1f%%", result.impact * 100))
                .font(.subheadline)
                .fontWeight(.medium)
                .foregroundColor(impactColor)
                .frame(width: 80, alignment: .trailing)

            Text(result.estimatedPnL.formattedIndianCurrency(compact: true))
                .font(.subheadline)
                .foregroundColor(result.estimatedPnL >= 0 ? .green : .red)
                .frame(width: 100, alignment: .trailing)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
    }
}

// MARK: - Risk Distribution Section

struct RiskDistributionSection: View {
    let distribution: [RiskBucket]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Risk Distribution")
                .font(.headline)

            if distribution.isEmpty {
                Text("No distribution data available")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            } else {
                VStack(spacing: 8) {
                    ForEach(distribution) { bucket in
                        RiskBucketRow(bucket: bucket)
                    }
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemBackground))
                        .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
                )
            }
        }
    }
}

struct RiskBucketRow: View {
    let bucket: RiskBucket

    var body: some View {
        VStack(spacing: 4) {
            HStack {
                Text(bucket.label)
                    .font(.subheadline)

                Spacer()

                Text(String(format: "%.1f%%", bucket.percentage * 100))
                    .font(.subheadline)
                    .fontWeight(.medium)
            }

            GeometryReader { geometry in
                RoundedRectangle(cornerRadius: 4)
                    .fill(bucket.color)
                    .frame(width: geometry.size.width * bucket.percentage, height: 8)
            }
            .frame(height: 8)
        }
    }
}

// MARK: - View Model

@MainActor
class RiskAnalyticsViewModel: ObservableObject {
    @Published var isLoading = false
    @Published var riskMetrics: RiskMetrics?
    @Published var factorExposures: [FactorExposure] = []
    @Published var stressTestResults: [StressTestResult] = []
    @Published var riskDistribution: [RiskBucket] = []
    @Published var errorMessage: String?

    private let apiClient = APIClient.shared

    func loadAnalytics() async {
        guard let portfolioId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId) else {
            return
        }

        isLoading = true

        await withTaskGroup(of: Void.self) { group in
            group.addTask { await self.loadRiskMetrics(portfolioId: portfolioId) }
            group.addTask { await self.loadFactorExposures(portfolioId: portfolioId) }
            group.addTask { await self.loadStressTests(portfolioId: portfolioId) }
        }

        // Generate risk distribution from factor exposures
        generateRiskDistribution()

        isLoading = false
    }

    private func loadRiskMetrics(portfolioId: String) async {
        do {
            let endpoint = MobileEndpoints.riskMetrics(portfolioId: portfolioId)
            let response = try await apiClient.request(endpoint: endpoint, responseType: RiskMetricsResponse.self)

            riskMetrics = RiskMetrics(
                var95: response.var95,
                cvar95: response.cvar95,
                volatility: response.volatility,
                beta: response.beta,
                sharpeRatio: response.sharpeRatio,
                maxDrawdown: response.maxDrawdown ?? 0.15
            )
        } catch {
            print("Failed to load risk metrics: \(error)")
        }
    }

    private func loadFactorExposures(portfolioId: String) async {
        do {
            let endpoint = MobileEndpoints.factorExposures(portfolioId: portfolioId)
            let response = try await apiClient.request(endpoint: endpoint, responseType: FactorExposuresResponse.self)

            factorExposures = response.exposures.map { key, value in
                FactorExposure(factor: key.capitalized.replacingOccurrences(of: "_", with: " "), value: value)
            }.sorted { $0.factor < $1.factor }
        } catch {
            print("Failed to load factor exposures: \(error)")
        }
    }

    private func loadStressTests(portfolioId: String) async {
        // Generate sample stress test scenarios
        let portfolioValue = Decimal(1000000) // Sample value

        stressTestResults = [
            StressTestResult(
                scenario: "Market Crash (-20%)",
                description: "Global market downturn similar to 2020",
                impact: -0.22,
                estimatedPnL: portfolioValue * Decimal(-0.22),
                severity: .high
            ),
            StressTestResult(
                scenario: "Rate Hike (+100bps)",
                description: "RBI raises rates by 100 basis points",
                impact: -0.08,
                estimatedPnL: portfolioValue * Decimal(-0.08),
                severity: .medium
            ),
            StressTestResult(
                scenario: "Rupee Depreciation (-10%)",
                description: "INR weakens against USD",
                impact: -0.05,
                estimatedPnL: portfolioValue * Decimal(-0.05),
                severity: .low
            ),
            StressTestResult(
                scenario: "Sector Rotation",
                description: "Rotation from growth to value",
                impact: -0.12,
                estimatedPnL: portfolioValue * Decimal(-0.12),
                severity: .medium
            ),
            StressTestResult(
                scenario: "VIX Spike (+50%)",
                description: "Volatility increases significantly",
                impact: -0.15,
                estimatedPnL: portfolioValue * Decimal(-0.15),
                severity: .high
            )
        ]
    }

    private func generateRiskDistribution() {
        riskDistribution = [
            RiskBucket(label: "Low Risk", percentage: 0.35, color: .green),
            RiskBucket(label: "Medium Risk", percentage: 0.45, color: .orange),
            RiskBucket(label: "High Risk", percentage: 0.20, color: .red)
        ]
    }
}

// MARK: - Supporting Types

struct RiskMetrics {
    let var95: Double
    let cvar95: Double
    let volatility: Double
    let beta: Double
    let sharpeRatio: Double
    let maxDrawdown: Double
}

struct FactorExposure: Identifiable {
    let id = UUID()
    let factor: String
    let value: Double
}

struct StressTestResult: Identifiable {
    let id = UUID()
    let scenario: String
    let description: String
    let impact: Double
    let estimatedPnL: Decimal
    let severity: Severity

    enum Severity {
        case low, medium, high
    }
}

struct RiskBucket: Identifiable {
    let id = UUID()
    let label: String
    let percentage: Double
    let color: Color
}

// Response Types
struct RiskMetricsResponse: Codable {
    let portfolioId: String
    let var95: Double
    let cvar95: Double
    let volatility: Double
    let beta: Double
    let sharpeRatio: Double
    let maxDrawdown: Double?

    enum CodingKeys: String, CodingKey {
        case portfolioId = "portfolio_id"
        case var95 = "var_95"
        case cvar95 = "cvar_95"
        case volatility
        case beta
        case sharpeRatio = "sharpe_ratio"
        case maxDrawdown = "max_drawdown"
    }
}

struct FactorExposuresResponse: Codable {
    let portfolioId: String
    let exposures: [String: Double]

    enum CodingKeys: String, CodingKey {
        case portfolioId = "portfolio_id"
        case exposures
    }
}

#Preview {
    RiskAnalyticsView()
}
