import SwiftUI

struct DashboardView: View {
    @StateObject private var viewModel = DashboardViewModel()
    @State private var showPortfolioSelector = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 16) {
                    // Market Regime Banner
                    if let regime = viewModel.marketRegime {
                        MarketRegimeBanner(regime: regime)
                    }

                    // Portfolio Summary Card
                    if let summary = viewModel.portfolioSummary {
                        PortfolioSummaryCard(summary: summary)
                    } else if viewModel.isLoading {
                        PortfolioSummaryCardSkeleton()
                    }

                    // Quick Actions
                    QuickActionsRow()

                    // Top Holdings
                    TopHoldingsSection(
                        holdings: viewModel.topHoldings,
                        isLoading: viewModel.isLoading
                    )

                    // Recent Notifications
                    if !viewModel.recentNotifications.isEmpty {
                        RecentNotificationsSection(
                            notifications: viewModel.recentNotifications
                        )
                    }
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 20)
            }
            .refreshable {
                await viewModel.refresh()
            }
            .navigationTitle("Dashboard")
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    PortfolioSelectorButton(
                        portfolios: viewModel.portfolios,
                        selectedId: viewModel.selectedPortfolioId,
                        onSelect: { viewModel.selectPortfolio($0) }
                    )
                }
                ToolbarItem(placement: .topBarTrailing) {
                    NavigationLink(destination: NotificationsView()) {
                        Image(systemName: "bell")
                            .foregroundColor(.primary)
                    }
                }
            }
        }
        .task {
            await viewModel.loadDashboard()
        }
    }
}

// MARK: - Market Regime Banner

struct MarketRegimeBanner: View {
    let regime: MarketRegimeData

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Market Regime")
                        .font(.caption)
                        .foregroundColor(.secondary)

                    HStack(spacing: 8) {
                        Circle()
                            .fill(regime.color)
                            .frame(width: 10, height: 10)

                        Text(regime.displayName)
                            .font(.headline)
                            .fontWeight(.semibold)
                    }
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 4) {
                    Text("NIFTY 50")
                        .font(.caption)
                        .foregroundColor(.secondary)

                    HStack(spacing: 4) {
                        Text(regime.niftyValue.formattedIndian())
                            .font(.headline)
                            .fontWeight(.medium)

                        Text(regime.niftyChange.formattedPercent())
                            .font(.subheadline)
                            .foregroundColor(regime.niftyChange >= 0 ? .green : .red)
                    }
                }
            }

            HStack {
                Label("Confidence: \(regime.confidence.formattedPercent())", systemImage: "chart.bar")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Spacer()

                Label("VIX: \(regime.indiaVix.formattedDecimal())", systemImage: "waveform.path.ecg")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
        .padding(16)
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(regime.color.opacity(0.1))
        )
        .overlay(
            RoundedRectangle(cornerRadius: 12)
                .stroke(regime.color.opacity(0.3), lineWidth: 1)
        )
    }
}

// MARK: - Portfolio Summary Card

struct PortfolioSummaryCard: View {
    let summary: PortfolioSummary

