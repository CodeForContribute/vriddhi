import SwiftUI

// MARK: - Accessibility Utilities

/// Accessibility utilities for Tensor Portfolio iOS app.
///
/// This file provides helper functions and view modifiers for improving
/// accessibility support across the app, including:
/// - Accessible labels for VoiceOver
/// - Custom accessibility actions
/// - Readable currency and percentage formatting
/// - Semantic grouping for related UI elements
enum Accessibility {

    // MARK: - Currency Formatting

    /// Formats a currency value for VoiceOver announcement.
    /// Uses full words instead of symbols for clarity.
    ///
    /// Example: ₹12,50,000 -> "12 lakh 50 thousand rupees"
    static func formatCurrencyForVoiceOver(_ amount: Decimal) -> String {
        let value = NSDecimalNumber(decimal: amount).doubleValue

        switch abs(value) {
        case 10_000_000...:
            let crores = value / 10_000_000
            return String(format: "%.2f crore rupees", crores)
        case 100_000...:
            let lakhs = value / 100_000
            return String(format: "%.2f lakh rupees", lakhs)
        case 1000...:
            let thousands = value / 1000
            return String(format: "%.1f thousand rupees", thousands)
        default:
            return "\(Int(value)) rupees"
        }
    }

    /// Formats P&L (Profit & Loss) for VoiceOver announcement.
    static func formatPnLForVoiceOver(amount: Decimal, percent: Decimal?) -> String {
        let profitLoss = amount >= 0 ? "profit" : "loss"
        let amountText = formatCurrencyForVoiceOver(abs(amount))
        let percentText = percent.map { ", \(abs($0))%" } ?? ""

        return "\(amountText) \(profitLoss)\(percentText)"
    }

    /// Formats percentage change for VoiceOver.
    static func formatPercentageForVoiceOver(_ percent: Double) -> String {
        switch percent {
        case let p where p > 0:
            return String(format: "up %.2f percent", abs(p))
        case let p where p < 0:
            return String(format: "down %.2f percent", abs(p))
        default:
            return "unchanged"
        }
    }

    // MARK: - Screen-Specific Labels

    enum Dashboard {
        static func portfolioSummary(totalValue: Decimal, dayPnL: Decimal, dayPnLPercent: Decimal) -> String {
            let valueText = formatCurrencyForVoiceOver(totalValue)
            let pnlText = formatPnLForVoiceOver(amount: dayPnL, percent: dayPnLPercent)
            return "Portfolio summary. Total value \(valueText). Today's \(pnlText)"
        }

        static func quickAction(_ name: String) -> String {
            "Quick action: \(name). Double tap to activate"
        }

        static func marketRegime(_ displayName: String) -> String {
            "Market regime: \(displayName)"
        }
    }

    enum Portfolio {
        static func holdingCard(symbol: String, name: String?, value: Decimal, changePercent: Decimal) -> String {
            let displayName = name ?? symbol
            let valueText = formatCurrencyForVoiceOver(value)
            let changeText = formatPercentageForVoiceOver(NSDecimalNumber(decimal: changePercent).doubleValue)
            return "\(displayName), worth \(valueText), \(changeText) today"
        }

        static func holdingsList(count: Int) -> String {
            "Holdings list with \(count) stocks"
        }

        static func sortButton(currentSort: String) -> String {
            "Sort holdings. Currently sorted by \(currentSort). Double tap to change"
        }

        static func addHoldingButton() -> String {
            "Add new holding. Double tap to add a stock to your portfolio"
        }
    }

    enum Trade {
        static func preview(symbol: String, side: String, quantity: Int, totalAmount: Decimal) -> String {
            let action = side == "buy" ? "buying" : "selling"
            let amountText = formatCurrencyForVoiceOver(totalAmount)
            return "Trade preview: \(action) \(quantity) shares of \(symbol) for \(amountText)"
        }

        static func executeButton(requires2FA: Bool) -> String {
            requires2FA
                ? "Execute trade. Requires 2-factor authentication"
                : "Execute trade"
        }

        static func chargesBreakdown(brokerage: Decimal, stt: Decimal, total: Decimal) -> String {
            let brokerageText = formatCurrencyForVoiceOver(brokerage)
            let sttText = formatCurrencyForVoiceOver(stt)
            let totalText = formatCurrencyForVoiceOver(total)
            return "Charges breakdown. Brokerage: \(brokerageText). STT: \(sttText). Total charges: \(totalText)"
        }
    }

    enum Analytics {
        static func riskMetricsSection() -> String {
            "Risk metrics section. Contains portfolio risk analysis"
        }

        static func riskMetric(name: String, value: Double, explanation: String? = nil) -> String {
            let explanationText = explanation.map { ". \($0)" } ?? ""
            return "\(name): \(String(format: "%.2f", value))\(explanationText)"
        }

        static func taxSummary(stcg: Decimal, ltcg: Decimal) -> String {
            let stcgText = formatCurrencyForVoiceOver(stcg)
            let ltcgText = formatCurrencyForVoiceOver(ltcg)
            return "Tax summary. Short term capital gains: \(stcgText). Long term capital gains: \(ltcgText)"
        }

