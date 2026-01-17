package com.tensorportfolio.presentation.theme

import androidx.compose.ui.graphics.Color

object TensorGradients {
    // Primary brand gradients
    val PrimaryGradient = listOf(Color(0xFF2563EB), Color(0xFF7C3AED))
    val PrimaryGradientReverse = listOf(Color(0xFF7C3AED), Color(0xFF2563EB))

    // Success/Profit gradients
    val SuccessGradient = listOf(Color(0xFF059669), Color(0xFF10B981))
    val ProfitGradient = listOf(Color(0xFF059669), Color(0xFF22C55E), Color(0xFF4ADE80))

    // Danger/Loss gradients
    val DangerGradient = listOf(Color(0xFFDC2626), Color(0xFFEF4444))
    val LossGradient = listOf(Color(0xFF7F1D1D), Color(0xFFB91C1C), Color(0xFFDC2626))

    // Premium gradients
    val PremiumGradient = listOf(Color(0xFF1E40AF), Color(0xFF3B82F6), Color(0xFF0EA5E9))
    val PremiumDark = listOf(Color(0xFF1E3A8A), Color(0xFF2563EB), Color(0xFF3B82F6))

    // Accent gradients
    val PurpleGradient = listOf(Color(0xFF7C3AED), Color(0xFFA855F7))
    val OrangeGradient = listOf(Color(0xFFF59E0B), Color(0xFFF97316))
    val CyanGradient = listOf(Color(0xFF06B6D4), Color(0xFF0EA5E9))

    // Glassmorphism colors
    val GlassLight = Color.White.copy(alpha = 0.15f)
    val GlassDark = Color.Black.copy(alpha = 0.2f)
    val GlassBorder = Color.White.copy(alpha = 0.25f)

    // Mesh gradient colors for animated backgrounds
    val MeshPrimary = listOf(
        Color(0xFF1E40AF),
        Color(0xFF2563EB),
        Color(0xFF7C3AED),
        Color(0xFF0EA5E9)
    )

    val MeshSuccess = listOf(
        Color(0xFF059669),
        Color(0xFF10B981),
        Color(0xFF22C55E),
        Color(0xFF06B6D4)
    )

    // Chart colors
    val ChartPalette = listOf(
        Color(0xFF2563EB),
        Color(0xFF7C3AED),
        Color(0xFF10B981),
        Color(0xFFF59E0B),
        Color(0xFFEF4444),
        Color(0xFF06B6D4),
        Color(0xFFF97316),
        Color(0xFF8B5CF6)
    )

    // Risk level colors
    val RiskLow = Color(0xFF22C55E)
    val RiskMedium = Color(0xFFF59E0B)
    val RiskHigh = Color(0xFFEF4444)
    val RiskVeryHigh = Color(0xFF7F1D1D)
}
