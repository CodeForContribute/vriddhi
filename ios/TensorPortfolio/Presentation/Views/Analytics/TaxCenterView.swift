import SwiftUI

struct TaxCenterView: View {
    @StateObject private var viewModel = TaxCenterViewModel()
    @State private var selectedYear: String = "FY 2024-25"

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    // Year Selector
                    FiscalYearSelector(selectedYear: $selectedYear)

                    if viewModel.isLoading {
                        ProgressView()
                            .frame(maxWidth: .infinity, minHeight: 200)
                    } else {
                        // Tax Summary Cards
                        TaxSummarySection(summary: viewModel.taxSummary)

                        // Tax-Loss Harvesting Opportunities
                        HarvestingOpportunitiesSection(
                            opportunities: viewModel.harvestOpportunities,
                            onHarvest: { opportunity in
                                // Navigate to sell
                            }
                        )

                        // Realized Gains
                        RealizedGainsSection(gains: viewModel.realizedGains)

                        // Unrealized Gains by Tax Type
                        UnrealizedGainsSection(
                            stcgGains: viewModel.unrealizedSTCG,
                            ltcgGains: viewModel.unrealizedLTCG
                        )

                        // Tax Calendar
                        TaxCalendarSection()
                    }
                }
                .padding(16)
            }
            .navigationTitle("Tax Center")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        // Export tax report
                    } label: {
                        Image(systemName: "square.and.arrow.up")
                    }
                }
            }
            .refreshable {
                await viewModel.loadTaxData()
            }
        }
        .task {
            await viewModel.loadTaxData()
        }
    }
}

// MARK: - Fiscal Year Selector

struct FiscalYearSelector: View {
    @Binding var selectedYear: String
    let years = ["FY 2024-25", "FY 2023-24", "FY 2022-23"]

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(years, id: \.self) { year in
                    Button {
                        selectedYear = year
                    } label: {
                        Text(year)
                            .font(.subheadline)
                            .fontWeight(selectedYear == year ? .semibold : .regular)
                            .padding(.horizontal, 16)
                            .padding(.vertical, 8)
                            .background(
                                Capsule()
                                    .fill(selectedYear == year ? Color.accentColor : Color(.systemGray5))
                            )
                            .foregroundColor(selectedYear == year ? .white : .primary)
                    }
                }
            }
        }
    }
}

// MARK: - Tax Summary Section

struct TaxSummarySection: View {
    let summary: TaxSummary?

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Tax Summary")
                .font(.headline)

            if let summary = summary {
                HStack(spacing: 12) {
                    TaxSummaryCard(
                        title: "STCG",
                        subtitle: "Short-Term",
                        amount: summary.stcgAmount,
                        taxRate: "15%",
                        estimatedTax: summary.stcgTax,
                        color: .orange
                    )

                    TaxSummaryCard(
                        title: "LTCG",
                        subtitle: "Long-Term",
                        amount: summary.ltcgAmount,
                        taxRate: "10%",
                        estimatedTax: summary.ltcgTax,
                        color: .green
                    )
                }

                // Total Tax Liability
                HStack {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Estimated Tax Liability")
                            .font(.subheadline)
                            .foregroundColor(.secondary)

                        Text((summary.stcgTax + summary.ltcgTax).formattedIndianCurrency())
                            .font(.title2)
                            .fontWeight(.bold)
                    }

                    Spacer()

                    VStack(alignment: .trailing, spacing: 4) {
                        Text("LTCG Exemption Used")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text("\(summary.ltcgExemptionUsed.formattedIndianCurrency()) / ₹1,00,000")
                            .font(.caption)
                            .fontWeight(.medium)
                    }
                }
                .padding()
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(.systemGray6))
                )
            } else {
                Text("No tax data available")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            }
        }
    }
}

struct TaxSummaryCard: View {
    let title: String
    let subtitle: String
    let amount: Decimal
    let taxRate: String
    let estimatedTax: Decimal
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(title)
                        .font(.headline)
                        .foregroundColor(color)

                    Text(subtitle)
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

