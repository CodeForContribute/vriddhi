import SwiftUI

struct OptimizationView: View {
    @StateObject private var viewModel = OptimizationViewModel()
    @State private var showConfigSheet = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    // Configuration Card
                    OptimizationConfigCard(
                        config: $viewModel.config,
                        onConfigure: { showConfigSheet = true }
                    )

                    // Run Optimization Button
                    if viewModel.status == nil || viewModel.status == .idle {
                        Button {
                            Task { await viewModel.runOptimization() }
                        } label: {
                            HStack {
                                Image(systemName: "chart.line.uptrend.xyaxis")
                                Text("Run Optimization")
                            }
                            .fontWeight(.semibold)
                            .frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.large)
                        .disabled(viewModel.selectedPortfolioId == nil)
                    }

                    // Status/Progress
                    if let status = viewModel.status, status != .idle {
                        OptimizationStatusCard(
                            status: status,
                            progress: viewModel.progress
                        )
                    }

                    // Results
                    if let result = viewModel.result {
                        OptimizationResultsView(
                            result: result,
                            onExecute: { recommendations in
                                // Navigate to trade execution
                            }
                        )
                    }

                    // Error
                    if let error = viewModel.errorMessage {
                        ErrorCard(message: error) {
                            viewModel.clearError()
                        }
                    }
                }
                .padding(16)
            }
            .navigationTitle("Optimize")
            .sheet(isPresented: $showConfigSheet) {
                OptimizationConfigSheet(config: $viewModel.config)
            }
        }
        .task {
            await viewModel.loadPortfolio()
        }
    }
}

// MARK: - Configuration Card

struct OptimizationConfigCard: View {
    @Binding var config: OptimizationConfig
    let onConfigure: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text("Optimization Settings")
                    .font(.headline)

                Spacer()

                Button("Configure") {
                    onConfigure()
                }
                .font(.subheadline)
            }

            VStack(spacing: 12) {
                ConfigRow(label: "Risk Aversion", value: String(format: "%.1f", config.riskAversion))
                ConfigRow(label: "Tax Awareness", value: config.taxAwareness ? "Enabled" : "Disabled")
                ConfigRow(label: "Rebalance Threshold", value: String(format: "%.0f%%", config.rebalanceThreshold * 100))
                ConfigRow(label: "Max Turnover", value: String(format: "%.0f%%", config.maxTurnover * 100))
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

struct ConfigRow: View {
    let label: String
    let value: String

    var body: some View {
        HStack {
            Text(label)
                .foregroundColor(.secondary)
            Spacer()
            Text(value)
                .fontWeight(.medium)
        }
        .font(.subheadline)
    }
}

// MARK: - Configuration Sheet

struct OptimizationConfigSheet: View {
    @Binding var config: OptimizationConfig
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section("Risk Parameters") {
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text("Risk Aversion")
                            Spacer()
                            Text(String(format: "%.1f", config.riskAversion))
                                .foregroundColor(.secondary)
                        }
                        Slider(value: $config.riskAversion, in: 0...5, step: 0.1)

                        Text("Higher values prioritize lower risk over higher returns")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                Section("Tax Optimization") {
                    Toggle("Tax-Loss Harvesting", isOn: $config.taxAwareness)

                    if config.taxAwareness {
                        Text("Consider tax implications when rebalancing, prefer LTCG over STCG")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                Section("Constraints") {
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text("Rebalance Threshold")
                            Spacer()
                            Text(String(format: "%.0f%%", config.rebalanceThreshold * 100))
                                .foregroundColor(.secondary)
                        }
                        Slider(value: $config.rebalanceThreshold, in: 0.01...0.20, step: 0.01)

                        Text("Minimum drift before rebalancing")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }

                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Text("Max Turnover")
                            Spacer()
                            Text(String(format: "%.0f%%", config.maxTurnover * 100))
                                .foregroundColor(.secondary)
                        }
                        Slider(value: $config.maxTurnover, in: 0.05...0.50, step: 0.05)

                        Text("Maximum portfolio turnover allowed")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
            }
            .navigationTitle("Configuration")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") {
                        dismiss()
                    }
                }
            }
        }
    }
}

// MARK: - Status Card

struct OptimizationStatusCard: View {
    let status: OptimizationStatus
    let progress: Int

