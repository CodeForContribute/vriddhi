import WidgetKit
import SwiftUI

// MARK: - Timeline Provider

struct PortfolioProvider: TimelineProvider {
    func placeholder(in context: Context) -> PortfolioEntry {
        PortfolioEntry(
            date: Date(),
            portfolioValue: 1250000,
            dayPnL: 12500,
            dayPnLPercent: 1.01,
            topHoldings: [
                HoldingData(symbol: "RELIANCE", value: 145000, changePercent: 2.5),
                HoldingData(symbol: "TCS", value: 120000, changePercent: -0.8),
                HoldingData(symbol: "INFY", value: 95000, changePercent: 1.2)
            ],
            marketRegime: .bullLowVol
        )
    }

    func getSnapshot(in context: Context, completion: @escaping (PortfolioEntry) -> Void) {
        let entry = loadPortfolioData()
        completion(entry)
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<PortfolioEntry>) -> Void) {
        let entry = loadPortfolioData()

        // Refresh every 15 minutes during market hours, every hour otherwise
        let refreshInterval: TimeInterval = isMarketHours() ? 900 : 3600
        let nextUpdate = Date().addingTimeInterval(refreshInterval)

        let timeline = Timeline(entries: [entry], policy: .after(nextUpdate))
        completion(timeline)
    }

    private func loadPortfolioData() -> PortfolioEntry {
        // Load from shared UserDefaults (App Group)
        let defaults = UserDefaults(suiteName: "group.com.tensorportfolio")

        let portfolioValue = defaults?.double(forKey: "widget_portfolio_value") ?? 0
        let dayPnL = defaults?.double(forKey: "widget_day_pnl") ?? 0
        let dayPnLPercent = defaults?.double(forKey: "widget_day_pnl_percent") ?? 0
        let regimeString = defaults?.string(forKey: "widget_market_regime") ?? "bull_low_vol"

        // Parse top holdings from JSON
        var topHoldings: [HoldingData] = []
        if let holdingsData = defaults?.data(forKey: "widget_top_holdings"),
           let holdings = try? JSONDecoder().decode([HoldingData].self, from: holdingsData) {
            topHoldings = holdings
        }

        let regime = MarketRegime(rawValue: regimeString) ?? .bullLowVol

        return PortfolioEntry(
            date: Date(),
            portfolioValue: portfolioValue,
            dayPnL: dayPnL,
            dayPnLPercent: dayPnLPercent,
            topHoldings: topHoldings,
            marketRegime: regime
        )
    }

    private func isMarketHours() -> Bool {
        let calendar = Calendar.current
        let now = Date()
        let hour = calendar.component(.hour, from: now)
        let minute = calendar.component(.minute, from: now)
        let weekday = calendar.component(.weekday, from: now)

        // Weekend check (1 = Sunday, 7 = Saturday)
        if weekday == 1 || weekday == 7 { return false }

        // Market hours: 9:15 AM - 3:30 PM IST
        let currentMinutes = hour * 60 + minute
        let marketOpen = 9 * 60 + 15   // 9:15 AM
        let marketClose = 15 * 60 + 30 // 3:30 PM

        return currentMinutes >= marketOpen && currentMinutes <= marketClose
    }
}

// MARK: - Timeline Entry

struct PortfolioEntry: TimelineEntry {
    let date: Date
    let portfolioValue: Double
    let dayPnL: Double
    let dayPnLPercent: Double
    let topHoldings: [HoldingData]
    let marketRegime: MarketRegime
}

struct HoldingData: Codable, Identifiable {
    var id: String { symbol }
    let symbol: String
    let value: Double
    let changePercent: Double
}

enum MarketRegime: String {
    case bullLowVol = "bull_low_vol"
    case bullHighVol = "bull_high_vol"
    case bearLowVol = "bear_low_vol"
    case bearHighVol = "bear_high_vol"
    case crisis = "crisis"

    var displayName: String {
        switch self {
        case .bullLowVol: return "Bull - Low Vol"
        case .bullHighVol: return "Bull - High Vol"
        case .bearLowVol: return "Bear - Low Vol"
        case .bearHighVol: return "Bear - High Vol"
        case .crisis: return "Crisis"
        }
    }

    var color: Color {
        switch self {
        case .bullLowVol: return .green
        case .bullHighVol: return .orange
        case .bearLowVol: return .yellow
        case .bearHighVol: return .orange
        case .crisis: return .red
        }
    }
}

// MARK: - Widget Views

struct TensorPortfolioWidgetEntryView: View {
    var entry: PortfolioProvider.Entry
    @Environment(\.widgetFamily) var family

    var body: some View {
        switch family {
        case .systemSmall:
            SmallWidgetView(entry: entry)
        case .systemMedium:
            MediumWidgetView(entry: entry)
        case .systemLarge:
            LargeWidgetView(entry: entry)
        case .accessoryCircular:
            AccessoryCircularView(entry: entry)
        case .accessoryRectangular:
            AccessoryRectangularView(entry: entry)
        case .accessoryInline:
            AccessoryInlineView(entry: entry)
        default:
            SmallWidgetView(entry: entry)
        }
    }
}

