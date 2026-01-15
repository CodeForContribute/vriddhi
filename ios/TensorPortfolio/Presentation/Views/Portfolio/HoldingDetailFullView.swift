import SwiftUI

struct HoldingDetailFullView: View {
    let holding: Holding
    @StateObject private var viewModel: HoldingDetailViewModel
    @State private var showTradeSheet = false
    @State private var tradeType: TradeType = .buy

    enum TradeType {
        case buy, sell
    }

    init(holding: Holding) {
        self.holding = holding
        _viewModel = StateObject(wrappedValue: HoldingDetailViewModel(holding: holding))
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 16) {
                // Header Card
                HoldingHeaderCard(holding: holding, viewModel: viewModel)

                // Price Chart
                PriceChartSection(priceHistory: viewModel.priceHistory)

                // Key Metrics
                KeyMetricsSection(holding: holding, viewModel: viewModel)

                // Tax Lots Section
                TaxLotsSection(taxLots: viewModel.taxLots, isLoading: viewModel.isLoading)

                // Tax Impact Preview
                if !viewModel.taxLots.isEmpty {
                    TaxImpactSection(holding: holding, taxLots: viewModel.taxLots)
                }

                // Related Actions
                ActionsSection(
                    onBuy: {
                        tradeType = .buy
                        showTradeSheet = true
                    },
                    onSell: {
                        tradeType = .sell
                        showTradeSheet = true
                    }
                )
            }
            .padding(.horizontal, 16)
            .padding(.bottom, 20)
        }
        .navigationTitle(holding.symbol)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Menu {
                    Button {
                        // Add to watchlist
                    } label: {
                        Label("Add to Watchlist", systemImage: "star")
                    }

                    Button {
                        // Set alert
                    } label: {
                        Label("Set Price Alert", systemImage: "bell")
                    }

                    Button(role: .destructive) {
                        // Delete holding
                    } label: {
                        Label("Delete Holding", systemImage: "trash")
                    }
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
            }
        }
        .sheet(isPresented: $showTradeSheet) {
            TradePreviewSheet(
                holding: holding,
                tradeType: tradeType,
                taxLots: viewModel.taxLots
            )
        }
        .task {
            await viewModel.loadDetails()
        }
    }
}

// MARK: - Header Card

struct HoldingHeaderCard: View {
    let holding: Holding
    @ObservedObject var viewModel: HoldingDetailViewModel

    var currentValue: Decimal {
        (holding.currentPrice ?? 0) * holding.quantity
    }

    var investedValue: Decimal {
        holding.averageCost * holding.quantity
    }

    var totalPnl: Decimal {
        currentValue - investedValue
    }

    var totalPnlPercent: Decimal {
        guard investedValue > 0 else { return 0 }
        return totalPnl / investedValue * 100
    }

    var body: some View {
        VStack(spacing: 16) {
            // Symbol and Name
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(holding.symbol)
                        .font(.title2)
                        .fontWeight(.bold)

                    if let name = holding.name {
                        Text(name)
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                    }

                    if let sector = holding.sector {
                        Text(sector)
                            .font(.caption)
                            .padding(.horizontal, 8)
                            .padding(.vertical, 4)
                            .background(Color.accentColor.opacity(0.1))
                            .cornerRadius(4)
                    }
                }

                Spacer()

                // Current Price
                VStack(alignment: .trailing, spacing: 4) {
                    if let currentPrice = holding.currentPrice {
                        Text(currentPrice.formattedIndianCurrency())
                            .font(.title2)
                            .fontWeight(.bold)

                        if let dayChange = holding.dayChange, let dayChangePercent = holding.dayChangePercent {
                            HStack(spacing: 4) {
                                Image(systemName: dayChange >= 0 ? "arrow.up" : "arrow.down")
                                Text("\(dayChange.formattedIndianCurrency()) (\(dayChangePercent.formattedPercent()))")
                            }
                            .font(.caption)
                            .foregroundColor(dayChange >= 0 ? .green : .red)
                        }
                    }
                }
            }

            Divider()

            // Value Summary
            HStack(spacing: 24) {
                VStack(spacing: 4) {
                    Text("Quantity")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(holding.quantity.formattedQuantity())
                        .font(.headline)
                }

                VStack(spacing: 4) {
                    Text("Avg Cost")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(holding.averageCost.formattedIndianCurrency())
                        .font(.headline)
                }

                VStack(spacing: 4) {
                    Text("Invested")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(investedValue.formattedIndianCurrency(compact: true))
                        .font(.headline)
                }

                VStack(spacing: 4) {
                    Text("Current")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(currentValue.formattedIndianCurrency(compact: true))
                        .font(.headline)
                }
            }

