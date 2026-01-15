import SwiftUI

struct PortfolioListView: View {
    @StateObject private var viewModel = PortfolioListViewModel()
    @State private var showCreatePortfolio = false
    @State private var searchText = ""
    @State private var sortOption: SortOption = .value

    enum SortOption: String, CaseIterable {
        case value = "Value"
        case pnl = "P&L"
        case pnlPercent = "P&L %"
        case symbol = "Symbol"
    }

    var filteredHoldings: [Holding] {
        var holdings = viewModel.holdings

        if !searchText.isEmpty {
            holdings = holdings.filter {
                $0.symbol.localizedCaseInsensitiveContains(searchText) ||
                ($0.name?.localizedCaseInsensitiveContains(searchText) ?? false)
            }
        }

        switch sortOption {
        case .value:
            holdings.sort { ($0.currentPrice ?? 0) * $0.quantity > ($1.currentPrice ?? 0) * $1.quantity }
        case .pnl:
            holdings.sort { holding1, holding2 in
                let pnl1 = (holding1.currentPrice ?? 0) * holding1.quantity - holding1.averageCost * holding1.quantity
                let pnl2 = (holding2.currentPrice ?? 0) * holding2.quantity - holding2.averageCost * holding2.quantity
                return pnl1 > pnl2
            }
        case .pnlPercent:
            holdings.sort { holding1, holding2 in
                let pct1 = holding1.averageCost > 0 ? ((holding1.currentPrice ?? holding1.averageCost) - holding1.averageCost) / holding1.averageCost : 0
                let pct2 = holding2.averageCost > 0 ? ((holding2.currentPrice ?? holding2.averageCost) - holding2.averageCost) / holding2.averageCost : 0
                return pct1 > pct2
            }
        case .symbol:
            holdings.sort { $0.symbol < $1.symbol }
        }

        return holdings
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Portfolio Summary Header
                if let portfolio = viewModel.selectedPortfolio {
                    PortfolioHeaderView(
                        portfolio: portfolio,
                        totalValue: viewModel.totalValue,
                        totalPnl: viewModel.totalPnl,
                        dayPnl: viewModel.dayPnl
                    )
                }

                // Search and Sort
                HStack {
                    HStack {
                        Image(systemName: "magnifyingglass")
                            .foregroundColor(.secondary)
                        TextField("Search holdings", text: $searchText)
                    }
                    .padding(8)
                    .background(Color(.systemGray6))
                    .cornerRadius(8)

                    Menu {
                        ForEach(SortOption.allCases, id: \.self) { option in
                            Button {
                                sortOption = option
                            } label: {
                                HStack {
                                    Text(option.rawValue)
                                    if sortOption == option {
                                        Image(systemName: "checkmark")
                                    }
                                }
                            }
                        }
                    } label: {
                        Image(systemName: "arrow.up.arrow.down")
                            .foregroundColor(.accentColor)
                            .padding(8)
                            .background(Color(.systemGray6))
                            .cornerRadius(8)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 8)

                // Holdings List
                if viewModel.isLoading {
                    ProgressView()
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if filteredHoldings.isEmpty {
                    EmptyPortfolioView(onAddHolding: { showCreatePortfolio = true })
                } else {
                    List {
                        // Allocation Chart Section
                        Section {
                            AllocationChartView(holdings: filteredHoldings)
                                .frame(height: 200)
                        }
                        .listRowInsets(EdgeInsets())
                        .listRowBackground(Color.clear)

                        // Holdings Section
                        Section {
                            ForEach(filteredHoldings) { holding in
                                NavigationLink(destination: HoldingDetailFullView(holding: holding)) {
                                    HoldingListRow(holding: holding)
                                }
                            }
                        } header: {
                            HStack {
                                Text("Holdings (\(filteredHoldings.count))")
                                Spacer()
                                Text("Sorted by \(sortOption.rawValue)")
                                    .font(.caption2)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .listStyle(.insetGrouped)
                }
            }
            .navigationTitle("Portfolio")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button {
                            showCreatePortfolio = true
                        } label: {
                            Label("Add Holding", systemImage: "plus")
                        }

                        Button {
                            // Navigate to broker sync
                        } label: {
                            Label("Sync from Broker", systemImage: "arrow.triangle.2.circlepath")
                        }

                        Button {
                            // Import CSV
                        } label: {
                            Label("Import CSV", systemImage: "doc")
                        }
                    } label: {
                        Image(systemName: "plus.circle")
                    }
                }
            }
            .refreshable {
                await viewModel.refresh()
            }
            .sheet(isPresented: $showCreatePortfolio) {
                AddHoldingView(portfolioId: viewModel.selectedPortfolio?.id ?? "")
            }
        }
        .task {
            await viewModel.loadPortfolio()
        }
    }
}