    var body: some View {
        VStack(spacing: 16) {
            // Total Value
            VStack(spacing: 4) {
                Text("Total Portfolio Value")
                    .font(.caption)
                    .foregroundColor(.secondary)

                Text(summary.totalValue.formattedIndianCurrency())
                    .font(.system(size: 32, weight: .bold))
            }

            Divider()

            // P&L Row
            HStack(spacing: 24) {
                PnLItem(
                    title: "Total P&L",
                    value: summary.totalPnl,
                    percentage: summary.totalPnlPercent
                )

                Divider()
                    .frame(height: 40)

                PnLItem(
                    title: "Today's P&L",
                    value: summary.dayPnl,
                    percentage: summary.dayPnlPercent
                )
            }

            Divider()

            // Stats Row
            HStack {
                StatItem(title: "Holdings", value: "\(summary.holdingsCount)")
                Spacer()
                StatItem(title: "Invested", value: summary.investedValue.formattedIndianCurrency(compact: true))
                Spacer()
                StatItem(title: "Current", value: summary.currentValue.formattedIndianCurrency(compact: true))
            }

            // Top Gainer/Loser
            if summary.topGainer != nil || summary.topLoser != nil {
                Divider()

                HStack(spacing: 16) {
                    if let gainer = summary.topGainer {
                        TopMoverItem(holding: gainer, isGainer: true)
                    }

                    if let loser = summary.topLoser {
                        TopMoverItem(holding: loser, isGainer: false)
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

struct PnLItem: View {
    let title: String
    let value: Decimal
    let percentage: Decimal?

    var body: some View {
        VStack(spacing: 4) {
            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)

            Text(value.formattedIndianCurrency())
                .font(.headline)
                .foregroundColor(value >= 0 ? .green : .red)

            if let pct = percentage {
                Text(pct.formattedPercent())
                    .font(.caption)
                    .foregroundColor(value >= 0 ? .green : .red)
            }
        }
    }
}

struct StatItem: View {
    let title: String
    let value: String

    var body: some View {
        VStack(spacing: 4) {
            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)
            Text(value)
                .font(.subheadline)
                .fontWeight(.medium)
        }
    }
}

struct TopMoverItem: View {
    let holding: HoldingSummary
    let isGainer: Bool

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                Text(isGainer ? "Top Gainer" : "Top Loser")
                    .font(.caption2)
                    .foregroundColor(.secondary)
                Text(holding.symbol)
                    .font(.caption)
                    .fontWeight(.medium)
            }

            Spacer()

            Text(holding.dayChangePercent.formattedPercent())
                .font(.caption)
                .fontWeight(.semibold)
                .foregroundColor(isGainer ? .green : .red)
        }
        .padding(10)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill((isGainer ? Color.green : Color.red).opacity(0.1))
        )
    }
}

struct PortfolioSummaryCardSkeleton: View {
    var body: some View {
        VStack(spacing: 16) {
            ShimmerView()
                .frame(height: 60)

            Divider()

            HStack {
                ShimmerView()
                    .frame(height: 50)
                ShimmerView()
                    .frame(height: 50)
            }

            Divider()

            HStack {
                ShimmerView()
                    .frame(height: 40)
                ShimmerView()
                    .frame(height: 40)
                ShimmerView()
                    .frame(height: 40)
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

// MARK: - Quick Actions

struct QuickActionsRow: View {
    var body: some View {
        HStack(spacing: 12) {
            QuickActionButton(
                icon: "chart.line.uptrend.xyaxis",
                title: "Optimize",
                color: .blue
            ) {
                // Navigate to optimize
            }

            QuickActionButton(
                icon: "plus.circle",
                title: "Add Holding",
                color: .green
            ) {
                // Navigate to add holding
            }

            QuickActionButton(
                icon: "link",
                title: "Connect",
                color: .purple
            ) {
                // Navigate to broker connect
            }

            QuickActionButton(
                icon: "chart.pie",
                title: "Analyze",
                color: .orange
            ) {
                // Navigate to analyze
            }
        }
    }
}

struct QuickActionButton: View {
    let icon: String
    let title: String
    let color: Color
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 8) {
                Image(systemName: icon)
                    .font(.title2)
                    .foregroundColor(color)
                    .frame(width: 44, height: 44)
                    .background(color.opacity(0.15))
                    .clipShape(Circle())

                Text(title)
                    .font(.caption)
                    .foregroundColor(.primary)
            }
            .frame(maxWidth: .infinity)
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Top Holdings Section

struct TopHoldingsSection: View {
    let holdings: [Holding]
    let isLoading: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Top Holdings")
                    .font(.headline)

                Spacer()

                NavigationLink(destination: PortfolioView()) {
                    Text("View All")
                        .font(.subheadline)
                        .foregroundColor(.accentColor)
                }
            }

            if isLoading {
                ForEach(0..<3, id: \.self) { _ in
                    HoldingRowSkeleton()
                }
            } else if holdings.isEmpty {
                EmptyHoldingsView()
            } else {
                ForEach(holdings) { holding in
                    NavigationLink(destination: HoldingDetailView(holding: holding)) {
                        HoldingRow(holding: holding)
                    }
                    .buttonStyle(.plain)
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

struct HoldingRow: View {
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
                    .font(.subheadline)
                    .fontWeight(.semibold)

                Text("\(holding.quantity.formattedQuantity()) shares")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                Text(currentValue.formattedIndianCurrency())
                    .font(.subheadline)
                    .fontWeight(.medium)

                HStack(spacing: 4) {
                    Text(pnl.formattedIndianCurrency(compact: true))
                    Text("(\(pnlPercent.formattedPercent()))")
                }
                .font(.caption)
                .foregroundColor(pnl >= 0 ? .green : .red)
            }
        }
        .padding(.vertical, 8)
    }
}

struct HoldingRowSkeleton: View {
    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                ShimmerView()
                    .frame(width: 80, height: 16)
                ShimmerView()
                    .frame(width: 60, height: 12)
            }

            Spacer()

            VStack(alignment: .trailing, spacing: 4) {
                ShimmerView()
                    .frame(width: 100, height: 16)
                ShimmerView()
                    .frame(width: 70, height: 12)
            }
        }
        .padding(.vertical, 8)
    }
}