// MARK: - Small Widget

struct SmallWidgetView: View {
    let entry: PortfolioEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            // Header
            HStack {
                Image(systemName: "chart.line.uptrend.xyaxis")
                    .font(.caption)
                    .foregroundColor(.accentColor)
                Text("Portfolio")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Spacer()

            // Portfolio Value
            Text(formatIndianCurrency(entry.portfolioValue))
                .font(.system(size: 20, weight: .bold))
                .minimumScaleFactor(0.7)
                .lineLimit(1)

            // Day P&L
            HStack(spacing: 4) {
                Image(systemName: entry.dayPnL >= 0 ? "arrow.up.right" : "arrow.down.right")
                    .font(.caption2)
                Text(formatIndianCurrency(abs(entry.dayPnL)))
                    .font(.caption)
                Text("(\(String(format: "%.2f", entry.dayPnLPercent))%)")
                    .font(.caption2)
            }
            .foregroundColor(entry.dayPnL >= 0 ? .green : .red)

            // Market Regime Indicator
            HStack(spacing: 4) {
                Circle()
                    .fill(entry.marketRegime.color)
                    .frame(width: 6, height: 6)
                Text(entry.marketRegime.displayName)
                    .font(.caption2)
                    .foregroundColor(.secondary)
            }
        }
        .padding()
        .containerBackground(.fill.tertiary, for: .widget)
    }
}

// MARK: - Medium Widget

struct MediumWidgetView: View {
    let entry: PortfolioEntry

    var body: some View {
        HStack(spacing: 16) {
            // Left side - Portfolio summary
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Image(systemName: "chart.line.uptrend.xyaxis")
                        .foregroundColor(.accentColor)
                    Text("Tensor Portfolio")
                        .font(.subheadline)
                        .fontWeight(.semibold)
                }

                Text(formatIndianCurrency(entry.portfolioValue))
                    .font(.title2)
                    .fontWeight(.bold)

                HStack(spacing: 4) {
                    Image(systemName: entry.dayPnL >= 0 ? "arrow.up.right" : "arrow.down.right")
                    Text(formatIndianCurrency(abs(entry.dayPnL)))
                    Text("(\(String(format: "%.2f", entry.dayPnLPercent))%)")
                }
                .font(.caption)
                .foregroundColor(entry.dayPnL >= 0 ? .green : .red)

                Spacer()

                HStack(spacing: 4) {
                    Circle()
                        .fill(entry.marketRegime.color)
                        .frame(width: 8, height: 8)
                    Text(entry.marketRegime.displayName)
                        .font(.caption2)
                        .foregroundColor(.secondary)
                }
            }

            Divider()

            // Right side - Top holdings
            VStack(alignment: .leading, spacing: 6) {
                Text("Top Holdings")
                    .font(.caption)
                    .foregroundColor(.secondary)

                ForEach(entry.topHoldings.prefix(3)) { holding in
                    HStack {
                        Text(holding.symbol)
                            .font(.caption)
                            .fontWeight(.medium)
                            .lineLimit(1)

                        Spacer()

                        Text("\(holding.changePercent >= 0 ? "+" : "")\(String(format: "%.1f", holding.changePercent))%")
                            .font(.caption2)
                            .foregroundColor(holding.changePercent >= 0 ? .green : .red)
                    }
                }

                Spacer()
            }
            .frame(maxWidth: .infinity)
        }
        .padding()
        .containerBackground(.fill.tertiary, for: .widget)
    }
}

// MARK: - Large Widget

struct LargeWidgetView: View {
    let entry: PortfolioEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            // Header
            HStack {
                Image(systemName: "chart.line.uptrend.xyaxis")
                    .font(.title3)
                    .foregroundColor(.accentColor)
                Text("Tensor Portfolio")
                    .font(.headline)

                Spacer()

                HStack(spacing: 4) {
                    Circle()
                        .fill(entry.marketRegime.color)
                        .frame(width: 8, height: 8)
                    Text(entry.marketRegime.displayName)
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            }

            Divider()

            // Portfolio Summary
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Total Value")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    Text(formatIndianCurrency(entry.portfolioValue))
                        .font(.title)
                        .fontWeight(.bold)
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 4) {
                    Text("Today's P&L")
                        .font(.caption)
                        .foregroundColor(.secondary)
                    HStack(spacing: 4) {
                        Image(systemName: entry.dayPnL >= 0 ? "arrow.up.right" : "arrow.down.right")
                        Text(formatIndianCurrency(abs(entry.dayPnL)))
                    }
                    .font(.title3)
                    .fontWeight(.semibold)
                    .foregroundColor(entry.dayPnL >= 0 ? .green : .red)

                    Text("(\(String(format: "%.2f", entry.dayPnLPercent))%)")
                        .font(.caption)
                        .foregroundColor(entry.dayPnL >= 0 ? .green : .red)
                }
            }

            Divider()

            // Holdings List
            Text("Top Holdings")
                .font(.subheadline)
                .fontWeight(.semibold)

            ForEach(entry.topHoldings) { holding in
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(holding.symbol)
                            .font(.subheadline)
                            .fontWeight(.medium)
                        Text(formatIndianCurrency(holding.value))
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }

                    Spacer()

                    Text("\(holding.changePercent >= 0 ? "+" : "")\(String(format: "%.2f", holding.changePercent))%")
                        .font(.subheadline)
                        .fontWeight(.medium)
                        .foregroundColor(holding.changePercent >= 0 ? .green : .red)
                }
                .padding(.vertical, 2)
            }

            Spacer()

            // Last updated
            Text("Updated \(entry.date, style: .time)")
                .font(.caption2)
                .foregroundColor(.secondary)
        }
        .padding()
        .containerBackground(.fill.tertiary, for: .widget)
    }
}