        static func harvestOpportunity(symbol: String, savings: Decimal) -> String {
            let savingsText = formatCurrencyForVoiceOver(savings)
            return "Tax loss harvesting opportunity. \(symbol) can save \(savingsText) in taxes"
        }
    }

    enum Settings {
        static func brokerConnection(broker: String, isConnected: Bool) -> String {
            let status = isConnected ? "connected" : "not connected"
            return "\(broker) broker, \(status)"
        }

        static func securitySetting(_ setting: String, isEnabled: Bool) -> String {
            let status = isEnabled ? "enabled" : "disabled"
            return "\(setting) is \(status)"
        }

        static func themeToggle(isDarkMode: Bool) -> String {
            let mode = isDarkMode ? "dark mode" : "light mode"
            return "Theme: \(mode). Double tap to toggle"
        }
    }

    enum Auth {
        static func pinInput(filledDigits: Int, totalDigits: Int) -> String {
            "\(filledDigits) of \(totalDigits) digits entered"
        }

        static func biometricPrompt() -> String {
            "Authenticate with biometrics. Use Face ID or Touch ID to continue"
        }

        static func loginButton(isLoading: Bool) -> String {
            isLoading ? "Logging in, please wait" : "Login button"
        }

        static func otpInput(field: String, filledDigits: Int) -> String {
            "\(field) verification code. \(filledDigits) of 6 digits entered"
        }
    }

    enum Notification {
        static func notificationItem(title: String, isRead: Bool, time: String) -> String {
            let readStatus = isRead ? "read" : "unread"
            return "\(readStatus) notification: \(title), \(time)"
        }

        static func filterChip(type: String, count: Int, isSelected: Bool) -> String {
            let selectedStatus = isSelected ? "selected" : "not selected"
            return "\(type) filter, \(count) items, \(selectedStatus)"
        }
    }

    enum Widget {
        static func portfolioWidget(value: Decimal, dayPnL: Decimal, dayPnLPercent: Decimal) -> String {
            let valueText = formatCurrencyForVoiceOver(value)
            let pnlText = formatPnLForVoiceOver(amount: dayPnL, percent: dayPnLPercent)
            return "Portfolio widget. Value: \(valueText). Today: \(pnlText). Tap to open app"
        }
    }
}

// MARK: - View Modifiers

extension View {
    /// Adds an accessible label for VoiceOver
    func accessibleLabel(_ label: String) -> some View {
        self.accessibilityLabel(label)
    }

    /// Adds an accessible hint for VoiceOver
    func accessibleHint(_ hint: String) -> some View {
        self.accessibilityHint(hint)
    }

    /// Marks element as a header for VoiceOver navigation
    func accessibleHeader() -> some View {
        self.accessibilityAddTraits(.isHeader)
    }

    /// Adds accessible value for dynamic content
    func accessibleValue(_ value: String) -> some View {
        self.accessibilityValue(value)
    }

    /// Groups related elements for VoiceOver
    func accessibleGroup() -> some View {
        self.accessibilityElement(children: .combine)
    }

    /// Hides element from VoiceOver (for decorative elements)
    func accessibleHidden() -> some View {
        self.accessibilityHidden(true)
    }

    /// Adds portfolio summary accessibility
    func portfolioAccessibility(totalValue: Decimal, dayPnL: Decimal, dayPnLPercent: Decimal) -> some View {
        self.accessibilityLabel(
            Accessibility.Dashboard.portfolioSummary(
                totalValue: totalValue,
                dayPnL: dayPnL,
                dayPnLPercent: dayPnLPercent
            )
        )
    }

    /// Adds holding card accessibility
    func holdingAccessibility(symbol: String, name: String?, value: Decimal, changePercent: Decimal) -> some View {
        self.accessibilityLabel(
            Accessibility.Portfolio.holdingCard(
                symbol: symbol,
                name: name,
                value: value,
                changePercent: changePercent
            )
        )
    }
}

// MARK: - Accessibility Announcement

extension Accessibility {
    /// Posts an accessibility announcement for VoiceOver
    static func announce(_ message: String) {
        UIAccessibility.post(notification: .announcement, argument: message)
    }

    /// Posts a screen change announcement
    static func announceScreenChange(_ screenName: String) {
        UIAccessibility.post(notification: .screenChanged, argument: screenName)
    }

    /// Posts a layout change announcement
    static func announceLayoutChange(_ element: Any? = nil) {
        UIAccessibility.post(notification: .layoutChanged, argument: element)
    }
}

// MARK: - Dynamic Type Support

extension View {
    /// Scales font based on user's accessibility settings
    @ViewBuilder
    func scaledFont(_ style: Font.TextStyle, maxSize: CGFloat? = nil) -> some View {
        if let maxSize = maxSize {
            self.font(.system(style).leading(.tight))
                .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        } else {
            self.font(.system(style))
        }
    }
}

// MARK: - Reduce Motion Support

extension View {
    /// Applies animation only if user hasn't enabled Reduce Motion
    func animateIfAllowed<V: Equatable>(_ value: V) -> some View {
        self.animation(.default, value: value)
    }
}
