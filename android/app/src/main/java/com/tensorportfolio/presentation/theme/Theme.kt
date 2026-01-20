package com.tensorportfolio.presentation.theme

import android.app.Activity
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

// Brand Colors
val TensorBlue = Color(0xFF2563EB)
val TensorBlueLight = Color(0xFF60A5FA)
val TensorBlueDark = Color(0xFF1E40AF)

// Semantic Colors
val ProfitGreen = Color(0xFF22C55E)
val ProfitGreenLight = Color(0xFF4ADE80)
val LossRed = Color(0xFFEF4444)
val LossRedLight = Color(0xFFF87171)
val WarningOrange = Color(0xFFF59E0B)
val InfoBlue = Color(0xFF3B82F6)

// Market Regime Colors
val BullLowVol = Color(0xFF22C55E)
val BullHighVol = Color(0xFFF59E0B)
val BearLowVol = Color(0xFFEAB308)
val BearHighVol = Color(0xFFF97316)
val Crisis = Color(0xFFEF4444)

// Light Theme Colors
private val LightColorScheme = lightColorScheme(
    primary = TensorBlue,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDBEAFE),
    onPrimaryContainer = Color(0xFF1E3A8A),
    secondary = Color(0xFF6366F1),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFE0E7FF),
    onSecondaryContainer = Color(0xFF312E81),
    tertiary = Color(0xFF8B5CF6),
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFEDE9FE),
    onTertiaryContainer = Color(0xFF4C1D95),
    error = LossRed,
    onError = Color.White,
    errorContainer = Color(0xFFFEE2E2),
    onErrorContainer = Color(0xFF7F1D1D),
    background = Color(0xFFF8FAFC),
    onBackground = Color(0xFF0F172A),
    surface = Color.White,
    onSurface = Color(0xFF0F172A),
    surfaceVariant = Color(0xFFF1F5F9),
    onSurfaceVariant = Color(0xFF475569),
    outline = Color(0xFFCBD5E1),
    outlineVariant = Color(0xFFE2E8F0)
)

// Dark Theme Colors
private val DarkColorScheme = darkColorScheme(
    primary = TensorBlueLight,
    onPrimary = Color(0xFF003258),
    primaryContainer = TensorBlueDark,
    onPrimaryContainer = Color(0xFFD1E4FF),
    secondary = Color(0xFFA5B4FC),
    onSecondary = Color(0xFF1E1B4B),
    secondaryContainer = Color(0xFF4338CA),
    onSecondaryContainer = Color(0xFFE0E7FF),
    tertiary = Color(0xFFC4B5FD),
    onTertiary = Color(0xFF2E1065),
    tertiaryContainer = Color(0xFF6D28D9),
    onTertiaryContainer = Color(0xFFEDE9FE),
    error = LossRedLight,
    onError = Color(0xFF601410),
    errorContainer = Color(0xFF8C1D18),
    onErrorContainer = Color(0xFFF9DEDC),
    background = Color(0xFF0F172A),
    onBackground = Color(0xFFF1F5F9),
    surface = Color(0xFF1E293B),
    onSurface = Color(0xFFF1F5F9),
    surfaceVariant = Color(0xFF334155),
    onSurfaceVariant = Color(0xFFCBD5E1),
    outline = Color(0xFF64748B),
    outlineVariant = Color(0xFF475569)
)

/**
 * Enum representing the app theme preference
 */
enum class ThemePreference {
    SYSTEM,
    LIGHT,
    DARK
}

/**
 * Composable to read and observe theme preference from SharedPreferences
 */
@Composable
fun rememberThemePreference(): ThemePreference {
    val context = LocalContext.current
    val sharedPreferences = remember {
        context.getSharedPreferences("tensor_portfolio_prefs", android.content.Context.MODE_PRIVATE)
    }

    var themePreference by remember {
        mutableStateOf(
            try {
                val themeName = sharedPreferences.getString("app_theme", "SYSTEM") ?: "SYSTEM"
                ThemePreference.valueOf(themeName)
            } catch (e: Exception) {
                ThemePreference.SYSTEM
            }
        )
    }

    // Listen for theme preference changes
    androidx.compose.runtime.DisposableEffect(sharedPreferences) {
        val listener = android.content.SharedPreferences.OnSharedPreferenceChangeListener { _, key ->
            if (key == "app_theme") {
                val themeName = sharedPreferences.getString("app_theme", "SYSTEM") ?: "SYSTEM"
                themePreference = try {
                    ThemePreference.valueOf(themeName)
                } catch (e: Exception) {
                    ThemePreference.SYSTEM
                }
            }
        }
        sharedPreferences.registerOnSharedPreferenceChangeListener(listener)
        onDispose {
            sharedPreferences.unregisterOnSharedPreferenceChangeListener(listener)
        }
    }

    return themePreference
}

@Composable
fun TensorPortfolioTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    // Read theme preference from SharedPreferences
    val themePreference = rememberThemePreference()

    // Determine if dark theme should be used based on preference
    val useDarkTheme = when (themePreference) {
        ThemePreference.LIGHT -> false
        ThemePreference.DARK -> true
        ThemePreference.SYSTEM -> darkTheme
    }

    val colorScheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val context = LocalContext.current
            if (useDarkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        useDarkTheme -> DarkColorScheme
        else -> LightColorScheme
    }

    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as Activity).window
            window.statusBarColor = colorScheme.surface.toArgb()
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !useDarkTheme
        }
    }

    MaterialTheme(
        colorScheme = colorScheme,
        typography = TensorTypography,
        content = content
    )
}