            Divider()

            // P&L Summary
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Total P&L")
                        .font(.caption)
                        .foregroundColor(.secondary)

                    HStack(spacing: 8) {
                        Text(totalPnl.formattedIndianCurrency())
                            .font(.title3)
                            .fontWeight(.semibold)
                            .foregroundColor(totalPnl >= 0 ? .green : .red)

                        Text("(\(totalPnlPercent.formattedPercent()))")
                            .font(.subheadline)
                            .foregroundColor(totalPnl >= 0 ? .green : .red)
                    }
                }

                Spacer()

                if let dayPnl = viewModel.dayPnl {
                    VStack(alignment: .trailing, spacing: 4) {
                        Text("Today's P&L")
                            .font(.caption)
                            .foregroundColor(.secondary)

                        Text(dayPnl.formattedIndianCurrency())
                            .font(.headline)
                            .foregroundColor(dayPnl >= 0 ? .green : .red)
                    }
                }
            }
        }
        .padding(20)
        .background(
            RoundedRectangle(cornerRadius: 16)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.05), radius: 8, x: 0, y: 4)
        )
    }
}

// MARK: - Price Chart Section

struct PriceChartSection: View {
    let priceHistory: [PricePoint]
    @State private var selectedPeriod: TimePeriod = .oneMonth

    enum TimePeriod: String, CaseIterable {
        case oneDay = "1D"
        case oneWeek = "1W"
        case oneMonth = "1M"
        case threeMonths = "3M"
        case oneYear = "1Y"
        case all = "ALL"
    }

    var body: some View {
        VStack(spacing: 12) {
            HStack {
                Text("Price History")
                    .font(.headline)

                Spacer()

                Picker("Period", selection: $selectedPeriod) {
                    ForEach(TimePeriod.allCases, id: \.self) { period in
                        Text(period.rawValue).tag(period)
                    }
                }
                .pickerStyle(.segmented)
                .frame(width: 240)
            }

            if priceHistory.isEmpty {
                Rectangle()
                    .fill(Color(.systemGray6))
                    .frame(height: 150)
                    .overlay(
                        Text("No price data available")
                            .foregroundColor(.secondary)
                    )
                    .cornerRadius(8)
            } else {
                SimplePriceChart(prices: priceHistory)
                    .frame(height: 150)
            }
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.03), radius: 4, x: 0, y: 2)
        )
    }
}

struct SimplePriceChart: View {
    let prices: [PricePoint]

    var minPrice: Decimal {
        prices.map(\.price).min() ?? 0
    }

    var maxPrice: Decimal {
        prices.map(\.price).max() ?? 0
    }

    var priceRange: Decimal {
        maxPrice - minPrice
    }

    var body: some View {
        GeometryReader { geometry in
            let width = geometry.size.width
            let height = geometry.size.height

            Path { path in
                guard !prices.isEmpty else { return }

                for (index, point) in prices.enumerated() {
                    let x = width * CGFloat(index) / CGFloat(prices.count - 1)
                    let normalizedPrice = priceRange > 0 ? (point.price - minPrice) / priceRange : 0.5
                    let y = height * (1 - CGFloat(truncating: normalizedPrice as NSDecimalNumber))

                    if index == 0 {
                        path.move(to: CGPoint(x: x, y: y))
                    } else {
                        path.addLine(to: CGPoint(x: x, y: y))
                    }
                }
            }
            .stroke(
                prices.last?.price ?? 0 >= prices.first?.price ?? 0 ? Color.green : Color.red,
                style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round)
            )
        }
    }
}

// MARK: - Key Metrics Section

struct KeyMetricsSection: View {
    let holding: Holding
    @ObservedObject var viewModel: HoldingDetailViewModel

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Key Metrics")
                .font(.headline)

            LazyVGrid(columns: [
                GridItem(.flexible()),
                GridItem(.flexible())
            ], spacing: 12) {
                MetricCard(
                    title: "Weight",
                    value: viewModel.portfolioWeight?.formattedPercent() ?? "-",
                    icon: "percent"
                )

                MetricCard(
                    title: "52W High",
                    value: holding.fiftyTwoWeekHigh?.formattedIndianCurrency() ?? "-",
                    icon: "arrow.up.to.line"
                )

                MetricCard(
                    title: "52W Low",
                    value: holding.fiftyTwoWeekLow?.formattedIndianCurrency() ?? "-",
                    icon: "arrow.down.to.line"
                )

                MetricCard(
                    title: "Holding Period",
                    value: viewModel.avgHoldingPeriod ?? "-",
                    icon: "calendar"
                )
            }
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.03), radius: 4, x: 0, y: 2)
        )
    }
}

