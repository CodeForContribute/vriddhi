import SwiftUI

struct TradeExecutionView: View {
    let symbol: String
    let side: TradeSide
    let holding: Holding?

    @StateObject private var viewModel: TradeExecutionViewModel
    @Environment(\.dismiss) private var dismiss
    @State private var showTOTPSheet = false

    init(symbol: String, side: TradeSide, holding: Holding? = nil) {
        self.symbol = symbol
        self.side = side
        self.holding = holding
        _viewModel = StateObject(wrappedValue: TradeExecutionViewModel(symbol: symbol, side: side, holding: holding))
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Symbol Header
                SymbolHeaderView(
                    symbol: symbol,
                    name: holding?.name,
                    currentPrice: viewModel.currentPrice,
                    dayChange: viewModel.dayChange,
                    dayChangePercent: viewModel.dayChangePercent
                )

                Divider()

                ScrollView {
                    VStack(spacing: 20) {
                        // Order Type Selector
                        OrderTypePicker(
                            selectedType: $viewModel.orderType,
                            limitPrice: $viewModel.limitPrice
                        )

                        // Quantity Input
                        QuantityInputView(
                            quantity: $viewModel.quantity,
                            maxQuantity: side == .sell ? holding?.quantity : nil,
                            currentPrice: viewModel.currentPrice
                        )

                        // Order Preview
                        if viewModel.preview != nil {
                            TradePreviewCard(preview: viewModel.preview!)
                        }

                        // Tax Impact (for sell orders)
                        if side == .sell, let taxImpact = viewModel.preview?.taxImpact {
                            TaxImpactCard(taxImpact: taxImpact)
                        }
                    }
                    .padding(20)
                }

                // Bottom Action
                VStack(spacing: 12) {
                    if let error = viewModel.errorMessage {
                        Text(error)
                            .font(.caption)
                            .foregroundColor(.red)
                    }

                    Button {
                        if viewModel.preview != nil {
                            showTOTPSheet = true
                        } else {
                            Task { await viewModel.previewTrade() }
                        }
                    } label: {
                        if viewModel.isLoading {
                            ProgressView()
                                .progressViewStyle(.circular)
                                .frame(maxWidth: .infinity)
                        } else {
                            Text(viewModel.preview != nil ? "Place \(side.rawValue.capitalized) Order" : "Preview Order")
                                .fontWeight(.semibold)
                                .frame(maxWidth: .infinity)
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(side == .buy ? .green : .red)
                    .controlSize(.large)
                    .disabled(!viewModel.isValidOrder || viewModel.isLoading)
                }
                .padding(20)
                .background(Color(.systemBackground))
            }
            .navigationTitle("\(side.rawValue.capitalized) \(symbol)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
            .sheet(isPresented: $showTOTPSheet) {
                TOTPVerificationSheet(
                    onVerify: { code in
                        Task {
                            if await viewModel.executeTrade(totpCode: code) {
                                dismiss()
                            }
                        }
                    }
                )
            }
        }
        .task {
            await viewModel.loadQuote()
        }
    }
}

// MARK: - Symbol Header

struct SymbolHeaderView: View {
    let symbol: String
    let name: String?
    let currentPrice: Decimal?
    let dayChange: Decimal?
    let dayChangePercent: Decimal?

    var body: some View {
        HStack {
            VStack(alignment: .leading, spacing: 4) {
                Text(symbol)
                    .font(.title2)
                    .fontWeight(.bold)

                if let name = name {
                    Text(name)
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
            }

            Spacer()

            if let price = currentPrice {
                VStack(alignment: .trailing, spacing: 4) {
                    Text(price.formattedIndianCurrency())
                        .font(.title2)
                        .fontWeight(.bold)

                    if let change = dayChange, let pct = dayChangePercent {
                        HStack(spacing: 4) {
                            Image(systemName: change >= 0 ? "arrow.up" : "arrow.down")
                                .font(.caption)
                            Text("\(change.formattedIndianCurrency()) (\(pct.formattedPercent()))")
                        }
                        .font(.caption)
                        .foregroundColor(change >= 0 ? .green : .red)
                    }
                }
            }
        }
        .padding(20)
        .background(Color(.systemBackground))
    }
}

// MARK: - Order Type Picker

struct OrderTypePicker: View {
    @Binding var selectedType: OrderType
    @Binding var limitPrice: String

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Order Type")
                .font(.subheadline)
                .fontWeight(.medium)

