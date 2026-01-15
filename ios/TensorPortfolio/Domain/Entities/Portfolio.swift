import Foundation

// MARK: - Portfolio Entity

struct Portfolio: Codable, Identifiable, Equatable {
    let id: String
    let userId: String
    let name: String
    var description: String?
    let riskTolerance: String
    let constraints: [String: AnyCodable]?
    let isActive: Bool
    let createdAt: Date
    var updatedAt: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case userId = "user_id"
        case name
        case description
        case riskTolerance = "risk_tolerance"
        case constraints
        case isActive = "is_active"
        case createdAt = "created_at"
        case updatedAt = "updated_at"
    }

    static let preview = Portfolio(
        id: "preview-portfolio-id",
        userId: "preview-user-id",
        name: "My Portfolio",
        description: "Primary investment portfolio",
        riskTolerance: "moderate",
        constraints: nil,
        isActive: true,
        createdAt: Date(),
        updatedAt: nil
    )
}

// MARK: - Holding Entity

struct Holding: Codable, Identifiable, Equatable {
    let id: String
    let portfolioId: String
    let securityId: String
    let symbol: String
    let name: String
    let quantity: Decimal
    let averageCost: Decimal
    let currentPrice: Decimal?
    let currentWeight: Decimal?
    let targetWeight: Decimal?
    let sector: String?
    let exchange: String?
    let purchaseDate: Date?

    enum CodingKeys: String, CodingKey {
        case id
        case portfolioId = "portfolio_id"
        case securityId = "security_id"
        case symbol
        case name
        case quantity
        case averageCost = "average_cost"
        case currentPrice = "current_price"
        case currentWeight = "current_weight"
        case targetWeight = "target_weight"
        case sector
        case exchange
        case purchaseDate = "purchase_date"
    }

    // Computed properties
    var totalInvested: Decimal {
        return quantity * averageCost
    }

    var currentValue: Decimal {
        return quantity * (currentPrice ?? averageCost)
    }

    var unrealizedPnL: Decimal {
        return currentValue - totalInvested
    }

    var unrealizedPnLPercent: Decimal {
        guard totalInvested > 0 else { return 0 }
        return (unrealizedPnL / totalInvested) * 100
    }

    var holdingPeriodDays: Int? {
        guard let purchaseDate = purchaseDate else { return nil }
        return Calendar.current.dateComponents([.day], from: purchaseDate, to: Date()).day
    }

    var isLTCG: Bool {
        guard let days = holdingPeriodDays else { return false }
        return days >= Constants.IndianMarket.ltcgHoldingDays
    }

    var taxType: String {
        return isLTCG ? "LTCG" : "STCG"
    }

    static let preview = Holding(
        id: "preview-holding-id",
        portfolioId: "preview-portfolio-id",
        securityId: "preview-security-id",
        symbol: "RELIANCE",
        name: "Reliance Industries Ltd",
        quantity: 50,
        averageCost: 2400,
        currentPrice: 2650,
        currentWeight: 0.125,
        targetWeight: 0.10,
        sector: "Oil & Gas",
        exchange: "NSE",
        purchaseDate: Date().addingTimeInterval(-400 * 24 * 60 * 60)
    )
}

// MARK: - Portfolio Summary

struct PortfolioSummary: Codable {
    let portfolioId: String
    let portfolioName: String
    let totalValue: Decimal
    let totalInvested: Decimal
    let totalPnL: Decimal
    let totalPnLPercent: Decimal
    let dayPnL: Decimal
    let dayPnLPercent: Decimal
    let holdingsCount: Int
    let topGainer: HoldingSummary?
    let topLoser: HoldingSummary?
    let sectorAllocation: [SectorWeight]
    let lastUpdated: Date

    enum CodingKeys: String, CodingKey {
        case portfolioId = "portfolio_id"
        case portfolioName = "portfolio_name"
        case totalValue = "total_value"
        case totalInvested = "total_invested"
        case totalPnL = "total_pnl"
        case totalPnLPercent = "total_pnl_percent"
        case dayPnL = "day_pnl"
        case dayPnLPercent = "day_pnl_percent"
        case holdingsCount = "holdings_count"
        case topGainer = "top_gainer"
        case topLoser = "top_loser"
        case sectorAllocation = "sector_allocation"
        case lastUpdated = "last_updated"
    }
}

struct HoldingSummary: Codable, Equatable {
    let symbol: String
    let name: String
    let quantity: Decimal
    let currentValue: Decimal
    let pnl: Decimal
    let pnlPercent: Decimal

    enum CodingKeys: String, CodingKey {
        case symbol
        case name
        case quantity
        case currentValue = "current_value"
        case pnl
        case pnlPercent = "pnl_percent"
    }
}

struct SectorWeight: Codable, Identifiable, Equatable {
    let sector: String
    let weight: Decimal
    let value: Decimal

    var id: String { sector }
}

// MARK: - Tax Lot

struct TaxLot: Codable, Identifiable {
    let id: String
    let portfolioId: String
    let securityId: String
    let symbol: String
    let purchaseDate: Date
    let purchasePrice: Decimal
    let quantity: Decimal
    let remainingQuantity: Decimal
    let costBasis: Decimal
    let costPerUnit: Decimal
    let fmvGrandfathering: Decimal?
    let isClosed: Bool

    enum CodingKeys: String, CodingKey {
        case id
        case portfolioId = "portfolio_id"
        case securityId = "security_id"
        case symbol
        case purchaseDate = "purchase_date"
        case purchasePrice = "purchase_price"
        case quantity
        case remainingQuantity = "remaining_quantity"
        case costBasis = "cost_basis"
        case costPerUnit = "cost_per_unit"
        case fmvGrandfathering = "fmv_grandfathering"
        case isClosed = "is_closed"
    }

    var holdingPeriodDays: Int {
        return Calendar.current.dateComponents([.day], from: purchaseDate, to: Date()).day ?? 0
    }

    var isLTCG: Bool {
        return holdingPeriodDays >= Constants.IndianMarket.ltcgHoldingDays
    }
}

// MARK: - AnyCodable Helper

struct AnyCodable: Codable, Equatable {
    let value: Any

    init(_ value: Any) {
        self.value = value
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()

        if let intValue = try? container.decode(Int.self) {
            value = intValue
        } else if let doubleValue = try? container.decode(Double.self) {
            value = doubleValue
        } else if let stringValue = try? container.decode(String.self) {
            value = stringValue
        } else if let boolValue = try? container.decode(Bool.self) {
            value = boolValue
        } else if let arrayValue = try? container.decode([AnyCodable].self) {
            value = arrayValue.map { $0.value }
        } else if let dictValue = try? container.decode([String: AnyCodable].self) {
            value = dictValue.mapValues { $0.value }
        } else {
            value = NSNull()
        }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()

        switch value {
        case let intValue as Int:
            try container.encode(intValue)
        case let doubleValue as Double:
            try container.encode(doubleValue)
        case let stringValue as String:
            try container.encode(stringValue)
        case let boolValue as Bool:
            try container.encode(boolValue)
        default:
            try container.encodeNil()
        }
    }

    static func == (lhs: AnyCodable, rhs: AnyCodable) -> Bool {
        switch (lhs.value, rhs.value) {
        case let (l as Int, r as Int):
            return l == r
        case let (l as Double, r as Double):
            return l == r
        case let (l as String, r as String):
            return l == r
        case let (l as Bool, r as Bool):
            return l == r
        default:
            return false
        }
    }
}