                Spacer()

                Text(taxRate)
                    .font(.caption)
                    .fontWeight(.bold)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(color.opacity(0.2))
                    .foregroundColor(color)
                    .cornerRadius(4)
            }

            VStack(alignment: .leading, spacing: 4) {
                Text("Gains")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Text(amount.formattedIndianCurrency())
                    .font(.subheadline)
                    .fontWeight(.semibold)
                    .foregroundColor(amount >= 0 ? .green : .red)
            }

            Divider()

            VStack(alignment: .leading, spacing: 4) {
                Text("Estimated Tax")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Text(estimatedTax.formattedIndianCurrency())
                    .font(.subheadline)
                    .fontWeight(.semibold)
            }
        }
        .padding()
        .frame(maxWidth: .infinity)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
        )
    }
}

// MARK: - Harvesting Opportunities Section

struct HarvestingOpportunitiesSection: View {
    let opportunities: [HarvestOpportunity]
    let onHarvest: (HarvestOpportunity) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Tax-Loss Harvesting")
                    .font(.headline)

                Spacer()

                if !opportunities.isEmpty {
                    Text("\(opportunities.count) opportunities")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            }

            if opportunities.isEmpty {
                HStack {
                    Image(systemName: "checkmark.circle")
                        .foregroundColor(.green)

                    Text("No tax-loss harvesting opportunities at this time")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
                .padding()
                .frame(maxWidth: .infinity)
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color.green.opacity(0.1))
                )
            } else {
                VStack(spacing: 8) {
                    ForEach(opportunities) { opportunity in
                        HarvestOpportunityRow(
                            opportunity: opportunity,
                            onHarvest: { onHarvest(opportunity) }
                        )
                    }
                }
            }

            // Info Card
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: "info.circle")
                    .foregroundColor(.blue)

                Text("Tax-loss harvesting lets you sell securities at a loss to offset gains. The loss can reduce your tax liability while maintaining portfolio exposure.")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
            .padding()
            .background(
                RoundedRectangle(cornerRadius: 8)
                    .fill(Color.blue.opacity(0.1))
            )
        }
    }
}

struct HarvestOpportunityRow: View {
    let opportunity: HarvestOpportunity
    let onHarvest: () -> Void

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text(opportunity.symbol)
                    .font(.subheadline)
                    .fontWeight(.semibold)

                HStack(spacing: 8) {
                    Text("Unrealized Loss:")
                    Text(opportunity.unrealizedLoss.formattedIndianCurrency())
                        .foregroundColor(.red)
                }
                .font(.caption)

                HStack(spacing: 8) {
                    Text("Potential Tax Savings:")
                    Text(opportunity.potentialTaxSavings.formattedIndianCurrency())
                        .foregroundColor(.green)
                        .fontWeight(.medium)
                }
                .font(.caption)
            }

            Spacer()

            Button("Harvest") {
                onHarvest()
            }
            .font(.caption)
            .fontWeight(.semibold)
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .background(Color.accentColor)
            .foregroundColor(.white)
            .cornerRadius(6)
        }
        .padding()
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.05), radius: 4, x: 0, y: 2)
        )
    }
}

// MARK: - Realized Gains Section

struct RealizedGainsSection: View {
    let gains: [RealizedGain]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Realized Gains This Year")
                .font(.headline)