            Picker("Order Type", selection: $selectedType) {
                ForEach(OrderType.allCases, id: \.self) { type in
                    Text(type.displayName).tag(type)
                }
            }
            .pickerStyle(.segmented)

            if selectedType == .limit {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Limit Price")
                        .font(.subheadline)
                        .foregroundColor(.secondary)

                    HStack {
                        Text("")
                            .foregroundColor(.secondary)

                        TextField("0.00", text: $limitPrice)
                            .keyboardType(.decimalPad)
                    }
                    .padding()
                    .background(
                        RoundedRectangle(cornerRadius: 12)
                            .fill(Color(.systemGray6))
                    )
                }
            }
        }
    }
}

// MARK: - Quantity Input

struct QuantityInputView: View {
    @Binding var quantity: String
    let maxQuantity: Decimal?
    let currentPrice: Decimal?

    var quantityValue: Decimal {
        Decimal(string: quantity) ?? 0
    }

    var estimatedValue: Decimal {
        (currentPrice ?? 0) * quantityValue
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Quantity")
                    .font(.subheadline)
                    .fontWeight(.medium)

                Spacer()

                if let max = maxQuantity {
                    Button("Max: \(max.formattedQuantity())") {
                        quantity = max.formattedQuantity()
                    }
                    .font(.caption)
                }
            }

            HStack {
                Button {
                    if let current = Int(quantity), current > 1 {
                        quantity = String(current - 1)
                    }
                } label: {
                    Image(systemName: "minus.circle.fill")
                        .font(.title2)
                        .foregroundColor(.accentColor)
                }

                TextField("0", text: $quantity)
                    .keyboardType(.numberPad)
                    .multilineTextAlignment(.center)
                    .font(.title)
                    .fontWeight(.bold)
                    .frame(minWidth: 100)

                Button {
                    if let current = Int(quantity) {
                        let newValue = current + 1
                        if let max = maxQuantity, Decimal(newValue) > max {
                            return
                        }
                        quantity = String(newValue)
                    } else {
                        quantity = "1"
                    }
                } label: {
                    Image(systemName: "plus.circle.fill")
                        .font(.title2)
                        .foregroundColor(.accentColor)
                }
            }
            .padding()
            .background(
                RoundedRectangle(cornerRadius: 12)
                    .fill(Color(.systemGray6))
            )

            // Quick quantity buttons
            HStack(spacing: 8) {
                QuickQuantityButton(label: "10", quantity: $quantity)
                QuickQuantityButton(label: "25", quantity: $quantity)
                QuickQuantityButton(label: "50", quantity: $quantity)
                QuickQuantityButton(label: "100", quantity: $quantity)
            }

            // Estimated value
            if quantityValue > 0 {
                HStack {
                    Text("Estimated Value")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                    Spacer()
                    Text(estimatedValue.formattedIndianCurrency())
                        .font(.subheadline)
                        .fontWeight(.semibold)
                }
                .padding(.top, 8)
            }
        }
    }
}

struct QuickQuantityButton: View {
    let label: String
    @Binding var quantity: String

    var body: some View {
        Button {
            quantity = label
        } label: {
            Text(label)
                .font(.caption)
                .fontWeight(.medium)
                .padding(.horizontal, 12)
                .padding(.vertical, 8)
                .background(
                    RoundedRectangle(cornerRadius: 8)
                        .fill(Color(.systemGray5))
                )
        }
        .buttonStyle(.plain)
    }
}

// MARK: - Trade Preview Card

struct TradePreviewCard: View {
    let preview: TradePreview

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Order Summary")
                .font(.headline)

