package com.tensorportfolio.presentation

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.*
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.navigation.Screen
import com.tensorportfolio.presentation.screens.analytics.RiskAnalyticsScreen
import com.tensorportfolio.presentation.screens.analytics.TaxCenterScreen
import com.tensorportfolio.presentation.screens.auth.LoginScreen
import com.tensorportfolio.presentation.screens.auth.RegisterScreen
import com.tensorportfolio.presentation.screens.broker.BrokerConnectionScreen
import com.tensorportfolio.presentation.screens.dashboard.DashboardScreen
import com.tensorportfolio.presentation.screens.kyc.KYCScreen
import com.tensorportfolio.presentation.screens.optimize.OptimizationScreen
import com.tensorportfolio.presentation.screens.portfolio.AddHoldingScreen
import com.tensorportfolio.presentation.screens.portfolio.HoldingDetailScreen
import com.tensorportfolio.presentation.screens.portfolio.PortfolioScreen
import com.tensorportfolio.presentation.screens.settings.SettingsScreen
import com.tensorportfolio.presentation.screens.trade.TradeScreen
import com.tensorportfolio.presentation.screens.trade.TradeSide
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorPortfolioTheme
import android.content.Intent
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

/**
 * Premium transition specifications
 */
object PremiumTransitions {
    // Spring-based enter transition (slide in from right)
    val slideInFromRight: AnimatedContentTransitionScope<*>.() -> EnterTransition = {
        slideInHorizontally(
            initialOffsetX = { fullWidth -> fullWidth },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeIn(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Spring-based exit transition (slide out to left)
    val slideOutToLeft: AnimatedContentTransitionScope<*>.() -> ExitTransition = {
        slideOutHorizontally(
            targetOffsetX = { fullWidth -> -fullWidth / 3 },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeOut(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Pop enter transition (slide in from left)
    val slideInFromLeft: AnimatedContentTransitionScope<*>.() -> EnterTransition = {
        slideInHorizontally(
            initialOffsetX = { fullWidth -> -fullWidth / 3 },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeIn(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Pop exit transition (slide out to right)
    val slideOutToRight: AnimatedContentTransitionScope<*>.() -> ExitTransition = {
        slideOutHorizontally(
            targetOffsetX = { fullWidth -> fullWidth },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeOut(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Modal enter transition (slide up)
    val slideUpEnter: AnimatedContentTransitionScope<*>.() -> EnterTransition = {
        slideInVertically(
            initialOffsetY = { fullHeight -> fullHeight },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeIn(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Modal exit transition (slide down)
    val slideDownExit: AnimatedContentTransitionScope<*>.() -> ExitTransition = {
        slideOutVertically(
            targetOffsetY = { fullHeight -> fullHeight },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeOut(
            animationSpec = tween(TensorDesignTokens.Motion.pageTransition)
        )
    }

    // Fade transition for tabs
    val fadeEnter: AnimatedContentTransitionScope<*>.() -> EnterTransition = {
        fadeIn(
            animationSpec = tween(
                durationMillis = TensorDesignTokens.Motion.cardReveal,
                easing = FastOutSlowInEasing
            )
        ) + scaleIn(
            initialScale = 0.95f,
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.high
            )
        )
    }

    val fadeExit: AnimatedContentTransitionScope<*>.() -> ExitTransition = {
        fadeOut(
            animationSpec = tween(
                durationMillis = TensorDesignTokens.Motion.cardReveal / 2,
                easing = FastOutLinearInEasing
            )
        ) + scaleOut(
            targetScale = 0.95f,
            animationSpec = tween(TensorDesignTokens.Motion.cardReveal / 2)
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TensorPortfolioApp() {
    val view = LocalView.current
    val context = androidx.compose.ui.platform.LocalContext.current
    val navController = rememberNavController()
    val navBackStackEntry by navController.currentBackStackEntryAsState()
    val currentDestination = navBackStackEntry?.destination

    // Check if user is authenticated by looking for access token
    val sharedPreferences = remember {
        context.getSharedPreferences(
            com.tensorportfolio.core.utils.Constants.Prefs.PREFS_NAME,
            android.content.Context.MODE_PRIVATE
        )
    }

    // Get initial auth state
    val initiallyAuthenticated = remember {
        sharedPreferences.getString(
            com.tensorportfolio.core.utils.Constants.Prefs.ACCESS_TOKEN,
            null
        ) != null
    }

    // Make auth state reactive
    var isAuthenticated by remember { mutableStateOf(initiallyAuthenticated) }

    // Register a listener for SharedPreferences changes to detect logout
    DisposableEffect(sharedPreferences) {
        val listener = android.content.SharedPreferences.OnSharedPreferenceChangeListener { prefs, key ->
            if (key == com.tensorportfolio.core.utils.Constants.Prefs.ACCESS_TOKEN || key == null) {
                val token = prefs.getString(
                    com.tensorportfolio.core.utils.Constants.Prefs.ACCESS_TOKEN,
                    null
                )
                isAuthenticated = token != null
            }
        }
        sharedPreferences.registerOnSharedPreferenceChangeListener(listener)
        onDispose {
            sharedPreferences.unregisterOnSharedPreferenceChangeListener(listener)
        }
    }

    // Navigate to login when user logs out (auth state changes from true to false)
    LaunchedEffect(isAuthenticated) {
        if (!isAuthenticated) {
            val currentRoute = navController.currentDestination?.route
            if (currentRoute != null && currentRoute != Screen.Login.route && currentRoute != Screen.Register.route) {
                navController.navigate(Screen.Login.route) {
                    popUpTo(0) { inclusive = true }
                }
            }
        }
    }

    // Determine start destination based on authentication status
    val startDestination = if (initiallyAuthenticated) Screen.Dashboard.route else Screen.Login.route

    // Main tab routes for bottom bar
    val mainTabRoutes = listOf(
        Screen.Dashboard.route,
        Screen.Portfolio.route,
        Screen.Optimize.route,
        Screen.Analytics.route,
        Screen.Settings.route
    )

    // Auth routes where bottom bar should be hidden
    val authRoutes = listOf(Screen.Login.route, Screen.Register.route, Screen.KYC.route)

    // Determine if we should show bottom nav (hide on auth screens)
    val showBottomBar = currentDestination?.route in mainTabRoutes && currentDestination?.route !in authRoutes

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        bottomBar = {
            AnimatedVisibility(
                visible = showBottomBar,
                enter = slideInVertically(
                    initialOffsetY = { it },
                    animationSpec = spring(
                        dampingRatio = TensorDesignTokens.Spring.bouncy,
                        stiffness = TensorDesignTokens.Spring.medium
                    )
                ),
                exit = slideOutVertically(
                    targetOffsetY = { it },
                    animationSpec = tween(TensorDesignTokens.Motion.cardReveal)
                )
            ) {
                PremiumNavigationBar(
                    items = bottomNavItems,
                    currentRoute = currentDestination?.route,
                    onItemSelected = { route ->
                        HapticUtils.selection(view)
                        navController.navigate(route) {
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
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = startDestination,
            modifier = Modifier.padding(innerPadding),
            enterTransition = { PremiumTransitions.slideInFromRight(this) },
            exitTransition = { PremiumTransitions.slideOutToLeft(this) },
            popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
            popExitTransition = { PremiumTransitions.slideOutToRight(this) }
        ) {
            // Auth Flow - Modal style transitions
            composable(
                route = Screen.Login.route,
                enterTransition = { PremiumTransitions.slideUpEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.slideDownExit(this) }
            ) {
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

            composable(
                route = Screen.Register.route,
                enterTransition = { PremiumTransitions.slideInFromRight(this) },
                exitTransition = { PremiumTransitions.slideOutToLeft(this) },
                popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
                popExitTransition = { PremiumTransitions.slideOutToRight(this) }
            ) {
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

            composable(
                route = Screen.KYC.route,
                enterTransition = { PremiumTransitions.slideInFromRight(this) },
                exitTransition = { PremiumTransitions.slideOutToLeft(this) },
                popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
                popExitTransition = { PremiumTransitions.slideOutToRight(this) }
            ) {
                KYCScreen(
                    onComplete = {
                        navController.navigate(Screen.Dashboard.route) {
                            popUpTo(Screen.KYC.route) { inclusive = true }
                        }
                    }
                )
            }

            // Main Tabs - Fade transitions for tab switching
            composable(
                route = Screen.Dashboard.route,
                enterTransition = { PremiumTransitions.fadeEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.fadeExit(this) }
            ) {
                DashboardScreen(
                    onNavigateToPortfolio = {
                        navController.navigate(Screen.Portfolio.route)
                    },
                    onNavigateToOptimize = {
                        navController.navigate(Screen.Optimize.route)
                    },
                    onNavigateToAnalyze = {
                        navController.navigate(Screen.Analytics.route)
                    },
                    onNavigateToBrokers = {
                        navController.navigate(Screen.BrokerConnection.route)
                    },
                    onNavigateToNotifications = {
                        navController.navigate(Screen.Notifications.route)
                    },
                    onNavigateToHolding = { holding ->
                        holding.id?.let { id ->
                            navController.navigate(Screen.HoldingDetail.createRoute(id))
                        }
                    },
                    onNavigateToAddHolding = {
                        navController.navigate(Screen.AddHolding.route)
                    }
                )
            }

            composable(
                route = Screen.Portfolio.route,
                enterTransition = { PremiumTransitions.fadeEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.fadeExit(this) }
            ) {
                PortfolioScreen(
                    onNavigateToHolding = { holding ->
                        holding.id?.let { id ->
                            navController.navigate(Screen.HoldingDetail.createRoute(id))
                        }
                    },
                    onNavigateToAddHolding = {
                        navController.navigate(Screen.AddHolding.route)
                    },
                    onNavigateToBrokers = {
                        navController.navigate(Screen.BrokerConnection.route)
                    }
                )
            }

            // Holding Detail - Standard push transition
            composable(
                route = Screen.HoldingDetail.route,
                arguments = listOf(navArgument("holdingId") { type = NavType.StringType }),
                enterTransition = { PremiumTransitions.slideInFromRight(this) },
                exitTransition = { PremiumTransitions.slideOutToLeft(this) },
                popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
                popExitTransition = { PremiumTransitions.slideOutToRight(this) }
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

            composable(
                route = Screen.Optimize.route,
                enterTransition = { PremiumTransitions.fadeEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.fadeExit(this) }
            ) {
                OptimizationScreen(
                    onNavigateToTrade = { recommendations ->
                        // Navigate to trade with the first recommendation
                        recommendations.firstOrNull()?.let { rec ->
                            val side = if (rec.action == "buy") "buy" else "sell"
                            navController.navigate(Screen.Trade.createRoute(rec.symbol, side))
                        }
                    }
                )
            }

            composable(
                route = Screen.Analytics.route,
                enterTransition = { PremiumTransitions.fadeEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.fadeExit(this) }
            ) {
                AnalyticsTabScreen()
            }

            composable(
                route = Screen.RiskAnalytics.route,
                enterTransition = { PremiumTransitions.slideInFromRight(this) },
                exitTransition = { PremiumTransitions.slideOutToLeft(this) },
                popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
                popExitTransition = { PremiumTransitions.slideOutToRight(this) }
            ) {
                RiskAnalyticsScreen()
            }

            composable(
                route = Screen.TaxCenter.route,
                enterTransition = { PremiumTransitions.slideInFromRight(this) },
                exitTransition = { PremiumTransitions.slideOutToLeft(this) },
                popEnterTransition = { PremiumTransitions.slideInFromLeft(this) },
                popExitTransition = { PremiumTransitions.slideOutToRight(this) }
            ) {
                TaxCenterScreen()
            }

            composable(
                route = Screen.Settings.route,
                enterTransition = { PremiumTransitions.fadeEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.fadeExit(this) }
            ) {
                SettingsScreen(
                    onNavigateToBrokerConnect = {
                        navController.navigate(Screen.BrokerConnection.route)
                    },
                    onNavigateToLogin = {
                        navController.navigate(Screen.Login.route) {
                            popUpTo(0) { inclusive = true }
                        }
                    }
                )
            }

            // Broker Connection - Modal style
            composable(
                route = Screen.BrokerConnection.route,
                enterTransition = { PremiumTransitions.slideUpEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.slideDownExit(this) }
            ) {
                BrokerConnectionScreen(
                    onNavigateBack = {
                        navController.popBackStack()
                    }
                )
            }

            // Trade Screen - Modal style
            composable(
                route = Screen.Trade.route,
                arguments = listOf(
                    navArgument("symbol") { type = NavType.StringType },
                    navArgument("side") { type = NavType.StringType }
                ),
                enterTransition = { PremiumTransitions.slideUpEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.slideDownExit(this) }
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

            // Add Holding - Modal style
            composable(
                route = Screen.AddHolding.route,
                enterTransition = { PremiumTransitions.slideUpEnter(this) },
                exitTransition = { PremiumTransitions.fadeExit(this) },
                popEnterTransition = { PremiumTransitions.fadeEnter(this) },
                popExitTransition = { PremiumTransitions.slideDownExit(this) }
            ) {
                AddHoldingScreen(
                    onNavigateBack = { navController.popBackStack() },
                    onSuccess = { navController.popBackStack() }
                )
            }
        }
    }
}

/**
 * Premium Navigation Bar with animated indicators
 */
@Composable
fun PremiumNavigationBar(
    items: List<BottomNavItem>,
    currentRoute: String?,
    onItemSelected: (String) -> Unit
) {
    val isDarkTheme = isSystemInDarkTheme()

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Primary,
                shape = RoundedCornerShape(
                    topStart = TensorDesignTokens.Radius.xl,
                    topEnd = TensorDesignTokens.Radius.xl
                )
            ),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(
            topStart = TensorDesignTokens.Radius.xl,
            topEnd = TensorDesignTokens.Radius.xl
        )
    ) {
        NavigationBar(
            containerColor = Color.Transparent,
            tonalElevation = 0.dp
        ) {
            items.forEach { item ->
                val isSelected = currentRoute == item.route

                // Animated scale for selected item
                val scale by animateFloatAsState(
                    targetValue = if (isSelected) 1.1f else 1f,
                    animationSpec = spring(
                        dampingRatio = TensorDesignTokens.Spring.bouncy,
                        stiffness = TensorDesignTokens.Spring.high
                    ),
                    label = "navScale"
                )

                // Animated background
                val backgroundColor by animateColorAsState(
                    targetValue = if (isSelected) {
                        MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f)
                    } else {
                        Color.Transparent
                    },
                    animationSpec = tween(TensorDesignTokens.Motion.press),
                    label = "navBackground"
                )

                NavigationBarItem(
                    icon = {
                        Box(
                            modifier = Modifier
                                .scale(scale)
                                .clip(CircleShape)
                                .background(backgroundColor)
                                .padding(TensorDesignTokens.Spacing.sm)
                        ) {
                            Icon(
                                imageVector = if (isSelected) item.selectedIcon else item.unselectedIcon,
                                contentDescription = item.label,
                                modifier = Modifier.size(22.dp)
                            )
                        }
                    },
                    label = {
                        AnimatedVisibility(
                            visible = isSelected,
                            enter = fadeIn() + expandVertically(),
                            exit = fadeOut() + shrinkVertically()
                        ) {
                            Text(
                                text = item.label,
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = FontWeight.SemiBold
                            )
                        }
                    },
                    selected = isSelected,
                    onClick = { onItemSelected(item.route) },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = MaterialTheme.colorScheme.primary,
                        selectedTextColor = MaterialTheme.colorScheme.primary,
                        unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
                        indicatorColor = Color.Transparent
                    )
                )
            }
        }
    }
}

@Composable
fun AnalyticsTabScreen() {
    var selectedTab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Risk", "Tax")

    Column {
        // Animated Tab Row
        Surface(
            modifier = Modifier.fillMaxWidth(),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = TensorDesignTokens.CardElevation.Inline
        ) {
            TabRow(
                selectedTabIndex = selectedTab,
                containerColor = Color.Transparent,
                indicator = { tabPositions ->
                    if (selectedTab < tabPositions.size) {
                        TabRowDefaults.Indicator(
                            modifier = Modifier.tabIndicatorOffset(tabPositions[selectedTab]),
                            color = MaterialTheme.colorScheme.primary,
                            height = 3.dp
                        )
                    }
                },
                divider = {}
            ) {
                tabs.forEachIndexed { index, title ->
                    val isSelected = selectedTab == index

                    val textColor by animateColorAsState(
                        targetValue = if (isSelected) {
                            MaterialTheme.colorScheme.primary
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        },
                        animationSpec = tween(TensorDesignTokens.Motion.press),
                        label = "tabTextColor"
                    )

                    Tab(
                        selected = isSelected,
                        onClick = { selectedTab = index },
                        text = {
                            Text(
                                text = title,
                                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                                color = textColor
                            )
                        }
                    )
                }
            }
        }

        // Tab content with crossfade animation
        AnimatedContent(
            targetState = selectedTab,
            transitionSpec = {
                fadeIn(
                    animationSpec = tween(TensorDesignTokens.Motion.cardReveal)
                ) togetherWith fadeOut(
                    animationSpec = tween(TensorDesignTokens.Motion.cardReveal / 2)
                )
            },
            label = "analyticsTabContent"
        ) { tab ->
            when (tab) {
                0 -> RiskAnalyticsScreen()
                1 -> TaxCenterScreen()
            }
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
