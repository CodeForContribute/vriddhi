package com.tensorportfolio.presentation

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.tensorportfolio.presentation.navigation.Screen
import com.tensorportfolio.presentation.screens.analytics.RiskAnalyticsScreen
import com.tensorportfolio.presentation.screens.analytics.TaxCenterScreen
import com.tensorportfolio.presentation.screens.auth.LoginScreen
import com.tensorportfolio.presentation.screens.auth.RegisterScreen
import com.tensorportfolio.presentation.screens.broker.BrokerConnectionScreen
import com.tensorportfolio.presentation.screens.dashboard.DashboardScreen
import com.tensorportfolio.presentation.screens.kyc.KYCScreen
import com.tensorportfolio.presentation.screens.optimize.OptimizationScreen
import com.tensorportfolio.presentation.screens.portfolio.HoldingDetailScreen
import com.tensorportfolio.presentation.screens.portfolio.PortfolioScreen
import com.tensorportfolio.presentation.screens.settings.SettingsScreen
import com.tensorportfolio.presentation.screens.trade.TradeScreen
import com.tensorportfolio.presentation.screens.trade.TradeSide
import com.tensorportfolio.presentation.theme.TensorPortfolioTheme
import android.content.Intent
import android.net.Uri
import com.tensorportfolio.presentation.screens.broker.BrokerConnectionViewModel
import org.koin.androidx.viewmodel.ext.android.viewModel

/**
 * Data class to hold OAuth callback information.
 */
data class OAuthCallback(
    val broker: String,
    val code: String,
    val state: String?
)

class MainActivity : ComponentActivity() {
    private val brokerViewModel: BrokerConnectionViewModel by viewModel()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Handle OAuth callback from intent
        handleOAuthIntent(intent)