    var body: some View {
        VStack(spacing: 16) {
            HStack {
                Image(systemName: statusIcon)
                    .foregroundColor(statusColor)
                Text(statusText)
                    .font(.headline)
            }

            if status == .running {
                VStack(spacing: 8) {
                    ProgressView(value: Double(progress), total: 100)
                        .tint(.accentColor)

                    Text("\(progress)% complete")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            }
        }
        .padding()
        .frame(maxWidth: .infinity)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(statusColor.opacity(0.1))
        )
    }

    var statusIcon: String {
        switch status {
        case .idle: return "circle"
        case .running: return "gearshape.2"
        case .completed: return "checkmark.circle"
        case .failed: return "xmark.circle"
        }
    }

    var statusColor: Color {
        switch status {
        case .idle: return .gray
        case .running: return .blue
        case .completed: return .green
        case .failed: return .red
        }
    }

    var statusText: String {
        switch status {
        case .idle: return "Ready"
        case .running: return "Optimizing..."
        case .completed: return "Optimization Complete"
        case .failed: return "Optimization Failed"
        }
    }
}

// MARK: - Results View

struct OptimizationResultsView: View {
    let result: OptimizationResult
    let onExecute: ([Recommendation]) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Recommendations")
                .font(.headline)

            // Summary Metrics
            HStack(spacing: 16) {
                MetricCard(
                    title: "Expected Return",
                    value: String(format: "%.2f%%", result.expectedReturn * 100),
                    color: .green
                )

                MetricCard(
                    title: "Expected Volatility",
                    value: String(format: "%.2f%%", result.expectedVolatility * 100),
                    color: .orange
                )

                MetricCard(
                    title: "Sharpe Ratio",
                    value: String(format: "%.2f", result.sharpeRatio),
                    color: .blue
                )
            }

            // Recommendations List
            if !result.recommendations.isEmpty {
                VStack(spacing: 12) {
                    ForEach(result.recommendations) { rec in
                        RecommendationRow(recommendation: rec)
                    }
                }

                // Execute Button
                Button {
                    onExecute(result.recommendations)
                } label: {
                    HStack {
                        Image(systemName: "arrow.triangle.2.circlepath")
                        Text("Execute Trades")
                    }
                    .fontWeight(.semibold)
                    .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
            } else {
                Text("No rebalancing needed. Your portfolio is optimally allocated.")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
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

struct MetricCard: View {
    let title: String
    let value: String
    let color: Color

    var body: some View {
        VStack(spacing: 4) {
            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)

            Text(value)
                .font(.headline)
                .fontWeight(.bold)
                .foregroundColor(color)
        }
        .frame(maxWidth: .infinity)
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(color.opacity(0.1))
        )
    }
}

struct RecommendationRow: View {
    let recommendation: Recommendation

    var isBuy: Bool {
        recommendation.action == "buy"
    }

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text(recommendation.symbol)
                    .font(.subheadline)
                    .fontWeight(.semibold)

                HStack(spacing: 4) {
                    Text("Current:")
                    Text(String(format: "%.1f%%", recommendation.currentWeight * 100))
                        .foregroundColor(.secondary)

                    Image(systemName: "arrow.right")
                        .font(.caption)

                    Text("Target:")
                    Text(String(format: "%.1f%%", recommendation.targetWeight * 100))
                        .foregroundColor(.accentColor)
                }
                .font(.caption)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                Text(isBuy ? "BUY" : "SELL")
                    .font(.caption)
                    .fontWeight(.bold)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(isBuy ? Color.green.opacity(0.2) : Color.red.opacity(0.2))
                    .foregroundColor(isBuy ? .green : .red)
                    .cornerRadius(4)

                Text("\(recommendation.quantity) shares")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(Color(.systemGray6))
        )
    }
}

// MARK: - Error Card

struct ErrorCard: View {
    let message: String
    let onDismiss: () -> Void

    var body: some View {
        HStack {
            Image(systemName: "exclamationmark.triangle")
                .foregroundColor(.red)

            Text(message)
                .font(.subheadline)

            Spacer()

            Button {
                onDismiss()
            } label: {
                Image(systemName: "xmark")
                    .foregroundColor(.secondary)
            }
        }
        .padding()
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color.red.opacity(0.1))
        )
    }
}

// MARK: - View Model