// MARK: - Lock Screen Widgets

struct AccessoryCircularView: View {
    let entry: PortfolioEntry

    var body: some View {
        Gauge(value: min(max(entry.dayPnLPercent, -5), 5), in: -5...5) {
            Image(systemName: "chart.line.uptrend.xyaxis")
        } currentValueLabel: {
            Text("\(String(format: "%.1f", entry.dayPnLPercent))%")
                .font(.caption2)
        }
        .gaugeStyle(.accessoryCircularCapacity)
        .tint(entry.dayPnL >= 0 ? .green : .red)
    }
}

struct AccessoryRectangularView: View {
    let entry: PortfolioEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Image(systemName: "chart.line.uptrend.xyaxis")
                Text("Portfolio")
                    .fontWeight(.semibold)
            }
            .font(.caption)

            Text(formatIndianCurrencyShort(entry.portfolioValue))
                .font(.headline)

            HStack {
                Image(systemName: entry.dayPnL >= 0 ? "arrow.up" : "arrow.down")
                Text("\(String(format: "%.2f", abs(entry.dayPnLPercent)))%")
            }
            .font(.caption2)
            .foregroundColor(entry.dayPnL >= 0 ? .green : .red)
        }
    }
}

struct AccessoryInlineView: View {
    let entry: PortfolioEntry

    var body: some View {
        HStack {
            Image(systemName: entry.dayPnL >= 0 ? "arrow.up.right" : "arrow.down.right")
            Text("\(formatIndianCurrencyShort(entry.portfolioValue)) (\(String(format: "%.1f", entry.dayPnLPercent))%)")
        }
    }
}

// MARK: - Helper Functions

func formatIndianCurrency(_ amount: Double) -> String {
    let formatter = NumberFormatter()
    formatter.numberStyle = .currency
    formatter.currencySymbol = "₹"
    formatter.maximumFractionDigits = 0

    // Indian numbering system
    if abs(amount) >= 10000000 { // 1 Crore
        return "₹\(String(format: "%.2f", amount / 10000000)) Cr"
    } else if abs(amount) >= 100000 { // 1 Lakh
        return "₹\(String(format: "%.2f", amount / 100000)) L"
    }

    return formatter.string(from: NSNumber(value: amount)) ?? "₹0"
}

func formatIndianCurrencyShort(_ amount: Double) -> String {
    if abs(amount) >= 10000000 {
        return "₹\(String(format: "%.1f", amount / 10000000))Cr"
    } else if abs(amount) >= 100000 {
        return "₹\(String(format: "%.1f", amount / 100000))L"
    } else if abs(amount) >= 1000 {
        return "₹\(String(format: "%.1f", amount / 1000))K"
    }
    return "₹\(Int(amount))"
}

// MARK: - Widget Configuration

@main
struct TensorPortfolioWidget: Widget {
    let kind: String = "TensorPortfolioWidget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: PortfolioProvider()) { entry in
            TensorPortfolioWidgetEntryView(entry: entry)
        }
        .configurationDisplayName("Portfolio Summary")
        .description("View your portfolio value and today's P&L at a glance.")
        .supportedFamilies([
            .systemSmall,
            .systemMedium,
            .systemLarge,
            .accessoryCircular,
            .accessoryRectangular,
            .accessoryInline
        ])
    }
}

// MARK: - Preview

#Preview(as: .systemSmall) {
    TensorPortfolioWidget()
} timeline: {
    PortfolioEntry(
        date: Date(),
        portfolioValue: 1250000,
        dayPnL: 12500,
        dayPnLPercent: 1.01,
        topHoldings: [
            HoldingData(symbol: "RELIANCE", value: 145000, changePercent: 2.5),
            HoldingData(symbol: "TCS", value: 120000, changePercent: -0.8),
            HoldingData(symbol: "INFY", value: 95000, changePercent: 1.2)
        ],
        marketRegime: .bullLowVol
    )
}

#Preview(as: .systemMedium) {
    TensorPortfolioWidget()
} timeline: {
    PortfolioEntry(
        date: Date(),
        portfolioValue: 1250000,
        dayPnL: -8500,
        dayPnLPercent: -0.68,
        topHoldings: [
            HoldingData(symbol: "RELIANCE", value: 145000, changePercent: 2.5),
            HoldingData(symbol: "TCS", value: 120000, changePercent: -0.8),
            HoldingData(symbol: "INFY", value: 95000, changePercent: 1.2)
        ],
        marketRegime: .bearLowVol
    )
}