        enableEdgeToEdge()
        setContent {
            TensorPortfolioTheme {
                TensorPortfolioApp()
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        // Handle OAuth callback when app is already running
        handleOAuthIntent(intent)
    }

    /**
     * Parse OAuth callback from deep link intent.
     * Handles: tensorportfolio://callback/broker?code=xxx&state=yyy
     */
    private fun handleOAuthIntent(intent: Intent?) {
        intent?.data?.let { uri ->
            if (uri.scheme == "tensorportfolio" && uri.host == "callback") {
                val pathSegments = uri.pathSegments
                if (pathSegments.isNotEmpty()) {
                    val broker = pathSegments[0]  // e.g., "zerodha", "upstox"
                    val code = uri.getQueryParameter("code")
                    val state = uri.getQueryParameter("state")

                    if (code != null) {
                        brokerViewModel.handleOAuthCallback(broker, code, state)
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TensorPortfolioApp() {
    val navController = rememberNavController()
    val navBackStackEntry by navController.currentBackStackEntryAsState()
    val currentDestination = navBackStackEntry?.destination

    // Determine if we should show bottom nav
    val showBottomBar = currentDestination?.route in listOf(
        Screen.Dashboard.route,
        Screen.Portfolio.route,
        Screen.Optimize.route,
        Screen.Analytics.route,
        Screen.Settings.route
    )

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        bottomBar = {
            if (showBottomBar) {
                NavigationBar {
                    bottomNavItems.forEach { item ->
                        NavigationBarItem(
                            icon = {
                                Icon(
                                    imageVector = if (currentDestination?.hierarchy?.any { it.route == item.route } == true) {
                                        item.selectedIcon
                                    } else {
                                        item.unselectedIcon
                                    },
                                    contentDescription = item.label
                                )
                            },
                            label = { Text(item.label) },
                            selected = currentDestination?.hierarchy?.any { it.route == item.route } == true,
                            onClick = {
                                navController.navigate(item.route) {
                                    popUpTo(navController.graph.findStartDestination().id) {
                                        saveState = true
                                    }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            }
                        )
                    }
                }
            }
        }
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = Screen.Dashboard.route,
            modifier = Modifier.padding(innerPadding)
        ) {
            // Auth Flow
            composable(Screen.Login.route) {
                LoginScreen(
                    onLoginSuccess = {
                        navController.navigate(Screen.Dashboard.route) {
                            popUpTo(Screen.Login.route) { inclusive = true }
                        }
                    },
                    onNavigateToRegister = {
                        navController.navigate(Screen.Register.route)
                    }
                )
            }

            composable(Screen.Register.route) {
                RegisterScreen(
                    onRegisterSuccess = {
                        navController.navigate(Screen.KYC.route) {
                            popUpTo(Screen.Register.route) { inclusive = true }
                        }
                    },
                    onNavigateToLogin = {
                        navController.popBackStack()
                    }
                )
            }

            composable(Screen.KYC.route) {
                KYCScreen(
                    onComplete = {
                        navController.navigate(Screen.Dashboard.route) {
                            popUpTo(Screen.KYC.route) { inclusive = true }
                        }
                    }
                )
            }

            // Main Tabs
            composable(Screen.Dashboard.route) {
                DashboardScreen(
                    onNavigateToPortfolio = {
                        navController.navigate(Screen.Portfolio.route)
                    },
                    onNavigateToHolding = { holding ->
                        holding.id?.let { id ->
                            navController.navigate(Screen.HoldingDetail.createRoute(id))
                        }
                    }
                )
            }

            composable(Screen.Portfolio.route) {
                PortfolioScreen(
                    onNavigateToHolding = { holding ->
                        holding.id?.let { id ->
                            navController.navigate(Screen.HoldingDetail.createRoute(id))
                        }
                    },
                    onNavigateToAddHolding = {
                        // Navigate to add holding flow
                    }
                )
            }

            composable(
                route = Screen.HoldingDetail.route,
                arguments = listOf(navArgument("holdingId") { type = NavType.StringType })
            ) { backStackEntry ->
                val holdingId = backStackEntry.arguments?.getString("holdingId") ?: ""
                HoldingDetailScreen(
                    holdingId = holdingId,
                    onNavigateBack = { navController.popBackStack() },
                    onBuy = { symbol ->
                        navController.navigate(Screen.Trade.createRoute(symbol, "buy"))
                    },
                    onSell = { symbol ->
                        navController.navigate(Screen.Trade.createRoute(symbol, "sell"))
                    }
                )
            }

            composable(Screen.Optimize.route) {
                OptimizationScreen(
                    onNavigateToTrade = { _ ->
                        // Navigate with recommendations to execute trades
                    }
                )
            }

            composable(Screen.Analytics.route) {
                AnalyticsTabScreen()
            }

            composable(Screen.RiskAnalytics.route) {
                RiskAnalyticsScreen()
            }

            composable(Screen.TaxCenter.route) {
                TaxCenterScreen()
            }

            composable(Screen.Settings.route) {
                SettingsScreen(
                    onNavigateToBrokerConnect = {
                        navController.navigate(Screen.BrokerConnection.route)
                    },
                    onNavigateToLogin = {
                        navController.navigate(Screen.Login.route) {
                            popUpTo(Screen.Dashboard.route) { inclusive = true }
                        }
                    }
                )
            }

            composable(Screen.BrokerConnection.route) {
                BrokerConnectionScreen(
                    onNavigateBack = {
                        navController.popBackStack()
                    }
                )
            }

            composable(
                route = Screen.Trade.route,
                arguments = listOf(
                    navArgument("symbol") { type = NavType.StringType },
                    navArgument("side") { type = NavType.StringType }
                )
            ) { backStackEntry ->
                val symbol = backStackEntry.arguments?.getString("symbol") ?: ""
                val sideString = backStackEntry.arguments?.getString("side") ?: "buy"
                val side = when (sideString.lowercase()) {
                    "sell" -> TradeSide.SELL
                    else -> TradeSide.BUY
                }
                TradeScreen(
                    symbol = symbol,
                    side = side,
                    onBack = { navController.popBackStack() },
                    onSuccess = {
                        navController.popBackStack()
                    }
                )
            }
        }
    }
}

@Composable
fun AnalyticsTabScreen() {
    var selectedTab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Risk", "Tax")

    androidx.compose.foundation.layout.Column {
        TabRow(selectedTabIndex = selectedTab) {
            tabs.forEachIndexed { index, title ->
                Tab(
                    selected = selectedTab == index,
                    onClick = { selectedTab = index },
                    text = { Text(title) }
                )
            }
        }

        when (selectedTab) {
            0 -> RiskAnalyticsScreen()
            1 -> TaxCenterScreen()
        }
    }
}

data class BottomNavItem(
    val route: String,
    val label: String,
    val selectedIcon: ImageVector,
    val unselectedIcon: ImageVector
)

val bottomNavItems = listOf(
    BottomNavItem(
        route = Screen.Dashboard.route,
        label = "Home",
        selectedIcon = Icons.Filled.Home,
        unselectedIcon = Icons.Outlined.Home
    ),
    BottomNavItem(
        route = Screen.Portfolio.route,
        label = "Portfolio",
        selectedIcon = Icons.Filled.AccountBalance,
        unselectedIcon = Icons.Outlined.AccountBalance
    ),
    BottomNavItem(
        route = Screen.Optimize.route,
        label = "Optimize",
        selectedIcon = Icons.AutoMirrored.Filled.TrendingUp,
        unselectedIcon = Icons.AutoMirrored.Outlined.TrendingUp
    ),
    BottomNavItem(
        route = Screen.Analytics.route,
        label = "Analytics",
        selectedIcon = Icons.Filled.Analytics,
        unselectedIcon = Icons.Outlined.Analytics
    ),
    BottomNavItem(
        route = Screen.Settings.route,
        label = "Settings",
        selectedIcon = Icons.Filled.Settings,
        unselectedIcon = Icons.Outlined.Settings
    )
)