            if gains.isEmpty {
                Text("No realized gains this fiscal year")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding()
            } else {
                VStack(spacing: 0) {
                    // Header
                    HStack {
                        Text("Date")
                            .frame(width: 70, alignment: .leading)
                        Text("Symbol")
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Text("Type")
                            .frame(width: 50, alignment: .center)
                        Text("Gain/Loss")
                            .frame(width: 90, alignment: .trailing)
                    }
                    .font(.caption)
                    .fontWeight(.medium)
                    .foregroundColor(.secondary)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .background(Color(.systemGray6))

                    ForEach(gains) { gain in
                        HStack {
                            Text(gain.date.formatted(date: .abbreviated, time: .omitted))
                                .frame(width: 70, alignment: .leading)

                            Text(gain.symbol)
                                .fontWeight(.medium)
                                .frame(maxWidth: .infinity, alignment: .leading)

                            Text(gain.isLTCG ? "LTCG" : "STCG")
                                .font(.caption2)
                                .fontWeight(.bold)
                                .padding(.horizontal, 6)
                                .padding(.vertical, 2)
                                .background(gain.isLTCG ? Color.green.opacity(0.2) : Color.orange.opacity(0.2))
                                .foregroundColor(gain.isLTCG ? .green : .orange)
                                .cornerRadius(4)
                                .frame(width: 50, alignment: .center)

                            Text(gain.amount.formattedIndianCurrency(compact: true))
                                .foregroundColor(gain.amount >= 0 ? .green : .red)
                                .frame(width: 90, alignment: .trailing)
                        }
                        .font(.subheadline)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 10)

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

// MARK: - Unrealized Gains Section

struct UnrealizedGainsSection: View {
    let stcgGains: Decimal
    let ltcgGains: Decimal

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Unrealized Gains")
                .font(.headline)

            HStack(spacing: 12) {
                UnrealizedGainCard(
                    title: "STCG Holdings",
                    subtitle: "< 1 year",
                    amount: stcgGains,
                    color: .orange
                )

                UnrealizedGainCard(
                    title: "LTCG Holdings",
                    subtitle: "> 1 year",
                    amount: ltcgGains,
                    color: .green
                )
            }
        }
    }
}

struct UnrealizedGainCard: View {
    let title: String
    let subtitle: String
    let amount: Decimal
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.subheadline)
                    .fontWeight(.medium)

                Text(subtitle)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Text(amount.formattedIndianCurrency())
                .font(.title3)
                .fontWeight(.bold)
                .foregroundColor(amount >= 0 ? .green : .red)
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(color.opacity(0.1))
        )
    }
}

// MARK: - Tax Calendar Section

struct TaxCalendarSection: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Tax Calendar")
                .font(.headline)

            VStack(spacing: 8) {
                TaxDateRow(
                    date: "Jul 31",
                    title: "ITR Filing Deadline",
                    description: "Income tax return for individuals",
                    isPast: false
                )

                TaxDateRow(
                    date: "Sep 15",
                    title: "Advance Tax (Q2)",
                    description: "Second installment due",
                    isPast: false
                )

                TaxDateRow(
                    date: "Dec 15",
                    title: "Advance Tax (Q3)",
                    description: "Third installment due",
                    isPast: false
                )

                TaxDateRow(
                    date: "Mar 15",
                    title: "Advance Tax (Q4)",
                    description: "Final installment due",
                    isPast: false
                )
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

struct TaxDateRow: View {
    let date: String
    let title: String
    let description: String
    let isPast: Bool

    var body: some View {
        HStack(spacing: 12) {
            Text(date)
                .font(.caption)
                .fontWeight(.bold)
                .frame(width: 50)
                .padding(.vertical, 6)
                .background(isPast ? Color.gray.opacity(0.2) : Color.accentColor.opacity(0.2))
                .foregroundColor(isPast ? .gray : .accentColor)
                .cornerRadius(4)

            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.subheadline)
                    .fontWeight(.medium)
                    .foregroundColor(isPast ? .secondary : .primary)

                Text(description)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            if isPast {
                Image(systemName: "checkmark.circle.fill")
                    .foregroundColor(.green)
            }
        }
    }
}

// MARK: - View Model

@MainActor
class TaxCenterViewModel: ObservableObject {
    @Published var isLoading = false
    @Published var taxSummary: TaxSummary?
    @Published var harvestOpportunities: [HarvestOpportunity] = []
    @Published var realizedGains: [RealizedGain] = []
    @Published var unrealizedSTCG: Decimal = 0
    @Published var unrealizedLTCG: Decimal = 0
    @Published var errorMessage: String?

    private let apiClient = APIClient.shared

    func loadTaxData() async {
        guard let portfolioId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId) else {
            return
        }

        isLoading = true