// MARK: - Portfolio Header

struct PortfolioHeaderView: View {
    let portfolio: Portfolio
    let totalValue: Decimal
    let totalPnl: Decimal
    let dayPnl: Decimal

    var body: some View {
        VStack(spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(portfolio.name)
                        .font(.title3)
                        .fontWeight(.semibold)

                    Text(totalValue.formattedIndianCurrency())
                        .font(.title)
                        .fontWeight(.bold)
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 8) {
                    PnLBadge(label: "Total", value: totalPnl)
                    PnLBadge(label: "Today", value: dayPnl)
                }
            }
        }
        .padding(16)
        .background(Color(.systemBackground))
    }
}

struct PnLBadge: View {
    let label: String
    let value: Decimal

    var body: some View {
        HStack(spacing: 4) {
            Text(label)
                .font(.caption)
                .foregroundColor(.secondary)

            Text(value.formattedIndianCurrency(compact: true))
                .font(.caption)
                .fontWeight(.semibold)
                .foregroundColor(value >= 0 ? .green : .red)
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 4)
        .background(
            Capsule()
                .fill((value >= 0 ? Color.green : Color.red).opacity(0.1))
        )
    }
}

// MARK: - Holding List Row

struct HoldingListRow: View {
    let holding: Holding

    var currentValue: Decimal {
        (holding.currentPrice ?? 0) * holding.quantity
    }

    var pnl: Decimal {
        currentValue - (holding.averageCost * holding.quantity)
    }

    var pnlPercent: Decimal {
        guard holding.averageCost > 0 else { return 0 }
        return ((holding.currentPrice ?? holding.averageCost) - holding.averageCost) / holding.averageCost * 100
    }

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text(holding.symbol)
                    .font(.headline)

                if let name = holding.name {
                    Text(name)
                        .font(.caption)
                        .foregroundColor(.secondary)
                        .lineLimit(1)
                }

                HStack(spacing: 8) {
                    Text("Qty: \(holding.quantity.formattedQuantity())")
                    Text("Avg: \(holding.averageCost.formattedIndianCurrency())")
                }
                .font(.caption2)
                .foregroundColor(.secondary)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                Text(currentValue.formattedIndianCurrency())
                    .font(.subheadline)
                    .fontWeight(.semibold)

                if let currentPrice = holding.currentPrice {
                    Text("@ \(currentPrice.formattedIndianCurrency())")
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }

                HStack(spacing: 4) {
                    Image(systemName: pnl >= 0 ? "arrow.up.right" : "arrow.down.right")
                        .font(.caption2)
                    Text("\(pnl.formattedIndianCurrency(compact: true)) (\(pnlPercent.formattedPercent()))")
                }
                .font(.caption)
                .foregroundColor(pnl >= 0 ? .green : .red)
            }
        }
        .padding(.vertical, 4)
    }
}

// MARK: - Allocation Chart

struct AllocationChartView: View {
    let holdings: [Holding]