@MainActor
class OptimizationViewModel: ObservableObject {
    @Published var config = OptimizationConfig()
    @Published var selectedPortfolioId: String?
    @Published var status: OptimizationStatus?
    @Published var progress: Int = 0
    @Published var result: OptimizationResult?
    @Published var errorMessage: String?

    private let apiClient = APIClient.shared
    private var jobId: String?

    func loadPortfolio() async {
        selectedPortfolioId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId)
    }

    func runOptimization() async {
        guard let portfolioId = selectedPortfolioId else { return }

        status = .running
        progress = 0
        result = nil
        errorMessage = nil

        do {
            // Start optimization
            let endpoint = MobileEndpoints.runOptimization(
                portfolioId: portfolioId,
                riskAversion: config.riskAversion,
                taxAwareness: config.taxAwareness
            )
            let response = try await apiClient.request(endpoint: endpoint, responseType: OptimizationStartResponse.self)
            jobId = response.jobId

            // Poll for status
            await pollStatus()
        } catch {
            status = .failed
            errorMessage = error.localizedDescription
        }
    }

    private func pollStatus() async {
        guard let jobId = jobId else { return }

        while status == .running {
            try? await Task.sleep(nanoseconds: 2_000_000_000) // 2 seconds

            do {
                let endpoint = MobileEndpoints.optimizationStatus(jobId: jobId)
                let statusResponse = try await apiClient.request(endpoint: endpoint, responseType: OptimizationStatusResponse.self)

                progress = statusResponse.progress ?? 0

                if statusResponse.status == "completed" {
                    // Fetch result
                    await fetchResult()
                    status = .completed
                } else if statusResponse.status == "failed" {
                    status = .failed
                    errorMessage = "Optimization failed. Please try again."
                }
            } catch {
                // Continue polling
            }
        }
    }

    private func fetchResult() async {
        guard let jobId = jobId else { return }

        do {
            let endpoint = MobileEndpoints.optimizationResult(jobId: jobId)
            let response = try await apiClient.request(endpoint: endpoint, responseType: OptimizationResultResponse.self)

            result = OptimizationResult(
                expectedReturn: response.expectedReturn,
                expectedVolatility: response.expectedVolatility,
                sharpeRatio: response.sharpeRatio,
                recommendations: response.recommendations.map { rec in
                    Recommendation(
                        symbol: rec.symbol,
                        currentWeight: rec.currentWeight,
                        targetWeight: rec.targetWeight,
                        action: rec.action,
                        quantity: rec.quantity
                    )
                }
            )
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func clearError() {
        errorMessage = nil
    }
}

// MARK: - Supporting Types

struct OptimizationConfig {
    var riskAversion: Double = 1.0
    var taxAwareness: Bool = true
    var rebalanceThreshold: Double = 0.05
    var maxTurnover: Double = 0.25
}

enum OptimizationStatus {
    case idle
    case running
    case completed
    case failed
}

struct OptimizationResult {
    let expectedReturn: Double
    let expectedVolatility: Double
    let sharpeRatio: Double
    let recommendations: [Recommendation]
}

struct Recommendation: Identifiable {
    let id = UUID()
    let symbol: String
    let currentWeight: Double
    let targetWeight: Double
    let action: String
    let quantity: Int
}

// Response types
struct OptimizationStartResponse: Codable {
    let jobId: String
    let status: String

    enum CodingKeys: String, CodingKey {
        case jobId = "job_id"
        case status
    }
}

struct OptimizationStatusResponse: Codable {
    let jobId: String
    let status: String
    let progress: Int?

    enum CodingKeys: String, CodingKey {
        case jobId = "job_id"
        case status
        case progress
    }
}

struct OptimizationResultResponse: Codable {
    let jobId: String
    let expectedReturn: Double
    let expectedVolatility: Double
    let sharpeRatio: Double
    let recommendations: [RecommendationResponse]

    enum CodingKeys: String, CodingKey {
        case jobId = "job_id"
        case expectedReturn = "expected_return"
        case expectedVolatility = "expected_volatility"
        case sharpeRatio = "sharpe_ratio"
        case recommendations
    }
}

struct RecommendationResponse: Codable {
    let symbol: String
    let currentWeight: Double
    let targetWeight: Double
    let action: String
    let quantity: Int

    enum CodingKeys: String, CodingKey {
        case symbol
        case currentWeight = "current_weight"
        case targetWeight = "target_weight"
        case action
        case quantity
    }
}

#Preview {
    OptimizationView()
}