        await withTaskGroup(of: Void.self) { group in
            group.addTask { await self.loadTaxSummary(portfolioId: portfolioId) }
            group.addTask { await self.loadHarvestOpportunities(portfolioId: portfolioId) }
            group.addTask { await self.loadRealizedGains(portfolioId: portfolioId) }
        }

        isLoading = false
    }

    private func loadTaxSummary(portfolioId: String) async {
        // Calculate from holdings
        do {
            let endpoint = PortfolioEndpoints.holdings(portfolioId: portfolioId)
            let holdings = try await apiClient.request(endpoint: endpoint, responseType: [Holding].self)

            var stcgAmount: Decimal = 0
            var ltcgAmount: Decimal = 0

            // This is simplified - in reality you'd need tax lot data
            for holding in holdings {
                let pnl = ((holding.currentPrice ?? 0) - holding.averageCost) * holding.quantity
                // Assume 50% STCG, 50% LTCG for demo
                stcgAmount += pnl * Decimal(0.5)
                ltcgAmount += pnl * Decimal(0.5)
            }

            unrealizedSTCG = stcgAmount
            unrealizedLTCG = ltcgAmount

            // STCG tax: 15%, LTCG tax: 10% (above 1L exemption)
            let stcgTax = stcgAmount > 0 ? stcgAmount * Decimal(0.15) : 0
            let ltcgTaxable = max(0, ltcgAmount - 100000)
            let ltcgTax = ltcgTaxable > 0 ? ltcgTaxable * Decimal(0.10) : 0

            taxSummary = TaxSummary(
                stcgAmount: stcgAmount,
                stcgTax: stcgTax,
                ltcgAmount: ltcgAmount,
                ltcgTax: ltcgTax,
                ltcgExemptionUsed: min(100000, ltcgAmount)
            )
        } catch {
            print("Failed to load tax summary: \(error)")
        }
    }

    private func loadHarvestOpportunities(portfolioId: String) async {
        do {
            let endpoint = MobileEndpoints.harvestOpportunities(portfolioId: portfolioId)
            let response = try await apiClient.request(endpoint: endpoint, responseType: [HarvestOpportunityResponse].self)

            harvestOpportunities = response.map { item in
                HarvestOpportunity(
                    symbol: item.symbol,
                    unrealizedLoss: item.unrealizedLoss,
                    potentialTaxSavings: item.taxSavings
                )
            }
        } catch {
            print("Failed to load harvest opportunities: \(error)")
            // Set sample data for demo
            harvestOpportunities = []
        }
    }

    private func loadRealizedGains(portfolioId: String) async {
        // Sample data - in reality, this would come from trade history
        realizedGains = [
            RealizedGain(date: Date().addingTimeInterval(-86400 * 30), symbol: "INFY", amount: 15000, isLTCG: true),
            RealizedGain(date: Date().addingTimeInterval(-86400 * 45), symbol: "TCS", amount: -5000, isLTCG: false),
            RealizedGain(date: Date().addingTimeInterval(-86400 * 60), symbol: "HDFC", amount: 25000, isLTCG: true)
        ]
    }
}

// MARK: - Supporting Types

struct TaxSummary {
    let stcgAmount: Decimal
    let stcgTax: Decimal
    let ltcgAmount: Decimal
    let ltcgTax: Decimal
    let ltcgExemptionUsed: Decimal
}

struct HarvestOpportunity: Identifiable {
    let id = UUID()
    let symbol: String
    let unrealizedLoss: Decimal
    let potentialTaxSavings: Decimal
}

struct RealizedGain: Identifiable {
    let id = UUID()
    let date: Date
    let symbol: String
    let amount: Decimal
    let isLTCG: Bool
}

struct HarvestOpportunityResponse: Codable {
    let symbol: String
    let unrealizedLoss: Decimal
    let taxSavings: Decimal

    enum CodingKeys: String, CodingKey {
        case symbol
        case unrealizedLoss = "unrealized_loss"
        case taxSavings = "tax_savings"
    }
}

#Preview {
    TaxCenterView()
}