    var sectorAllocations: [(sector: String, value: Decimal, color: Color)] {
        var sectorTotals: [String: Decimal] = [:]

        for holding in holdings {
            let sector = holding.sector ?? "Other"
            let value = (holding.currentPrice ?? 0) * holding.quantity
            sectorTotals[sector, default: 0] += value
        }

        let colors: [Color] = [.blue, .green, .orange, .purple, .pink, .cyan, .yellow, .red, .mint, .indigo]
        var result: [(String, Decimal, Color)] = []

        for (index, (sector, value)) in sectorTotals.sorted(by: { $0.value > $1.value }).enumerated() {
            result.append((sector, value, colors[index % colors.count]))
        }

        return result
    }

    var totalValue: Decimal {
        sectorAllocations.reduce(0) { $0 + $1.value }
    }

    var body: some View {
        VStack(spacing: 12) {
            Text("Sector Allocation")
                .font(.headline)

            HStack(spacing: 20) {
                // Pie Chart
                ZStack {
                    ForEach(Array(pieSlices.enumerated()), id: \.offset) { index, slice in
                        PieSlice(
                            startAngle: slice.startAngle,
                            endAngle: slice.endAngle
                        )
                        .fill(sectorAllocations[index].color)
                    }
                }
                .frame(width: 120, height: 120)

                // Legend
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(Array(sectorAllocations.prefix(5).enumerated()), id: \.offset) { index, allocation in
                        HStack(spacing: 8) {
                            Circle()
                                .fill(allocation.color)
                                .frame(width: 10, height: 10)

                            Text(allocation.sector)
                                .font(.caption)
                                .lineLimit(1)

                            Spacer()

                            Text(percentage(for: allocation.value))
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }

                    if sectorAllocations.count > 5 {
                        Text("+\(sectorAllocations.count - 5) more")
                            .font(.caption2)
                            .foregroundColor(.secondary)
                    }
                }
                .frame(maxWidth: .infinity)
            }
            .padding(.horizontal, 16)
        }
        .padding(.vertical, 16)
    }

    var pieSlices: [(startAngle: Angle, endAngle: Angle)] {
        var slices: [(Angle, Angle)] = []
        var currentAngle = Angle.degrees(-90)

        for allocation in sectorAllocations {
            let percentage = totalValue > 0 ? Double(truncating: (allocation.value / totalValue) as NSDecimalNumber) : 0
            let angle = Angle.degrees(360 * percentage)
            slices.append((currentAngle, currentAngle + angle))
            currentAngle += angle
        }

        return slices
    }

    func percentage(for value: Decimal) -> String {
        guard totalValue > 0 else { return "0%" }
        let pct = Double(truncating: (value / totalValue * 100) as NSDecimalNumber)
        return String(format: "%.1f%%", pct)
    }
}

struct PieSlice: Shape {
    let startAngle: Angle
    let endAngle: Angle

    func path(in rect: CGRect) -> Path {
        var path = Path()
        let center = CGPoint(x: rect.midX, y: rect.midY)
        let radius = min(rect.width, rect.height) / 2

        path.move(to: center)
        path.addArc(center: center, radius: radius, startAngle: startAngle, endAngle: endAngle, clockwise: false)
        path.closeSubpath()

        return path
    }
}

// MARK: - Empty Portfolio View

struct EmptyPortfolioView: View {
    let onAddHolding: () -> Void