struct MetricCard: View {
    let title: String
    let value: String
    let icon: String

    var body: some View {
        HStack {
            Image(systemName: icon)
                .font(.subheadline)
                .foregroundColor(.accentColor)
                .frame(width: 32, height: 32)
                .background(Color.accentColor.opacity(0.1))
                .clipShape(Circle())

            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.caption)
                    .foregroundColor(.secondary)

                Text(value)
                    .font(.subheadline)
                    .fontWeight(.medium)
            }

            Spacer()
        }
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(Color(.systemGray6))
        )
    }
}

// MARK: - Tax Lots Section

struct TaxLotsSection: View {
    let taxLots: [TaxLot]
    let isLoading: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Tax Lots")
                    .font(.headline)

                Spacer()

                Text("\(taxLots.count) lots")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            if isLoading {
                ForEach(0..<3, id: \.self) { _ in
                    ShimmerView()
                        .frame(height: 80)
                        .cornerRadius(8)
                }
            } else if taxLots.isEmpty {
                Text("No tax lots available")
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 20)
            } else {
                ForEach(taxLots) { lot in
                    TaxLotRow(lot: lot)
                }
            }
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.03), radius: 4, x: 0, y: 2)
        )
    }
}

struct TaxLotRow: View {
    let lot: TaxLot

    var pnl: Decimal {
        (lot.currentPrice ?? lot.purchasePrice) * lot.quantity - lot.purchasePrice * lot.quantity
    }

    var pnlPercent: Decimal {
        guard lot.purchasePrice > 0 else { return 0 }
        return ((lot.currentPrice ?? lot.purchasePrice) - lot.purchasePrice) / lot.purchasePrice * 100
    }

    var isLongTerm: Bool {
        guard let purchaseDate = lot.purchaseDate else { return false }
        let oneYearAgo = Calendar.current.date(byAdding: .year, value: -1, to: Date()) ?? Date()
        return purchaseDate < oneYearAgo
    }

    var holdingDays: Int {
        guard let purchaseDate = lot.purchaseDate else { return 0 }
        return Calendar.current.dateComponents([.day], from: purchaseDate, to: Date()).day ?? 0
    }

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: 8) {
                        Text("\(lot.quantity.formattedQuantity()) shares")
                            .font(.subheadline)
                            .fontWeight(.medium)

                        Text(isLongTerm ? "LTCG" : "STCG")
                            .font(.caption2)
                            .fontWeight(.semibold)
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(isLongTerm ? Color.green.opacity(0.2) : Color.orange.opacity(0.2))
                            .foregroundColor(isLongTerm ? .green : .orange)
                            .cornerRadius(4)
                    }

                    if let date = lot.purchaseDate {
                        Text("Purchased: \(date.formatted(date: .abbreviated, time: .omitted))")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 4) {
                    Text(pnl.formattedIndianCurrency(compact: true))
                        .font(.subheadline)
                        .fontWeight(.semibold)
                        .foregroundColor(pnl >= 0 ? .green : .red)

                    Text(pnlPercent.formattedPercent())
                        .font(.caption)
                        .foregroundColor(pnl >= 0 ? .green : .red)
                }
            }

            HStack {
                HStack(spacing: 4) {
                    Text("Buy:")
                        .foregroundColor(.secondary)
                    Text(lot.purchasePrice.formattedIndianCurrency())
                }

                Spacer()

                HStack(spacing: 4) {
                    Text("Current:")
                        .foregroundColor(.secondary)
                    Text((lot.currentPrice ?? lot.purchasePrice).formattedIndianCurrency())
                }

                Spacer()

                HStack(spacing: 4) {
                    Text("Days:")
                        .foregroundColor(.secondary)
                    Text("\(holdingDays)")
                }
            }
            .font(.caption)
        }
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(Color(.systemGray6))
        )
    }
}

// MARK: - Tax Impact Section

struct TaxImpactSection: View {
    let holding: Holding
    let taxLots: [TaxLot]

    var stcgLots: [TaxLot] {
        let oneYearAgo = Calendar.current.date(byAdding: .year, value: -1, to: Date()) ?? Date()
        return taxLots.filter { ($0.purchaseDate ?? Date()) >= oneYearAgo }
    }