            VStack(spacing: 12) {
                PreviewRow(label: "Trade Value", value: preview.tradeValue.formattedIndianCurrency())

                Divider()

                VStack(spacing: 8) {
                    PreviewRow(label: "Brokerage", value: preview.charges.brokerage.formattedIndianCurrency())
                    PreviewRow(label: "STT", value: preview.charges.stt.formattedIndianCurrency())
                    PreviewRow(label: "Exchange Charges", value: preview.charges.exchangeCharges.formattedIndianCurrency())
                    PreviewRow(label: "GST", value: preview.charges.gst.formattedIndianCurrency())
                    PreviewRow(label: "Stamp Duty", value: preview.charges.stampDuty.formattedIndianCurrency())
                    PreviewRow(label: "SEBI Fees", value: preview.charges.sebiFees.formattedIndianCurrency())
                }

                Divider()

                PreviewRow(label: "Total Charges", value: preview.charges.totalCharges.formattedIndianCurrency())
                    .fontWeight(.medium)

                Divider()

                PreviewRow(
                    label: "Total Amount",
                    value: preview.totalAmount.formattedIndianCurrency()
                )
                .font(.headline)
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

struct PreviewRow: View {
    let label: String
    let value: String

    var body: some View {
        HStack {
            Text(label)
                .foregroundColor(.secondary)
            Spacer()
            Text(value)
        }
        .font(.subheadline)
    }
}

// MARK: - Tax Impact Card

struct TaxImpactCard: View {
    let taxImpact: TaxImpact

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Image(systemName: "info.circle")
                    .foregroundColor(.orange)
                Text("Tax Impact")
                    .font(.headline)
            }

            VStack(spacing: 8) {
                HStack {
                    Text("Type")
                        .foregroundColor(.secondary)
                    Spacer()
                    Text(taxImpact.taxTypeDisplay)
                        .fontWeight(.medium)
                        .foregroundColor(taxImpact.taxType == "ltcg" ? .green : .orange)
                }

                HStack {
                    Text("Gain Amount")
                        .foregroundColor(.secondary)
                    Spacer()
                    Text(taxImpact.gainAmount.formattedIndianCurrency())
                        .foregroundColor(taxImpact.gainAmount >= 0 ? .green : .red)
                }

                HStack {
                    Text("Estimated Tax")
                        .foregroundColor(.secondary)
                    Spacer()
                    Text(taxImpact.estimatedTax.formattedIndianCurrency())
                }

                HStack {
                    Text("Holding Period")
                        .foregroundColor(.secondary)
                    Spacer()
                    Text("\(taxImpact.holdingPeriodDays) days")
                }
            }
            .font(.subheadline)
        }
        .padding()
        .background(
            RoundedRectangle(cornerRadius: 12)
                .fill(Color.orange.opacity(0.1))
        )
    }
}

// MARK: - TOTP Verification Sheet

struct TOTPVerificationSheet: View {
    let onVerify: (String) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var totpCode = ""
    @State private var isVerifying = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                // Icon
                ZStack {
                    Circle()
                        .fill(Color.accentColor.opacity(0.15))
                        .frame(width: 80, height: 80)

                    Image(systemName: "lock.shield")
                        .font(.system(size: 36))
                        .foregroundColor(.accentColor)
                }

                // Text
                VStack(spacing: 8) {
                    Text("2FA Verification")
                        .font(.title2)
                        .fontWeight(.bold)

                    Text("Enter the 6-digit code from your authenticator app to confirm this trade")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                }

                // OTP Input
                OTPInputField(otp: $totpCode)
                    .padding(.vertical, 20)

                Spacer()

                // Verify Button
                Button {
                    isVerifying = true
                    onVerify(totpCode)
                } label: {
                    if isVerifying {
                        ProgressView()
                            .frame(maxWidth: .infinity)
                    } else {
                        Text("Verify & Execute Trade")
                            .fontWeight(.semibold)
                            .frame(maxWidth: .infinity)
                    }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .disabled(totpCode.count != 6 || isVerifying)
            }
            .padding(20)
            .navigationTitle("Confirm Trade")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        dismiss()
                    }
                }
            }
        }
        .presentationDetents([.medium])
    }
}

// MARK: - View Model

@MainActor
class TradeExecutionViewModel: ObservableObject {
    let symbol: String
    let side: TradeSide
    let holding: Holding?

    @Published var orderType: OrderType = .market
    @Published var quantity = "1"
    @Published var limitPrice = ""
    @Published var currentPrice: Decimal?
    @Published var dayChange: Decimal?
    @Published var dayChangePercent: Decimal?
    @Published var preview: TradePreview?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let apiClient = APIClient.shared