    var body: some View {
        VStack(spacing: 20) {
            Image(systemName: "chart.pie")
                .font(.system(size: 60))
                .foregroundColor(.secondary)

            Text("No holdings yet")
                .font(.title3)
                .fontWeight(.medium)

            Text("Add your first holding or connect a broker to sync your portfolio")
                .font(.subheadline)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 40)

            VStack(spacing: 12) {
                Button {
                    onAddHolding()
                } label: {
                    Label("Add Holding", systemImage: "plus")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)

                Button {
                    // Navigate to broker connection
                } label: {
                    Label("Connect Broker", systemImage: "link")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
            }
            .padding(.horizontal, 40)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

// MARK: - Add Holding View

struct AddHoldingView: View {
    let portfolioId: String
    @Environment(\.dismiss) private var dismiss

    @State private var symbol = ""
    @State private var quantity = ""
    @State private var averageCost = ""
    @State private var purchaseDate = Date()
    @State private var isLoading = false
    @State private var errorMessage: String?

    var body: some View {
        NavigationStack {
            Form {
                Section("Stock Details") {
                    TextField("Symbol (e.g., RELIANCE)", text: $symbol)
                        .textInputAutocapitalization(.characters)

                    TextField("Quantity", text: $quantity)
                        .keyboardType(.decimalPad)

                    TextField("Average Cost (₹)", text: $averageCost)
                        .keyboardType(.decimalPad)

                    DatePicker("Purchase Date", selection: $purchaseDate, displayedComponents: .date)
                }

                if let error = errorMessage {
                    Section {
                        Text(error)
                            .foregroundColor(.red)
                            .font(.caption)
                    }
                }
            }
            .navigationTitle("Add Holding")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }

                ToolbarItem(placement: .confirmationAction) {
                    Button("Add") {
                        addHolding()
                    }
                    .disabled(symbol.isEmpty || quantity.isEmpty || averageCost.isEmpty || isLoading)
                }
            }
            .overlay {
                if isLoading {
                    ProgressView()
                }
            }
        }
    }

    private func addHolding() {
        guard !symbol.isEmpty,
              let qty = Decimal(string: quantity),
              let cost = Decimal(string: averageCost) else {
            errorMessage = "Please fill all fields correctly"
            return
        }

        isLoading = true
        errorMessage = nil

        Task {
            // API call to add holding
            try? await Task.sleep(nanoseconds: 1_000_000_000) // Simulated delay
            isLoading = false
            dismiss()
        }
    }
}

// MARK: - View Model

@MainActor
class PortfolioListViewModel: ObservableObject {
    @Published var isLoading = false
    @Published var selectedPortfolio: Portfolio?
    @Published var holdings: [Holding] = []
    @Published var errorMessage: String?

    private let apiClient = APIClient.shared

    var totalValue: Decimal {
        holdings.reduce(0) { $0 + (($1.currentPrice ?? 0) * $1.quantity) }
    }

    var totalPnl: Decimal {
        holdings.reduce(0) { total, holding in
            let currentValue = (holding.currentPrice ?? 0) * holding.quantity
            let investedValue = holding.averageCost * holding.quantity
            return total + (currentValue - investedValue)
        }
    }

    var dayPnl: Decimal {
        holdings.reduce(0) { total, holding in
            let dayChange = (holding.dayChange ?? 0) * holding.quantity
            return total + dayChange
        }
    }

    func loadPortfolio() async {
        isLoading = true
        errorMessage = nil

        // Load portfolios and select first
        await loadSelectedPortfolio()

        // Load holdings
        if let portfolioId = selectedPortfolio?.id {
            await loadHoldings(portfolioId: portfolioId)
        }

        isLoading = false
    }

    func refresh() async {
        await loadPortfolio()
    }

    private func loadSelectedPortfolio() async {
        do {
            let endpoint = PortfolioEndpoints.list()
            let portfolios = try await apiClient.request(endpoint: endpoint, responseType: [Portfolio].self)

            if let savedId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId),
               let portfolio = portfolios.first(where: { $0.id == savedId }) {
                selectedPortfolio = portfolio
            } else {
                selectedPortfolio = portfolios.first
            }
        } catch {
            print("Failed to load portfolios: \(error)")
        }
    }

    private func loadHoldings(portfolioId: String) async {
        do {
            let endpoint = PortfolioEndpoints.holdings(portfolioId: portfolioId)
            holdings = try await apiClient.request(endpoint: endpoint, responseType: [Holding].self)
        } catch {
            print("Failed to load holdings: \(error)")
            errorMessage = "Failed to load holdings"
        }
    }
}

#Preview {
    PortfolioListView()
}