    var ltcgLots: [TaxLot] {
        let oneYearAgo = Calendar.current.date(byAdding: .year, value: -1, to: Date()) ?? Date()
        return taxLots.filter { ($0.purchaseDate ?? Date()) < oneYearAgo }
    }

    var stcgGain: Decimal {
        stcgLots.reduce(0) { total, lot in
            let gain = ((lot.currentPrice ?? lot.purchasePrice) - lot.purchasePrice) * lot.quantity
            return total + gain
        }
    }

    var ltcgGain: Decimal {
        ltcgLots.reduce(0) { total, lot in
            let gain = ((lot.currentPrice ?? lot.purchasePrice) - lot.purchasePrice) * lot.quantity
            return total + gain
        }
    }

    // STCG tax rate: 15% | LTCG tax rate: 10% (above 1L exemption)
    var estimatedStcgTax: Decimal {
        stcgGain > 0 ? stcgGain * Decimal(0.15) : 0
    }

    var estimatedLtcgTax: Decimal {
        // LTCG has 1L exemption per year
        let taxableAmount = max(0, ltcgGain - 100000)
        return taxableAmount > 0 ? taxableAmount * Decimal(0.10) : 0
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Tax Impact (If Sold Today)")
                .font(.headline)

            HStack(spacing: 16) {
                TaxImpactCard(
                    title: "Short-Term",
                    subtitle: "< 1 year",
                    gain: stcgGain,
                    tax: estimatedStcgTax,
                    taxRate: "15%"
                )

                TaxImpactCard(
                    title: "Long-Term",
                    subtitle: "> 1 year",
                    gain: ltcgGain,
                    tax: estimatedLtcgTax,
                    taxRate: "10%"
                )
            }

            Text("Note: LTCG has 1L annual exemption. Actual tax may vary.")
                .font(.caption2)
                .foregroundColor(.secondary)
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color(.systemBackground))
                .shadow(color: .black.opacity(0.03), radius: 4, x: 0, y: 2)
        )
    }
}

struct TaxImpactCard: View {
    let title: String
    let subtitle: String
    let gain: Decimal
    let tax: Decimal
    let taxRate: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                Text(title)
                    .font(.subheadline)
                    .fontWeight(.medium)

                Text(subtitle)
                    .font(.caption2)
                    .foregroundColor(.secondary)
            }

            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text("Gain:")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(gain.formattedIndianCurrency(compact: true))
                        .font(.caption)
                        .fontWeight(.medium)
                        .foregroundColor(gain >= 0 ? .green : .red)
                }

                HStack {
                    Text("Tax (\(taxRate)):")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(tax.formattedIndianCurrency(compact: true))
                        .font(.caption)
                        .fontWeight(.medium)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(12)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(Color(.systemGray6))
        )
    }
}

// MARK: - Actions Section

struct ActionsSection: View {
    let onBuy: () -> Void
    let onSell: () -> Void

    var body: some View {
        HStack(spacing: 12) {
            Button {
                onBuy()
            } label: {
                Label("Buy More", systemImage: "plus")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(.green)

            Button {
                onSell()
            } label: {
                Label("Sell", systemImage: "minus")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(.red)
        }
    }
}

// MARK: - Trade Preview Sheet

struct TradePreviewSheet: View {
    let holding: Holding
    let tradeType: HoldingDetailFullView.TradeType
    let taxLots: [TaxLot]

    @Environment(\.dismiss) private var dismiss
    @State private var quantity = ""
    @State private var selectedLotIds: Set<String> = []

    var maxSellQuantity: Decimal {
        holding.quantity
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    HStack {
                        Text("Symbol")
                        Spacer()
                        Text(holding.symbol)
                            .fontWeight(.semibold)
                    }

                    HStack {
                        Text("Current Price")
                        Spacer()
                        Text((holding.currentPrice ?? 0).formattedIndianCurrency())
                    }

                    if tradeType == .sell {
                        HStack {
                            Text("Available")
                            Spacer()
                            Text("\(maxSellQuantity.formattedQuantity()) shares")
                        }
                    }
                }

                Section("Order Details") {
                    TextField("Quantity", text: $quantity)
                        .keyboardType(.decimalPad)

                    if let qty = Decimal(string: quantity), let price = holding.currentPrice {
                        HStack {
                            Text("Estimated Value")
                            Spacer()
                            Text((qty * price).formattedIndianCurrency())
                                .fontWeight(.medium)
                        }
                    }
                }

                if tradeType == .sell && !taxLots.isEmpty {
                    Section("Select Tax Lots (FIFO default)") {
                        ForEach(taxLots) { lot in
                            HStack {
                                VStack(alignment: .leading) {
                                    Text("\(lot.quantity.formattedQuantity()) @ \(lot.purchasePrice.formattedIndianCurrency())")
                                        .font(.subheadline)
                                    if let date = lot.purchaseDate {
                                        Text(date.formatted(date: .abbreviated, time: .omitted))
                                            .font(.caption)
                                            .foregroundColor(.secondary)
                                    }
                                }

                                Spacer()

                                if selectedLotIds.contains(lot.id) {
                                    Image(systemName: "checkmark.circle.fill")
                                        .foregroundColor(.accentColor)
                                }
                            }
                            .contentShape(Rectangle())
                            .onTapGesture {
                                if selectedLotIds.contains(lot.id) {
                                    selectedLotIds.remove(lot.id)
                                } else {
                                    selectedLotIds.insert(lot.id)
                                }
                            }
                        }
                    }
                }
            }
            .navigationTitle(tradeType == .buy ? "Buy \(holding.symbol)" : "Sell \(holding.symbol)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }

                ToolbarItem(placement: .confirmationAction) {
                    Button("Preview") {
                        // Navigate to trade confirmation
                    }
                    .disabled(quantity.isEmpty)
                }
            }
        }
    }
}

