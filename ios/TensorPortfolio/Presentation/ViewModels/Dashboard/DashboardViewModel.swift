import Foundation
import SwiftUI

@MainActor
class DashboardViewModel: ObservableObject {
    // MARK: - Published Properties

    @Published var isLoading: Bool = false
    @Published var isRefreshing: Bool = false
    @Published var errorMessage: String?

    @Published var portfolioSummary: PortfolioSummary?
    @Published var marketRegime: MarketRegimeData?
    @Published var topHoldings: [Holding] = []
    @Published var recentNotifications: [AppNotification] = []

    // Selected portfolio
    @Published var selectedPortfolioId: String?
    @Published var portfolios: [Portfolio] = []

    // MARK: - Dependencies

    private let apiClient = APIClient.shared

    // MARK: - Initialization

    init() {
        // Load saved portfolio ID
        selectedPortfolioId = UserDefaults.standard.string(forKey: Constants.UserDefaults.activePortfolioId)
    }

    // MARK: - Data Loading

    func loadDashboard() async {
        isLoading = true
        errorMessage = nil

        // Load portfolios first
        await loadPortfolios()

        // Load dashboard data in parallel
        await withTaskGroup(of: Void.self) { group in
            group.addTask { await self.loadPortfolioSummary() }
            group.addTask { await self.loadMarketRegime() }
            group.addTask { await self.loadTopHoldings() }
            group.addTask { await self.loadRecentNotifications() }
        }

        isLoading = false
    }

    func refresh() async {
        isRefreshing = true
        await loadDashboard()
        isRefreshing = false
    }

    // MARK: - Portfolio Loading

    private func loadPortfolios() async {
        do {
            let endpoint = PortfolioEndpoints.list()
            let response = try await apiClient.request(endpoint: endpoint, responseType: [Portfolio].self)
            portfolios = response

            // Select first portfolio if none selected
            if selectedPortfolioId == nil, let first = portfolios.first {
                selectPortfolio(first.id)
            }
        } catch {
            print("Failed to load portfolios: \(error)")
        }
    }

    func selectPortfolio(_ portfolioId: String) {
        selectedPortfolioId = portfolioId
        UserDefaults.standard.set(portfolioId, forKey: Constants.UserDefaults.activePortfolioId)

        Task {
            await loadPortfolioSummary()
            await loadTopHoldings()
        }
    }

    private func loadPortfolioSummary() async {
        guard let portfolioId = selectedPortfolioId else { return }

        do {
            let endpoint = MobileEndpoints.portfolioSummary(portfolioId: portfolioId)
            portfolioSummary = try await apiClient.request(endpoint: endpoint, responseType: PortfolioSummary.self)
        } catch {
            print("Failed to load portfolio summary: \(error)")
        }
    }

    private func loadMarketRegime() async {
        do {
            let endpoint = MobileEndpoints.marketRegime
            let response = try await apiClient.request(endpoint: endpoint, responseType: MarketRegimeResponse.self)
            marketRegime = MarketRegimeData(from: response)
        } catch {
            print("Failed to load market regime: \(error)")
        }
    }

    private func loadTopHoldings() async {
        guard let portfolioId = selectedPortfolioId else { return }

        do {
            let endpoint = PortfolioEndpoints.holdings(portfolioId: portfolioId)
            let holdings = try await apiClient.request(endpoint: endpoint, responseType: [Holding].self)

            // Sort by value and take top 5
            topHoldings = holdings
                .sorted { ($0.currentPrice ?? 0) * $0.quantity > ($1.currentPrice ?? 0) * $1.quantity }
                .prefix(5)
                .map { $0 }
        } catch {
            print("Failed to load holdings: \(error)")
        }
    }

    private func loadRecentNotifications() async {
        do {
            let endpoint = NotificationEndpoints.list(page: 1, pageSize: 3, unreadOnly: true)
            let response = try await apiClient.request(endpoint: endpoint, responseType: NotificationListResponse.self)
            recentNotifications = response.notifications
        } catch {
            print("Failed to load notifications: \(error)")
        }
    }
}

// MARK: - Supporting Types

struct MarketRegimeData {
    let regime: String
    let displayName: String
    let color: Color
    let confidence: Decimal
    let niftyValue: Decimal
    let niftyChange: Decimal
    let indiaVix: Decimal

    init(from response: MarketRegimeResponse) {
        self.regime = response.regime
        self.displayName = response.regimeDisplay
        self.confidence = response.confidence
        self.niftyValue = response.niftyValue
        self.niftyChange = response.niftyChangePercent
        self.indiaVix = response.indiaVix

        // Map regime to color
        switch response.regime {
        case "bull_low_vol":
            self.color = .green
        case "bull_high_vol":
            self.color = .orange
        case "bear_low_vol":
            self.color = .yellow
        case "bear_high_vol":
            self.color = .orange
        case "crisis":
            self.color = .red
        default:
            self.color = .gray
        }
    }
}

struct MarketRegimeResponse: Codable {
    let regime: String
    let regimeDisplay: String
    let confidence: Decimal
    let sinceDate: Date?
    let niftyValue: Decimal
    let niftyChangePercent: Decimal
    let indiaVix: Decimal

    enum CodingKeys: String, CodingKey {
        case regime
        case regimeDisplay = "regime_display"
        case confidence
        case sinceDate = "since_date"
        case niftyValue = "nifty_value"
        case niftyChangePercent = "nifty_change_percent"
        case indiaVix = "india_vix"
    }
}

struct NotificationListResponse: Codable {
    let notifications: [AppNotification]
    let total: Int
    let page: Int
    let pageSize: Int
    let unreadCount: Int

    enum CodingKeys: String, CodingKey {
        case notifications
        case total
        case page
        case pageSize = "page_size"
        case unreadCount = "unread_count"
    }
}

struct AppNotification: Codable, Identifiable {
    let id: String
    let title: String
    let body: String
    let notificationType: String
    let isRead: Bool
    let createdAt: Date
    let data: [String: String]?

    enum CodingKeys: String, CodingKey {
        case id
        case title
        case body
        case notificationType = "notification_type"
        case isRead = "is_read"
        case createdAt = "created_at"
        case data
    }
}
