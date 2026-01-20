package com.tensorportfolio.presentation.navigation

sealed class Screen(val route: String) {
    // Auth Flow
    data object Login : Screen("login")
    data object Register : Screen("register")
    data object KYC : Screen("kyc")

    // Main Tabs
    data object Dashboard : Screen("dashboard")
    data object Portfolio : Screen("portfolio")
    data object Optimize : Screen("optimize")
    data object Analytics : Screen("analytics")
    data object Settings : Screen("settings")

    // Sub-screens
    data object HoldingDetail : Screen("holding/{holdingId}") {
        fun createRoute(holdingId: String) = "holding/$holdingId"
    }

    data object Trade : Screen("trade/{symbol}/{side}") {
        fun createRoute(symbol: String, side: String) = "trade/$symbol/$side"
    }

    data object BrokerConnection : Screen("broker-connection")
    data object RiskAnalytics : Screen("risk-analytics")
    data object TaxCenter : Screen("tax-center")
    data object Notifications : Screen("notifications")
    data object AddHolding : Screen("add-holding")
}