    init(symbol: String, side: TradeSide, holding: Holding?) {
        self.symbol = symbol
        self.side = side
        self.holding = holding

        if let holding = holding {
            currentPrice = holding.currentPrice
            dayChange = holding.dayChange
            dayChangePercent = holding.dayChangePercent
        }
    }

    var isValidOrder: Bool {
        guard let qty = Int(quantity), qty > 0 else { return false }

        if orderType == .limit {
            guard let price = Decimal(string: limitPrice), price > 0 else { return false }
        }

        if side == .sell, let maxQty = holding?.quantity {
            guard Decimal(qty) <= maxQty else { return false }
        }

        return true
    }

    func loadQuote() async {
        // Load current price if not provided
        if currentPrice == nil {
            // API call to get quote
        }
    }

    func previewTrade() async {
        guard isValidOrder else { return }

        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.tradePreview(
                symbol: symbol,
                side: side.rawValue,
                quantity: Int(quantity) ?? 0,
                orderType: orderType.rawValue,
                price: orderType == .limit ? Decimal(string: limitPrice) : nil
            )
            preview = try await apiClient.request(endpoint: endpoint, responseType: TradePreview.self)
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func executeTrade(totpCode: String) async -> Bool {
        guard let preview = preview else { return false }

        isLoading = true
        errorMessage = nil

        do {
            let endpoint = MobileEndpoints.executeTrade(
                portfolioId: holding?.portfolioId ?? "",
                symbol: symbol,
                side: side.rawValue,
                quantity: Int(quantity) ?? 0,
                orderType: orderType.rawValue,
                price: orderType == .limit ? Decimal(string: limitPrice) : nil,
                totpCode: totpCode
            )
            _ = try await apiClient.request(endpoint: endpoint, responseType: TradeExecuteResponse.self)
            isLoading = false
            return true
        } catch {
            isLoading = false
            errorMessage = error.localizedDescription
            return false
        }
    }
}

// MARK: - Supporting Types

enum TradeSide: String {
    case buy
    case sell
}

enum OrderType: String, CaseIterable {
    case market
    case limit

    var displayName: String {
        switch self {
        case .market: return "Market"
        case .limit: return "Limit"
        }
    }
}

struct TradePreview: Codable {
    let symbol: String
    let side: String
    let quantity: Int
    let price: Decimal
    let tradeValue: Decimal
    let charges: TradeCharges
    let totalAmount: Decimal
    let taxImpact: TaxImpact?

    enum CodingKeys: String, CodingKey {
        case symbol, side, quantity, price
        case tradeValue = "trade_value"
        case charges
        case totalAmount = "total_amount"
        case taxImpact = "tax_impact"
    }
}

struct TradeCharges: Codable {
    let brokerage: Decimal
    let stt: Decimal
    let exchangeCharges: Decimal
    let gst: Decimal
    let stampDuty: Decimal
    let sebiFees: Decimal
    let totalCharges: Decimal

    enum CodingKeys: String, CodingKey {
        case brokerage, stt, gst
        case exchangeCharges = "exchange_charges"
        case stampDuty = "stamp_duty"
        case sebiFees = "sebi_fees"
        case totalCharges = "total_charges"
    }
}

struct TaxImpact: Codable {
    let taxType: String
    let taxTypeDisplay: String
    let gainAmount: Decimal
    let estimatedTax: Decimal
    let holdingPeriodDays: Int

    enum CodingKeys: String, CodingKey {
        case taxType = "tax_type"
        case taxTypeDisplay = "tax_type_display"
        case gainAmount = "gain_amount"
        case estimatedTax = "estimated_tax"
        case holdingPeriodDays = "holding_period_days"
    }
}

struct TradeExecuteResponse: Codable {
    let portfolioId: String
    let broker: String
    let totalOrders: Int
    let successfulOrders: Int
    let failedOrders: Int

    enum CodingKeys: String, CodingKey {
        case portfolioId = "portfolio_id"
        case broker
        case totalOrders = "total_orders"
        case successfulOrders = "successful_orders"
        case failedOrders = "failed_orders"
    }
}

#Preview {
    TradeExecutionView(symbol: "RELIANCE", side: .buy)
}