// MARK: - View Model

@MainActor
class HoldingDetailViewModel: ObservableObject {
    let holding: Holding

    @Published var isLoading = false
    @Published var taxLots: [TaxLot] = []
    @Published var priceHistory: [PricePoint] = []
    @Published var portfolioWeight: Decimal?
    @Published var avgHoldingPeriod: String?
    @Published var dayPnl: Decimal?

    private let apiClient = APIClient.shared

    init(holding: Holding) {
        self.holding = holding
    }

    func loadDetails() async {
        isLoading = true

        await withTaskGroup(of: Void.self) { group in
            group.addTask { await self.loadTaxLots() }
            group.addTask { await self.loadPriceHistory() }
            group.addTask { await self.loadMetrics() }
        }

        isLoading = false
    }

    private func loadTaxLots() async {
        guard let holdingId = holding.id else { return }

        do {
            let endpoint = PortfolioEndpoints.taxLots(holdingId: holdingId)
            taxLots = try await apiClient.request(endpoint: endpoint, responseType: [TaxLot].self)

            // Calculate avg holding period
            if !taxLots.isEmpty {
                let totalDays = taxLots.compactMap { lot -> Int? in
                    guard let date = lot.purchaseDate else { return nil }
                    return Calendar.current.dateComponents([.day], from: date, to: Date()).day
                }.reduce(0, +)

                let avgDays = totalDays / max(1, taxLots.count)
                if avgDays > 365 {
                    avgHoldingPeriod = String(format: "%.1f years", Double(avgDays) / 365.0)
                } else if avgDays > 30 {
                    avgHoldingPeriod = "\(avgDays / 30) months"
                } else {
                    avgHoldingPeriod = "\(avgDays) days"
                }
            }
        } catch {
            print("Failed to load tax lots: \(error)")
        }
    }

    private func loadPriceHistory() async {
        // Load price history from API
        // For now, generate sample data
        priceHistory = (0..<30).map { day in
            let date = Calendar.current.date(byAdding: .day, value: -29 + day, to: Date()) ?? Date()
            let basePrice = Double(truncating: holding.averageCost as NSDecimalNumber)
            let variance = Double.random(in: -0.05...0.05)
            let price = Decimal(basePrice * (1 + variance))
            return PricePoint(date: date, price: price)
        }
    }

    private func loadMetrics() async {
        // Calculate day P&L
        if let dayChange = holding.dayChange {
            dayPnl = dayChange * holding.quantity
        }

        // Portfolio weight would be calculated from total portfolio value
        // For now, set a placeholder
        portfolioWeight = 10.5
    }
}

// MARK: - Supporting Types

struct PricePoint: Identifiable {
    let id = UUID()
    let date: Date
    let price: Decimal
}

#Preview {
    NavigationStack {
        HoldingDetailFullView(holding: Holding(
            id: "1",
            portfolioId: "1",
            symbol: "RELIANCE",
            name: "Reliance Industries Ltd",
            quantity: 100,
            averageCost: 2500,
            currentPrice: 2750,
            sector: "Energy",
            dayChange: 25,
            dayChangePercent: 0.92,
            fiftyTwoWeekHigh: 3000,
            fiftyTwoWeekLow: 2200
        ))
    }
}