struct EmptyHoldingsView: View {
    var body: some View {
        VStack(spacing: 12) {
            Image(systemName: "tray")
                .font(.largeTitle)
                .foregroundColor(.secondary)

            Text("No holdings yet")
                .font(.subheadline)
                .foregroundColor(.secondary)

            Button("Connect Broker") {
                // Navigate to broker connection
            }
            .font(.subheadline)
            .foregroundColor(.accentColor)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 24)
    }
}

// MARK: - Recent Notifications Section

struct RecentNotificationsSection: View {
    let notifications: [AppNotification]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Recent Alerts")
                    .font(.headline)

                Spacer()

                NavigationLink(destination: NotificationsView()) {
                    Text("View All")
                        .font(.subheadline)
                        .foregroundColor(.accentColor)
                }
            }

            ForEach(notifications) { notification in
                NotificationRow(notification: notification)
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

struct NotificationRow: View {
    let notification: AppNotification

    var iconName: String {
        switch notification.notificationType {
        case "trade": return "arrow.left.arrow.right"
        case "alert": return "exclamationmark.triangle"
        case "portfolio": return "chart.pie"
        default: return "bell"
        }
    }

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: iconName)
                .font(.subheadline)
                .foregroundColor(.accentColor)
                .frame(width: 32, height: 32)
                .background(Color.accentColor.opacity(0.1))
                .clipShape(Circle())

            VStack(alignment: .leading, spacing: 4) {
                Text(notification.title)
                    .font(.subheadline)
                    .fontWeight(.medium)

                Text(notification.body)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .lineLimit(2)

                Text(notification.createdAt.relativeTime())
                    .font(.caption2)
                    .foregroundColor(.secondary)
            }

            Spacer()

            if !notification.isRead {
                Circle()
                    .fill(Color.accentColor)
                    .frame(width: 8, height: 8)
            }
        }
        .padding(.vertical, 4)
    }
}

// MARK: - Portfolio Selector

struct PortfolioSelectorButton: View {
    let portfolios: [Portfolio]
    let selectedId: String?
    let onSelect: (String) -> Void

    @State private var showSelector = false

    var selectedPortfolio: Portfolio? {
        portfolios.first { $0.id == selectedId }
    }

    var body: some View {
        Button {
            showSelector = true
        } label: {
            HStack(spacing: 4) {
                Text(selectedPortfolio?.name ?? "Select Portfolio")
                    .font(.subheadline)
                    .fontWeight(.medium)
                Image(systemName: "chevron.down")
                    .font(.caption)
            }
        }
        .sheet(isPresented: $showSelector) {
            PortfolioSelectorSheet(
                portfolios: portfolios,
                selectedId: selectedId,
                onSelect: { id in
                    onSelect(id)
                    showSelector = false
                }
            )
            .presentationDetents([.medium])
        }
    }
}

struct PortfolioSelectorSheet: View {
    let portfolios: [Portfolio]
    let selectedId: String?
    let onSelect: (String) -> Void

    var body: some View {
        NavigationStack {
            List(portfolios) { portfolio in
                Button {
                    onSelect(portfolio.id)
                } label: {
                    HStack {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(portfolio.name)
                                .font(.headline)
                            if let desc = portfolio.description {
                                Text(desc)
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }

                        Spacer()

                        if portfolio.id == selectedId {
                            Image(systemName: "checkmark")
                                .foregroundColor(.accentColor)
                        }
                    }
                }
                .buttonStyle(.plain)
            }
            .navigationTitle("Select Portfolio")
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

// MARK: - Shimmer View

struct ShimmerView: View {
    @State private var isAnimating = false

    var body: some View {
        RoundedRectangle(cornerRadius: 4)
            .fill(Color.gray.opacity(0.3))
            .overlay(
                RoundedRectangle(cornerRadius: 4)
                    .fill(
                        LinearGradient(
                            gradient: Gradient(colors: [.clear, .white.opacity(0.4), .clear]),
                            startPoint: .leading,
                            endPoint: .trailing
                        )
                    )
                    .offset(x: isAnimating ? 200 : -200)
            )
            .clipped()
            .onAppear {
                withAnimation(.linear(duration: 1.5).repeatForever(autoreverses: false)) {
                    isAnimating = true
                }
            }
    }
}

// MARK: - Placeholder Views

struct NotificationsView: View {
    var body: some View {
        Text("Notifications")
            .navigationTitle("Notifications")
    }
}

struct PortfolioView: View {
    var body: some View {
        Text("Portfolio")
            .navigationTitle("Portfolio")
    }
}

struct HoldingDetailView: View {
    let holding: Holding

    var body: some View {
        Text("Holding Detail: \(holding.symbol)")
            .navigationTitle(holding.symbol)
    }
}

// MARK: - Extensions

extension Decimal {
    func formattedIndian() -> String {
        let formatter = NumberFormatter()
        formatter.numberStyle = .decimal
        formatter.maximumFractionDigits = 2
        formatter.groupingSeparator = ","
        formatter.groupingSize = 3
        formatter.secondaryGroupingSize = 2
        return formatter.string(from: self as NSDecimalNumber) ?? "\(self)"
    }

    func formattedIndianCurrency(compact: Bool = false) -> String {
        let absValue = abs(Double(truncating: self as NSDecimalNumber))
        let sign = self < 0 ? "-" : ""

        if compact {
            if absValue >= 10_000_000 {
                return "\(sign)\(String(format: "%.2f", absValue / 10_000_000)) Cr"
            } else if absValue >= 100_000 {
                return "\(sign)\(String(format: "%.2f", absValue / 100_000)) L"
            } else if absValue >= 1000 {
                return "\(sign)\(String(format: "%.2f", absValue / 1000)) K"
            }
        }

        let formatter = NumberFormatter()
        formatter.numberStyle = .currency
        formatter.currencySymbol = "\(sign)"
        formatter.maximumFractionDigits = 2
        formatter.groupingSeparator = ","
        formatter.groupingSize = 3
        formatter.secondaryGroupingSize = 2
        return formatter.string(from: NSDecimalNumber(decimal: abs(self))) ?? "\(self)"
    }

    func formattedPercent() -> String {
        let value = Double(truncating: self as NSDecimalNumber)
        let sign = value >= 0 ? "+" : ""
        return "\(sign)\(String(format: "%.2f", value))%"
    }

    func formattedDecimal() -> String {
        return String(format: "%.2f", Double(truncating: self as NSDecimalNumber))
    }

    func formattedQuantity() -> String {
        let value = Double(truncating: self as NSDecimalNumber)
        if value == floor(value) {
            return String(format: "%.0f", value)
        }
        return String(format: "%.2f", value)
    }
}

extension Date {
    func relativeTime() -> String {
        let formatter = RelativeDateTimeFormatter()
        formatter.unitsStyle = .abbreviated
        return formatter.localizedString(for: self, relativeTo: Date())
    }
}

// MARK: - Supporting Types

struct HoldingSummary: Codable {
    let symbol: String
    let dayChangePercent: Decimal

    enum CodingKeys: String, CodingKey {
        case symbol
        case dayChangePercent = "day_change_percent"
    }
}

#Preview {
    DashboardView()
}
