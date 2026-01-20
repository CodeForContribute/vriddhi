package com.tensorportfolio.presentation.theme

import androidx.compose.ui.unit.dp

/**
 * TensorPortfolio Design System Tokens
 * Premium fintech design tokens for consistent, world-class UI/UX
 */
object TensorDesignTokens {

    /**
     * Card Elevation Hierarchy
     * Defines depth levels for different card importance
     */
    object CardElevation {
        val Hero = 24.dp      // Main portfolio card, key metrics
        val Primary = 16.dp   // Holding cards, config cards
        val Secondary = 8.dp  // Metric cards, chips
        val Inline = 4.dp     // List items, tax lots
        val Flat = 0.dp       // Embedded content
    }

    /**
     * Glassmorphism Configuration
     * Frosted glass effect parameters for premium look
     */
    object Glass {
        // Background opacity
        const val backgroundAlpha = 0.15f       // Light mode
        const val backgroundAlphaDark = 0.25f   // Dark mode

        // Blur settings
        val blurRadius = 16.dp
        val blurRadiusIntense = 24.dp
        val blurRadiusSubtle = 8.dp

        // Border opacity
        const val borderAlpha = 0.25f
        const val borderAlphaDark = 0.15f

        // Tint intensity
        const val tintAlpha = 0.1f
    }

    /**
     * Animation Durations (milliseconds)
     * Consistent timing for all animations
     */
    object Motion {
        // Micro-interactions
        const val instant = 50
        const val press = 80
        const val release = 150
        const val microFeedback = 100

        // Component animations
        const val toggle = 200
        const val reveal = 250
        const val cardReveal = 300
        const val expand = 300
        const val collapse = 250

        // Page transitions
        const val pageTransition = 350
        const val sheetSlide = 400
        const val modalFade = 300

        // Content animations
        const val counterAnimation = 800
        const val chartAnimation = 600
        const val staggerDelay = 50

        // Long animations
        const val shimmer = 1200
        const val loading = 1500
        const val celebration = 1000
    }

    /**
     * Corner Radius Scale
     * Consistent rounding for all components
     */
    object Radius {
        val none = 0.dp
        val xs = 4.dp
        val sm = 8.dp
        val md = 12.dp
        val lg = 16.dp
        val xl = 20.dp
        val xxl = 24.dp
        val xxxl = 28.dp
        val full = 999.dp    // For pills/circles
    }

    /**
     * Spacing Scale
     * Consistent spacing throughout the app
     */
    object Spacing {
        val none = 0.dp
        val xxs = 2.dp
        val xs = 4.dp
        val sm = 8.dp
        val md = 12.dp
        val lg = 16.dp
        val xl = 20.dp
        val xxl = 24.dp
        val xxxl = 32.dp
        val huge = 48.dp
        val massive = 64.dp
    }

    /**
     * Component Sizes
     * Standard sizes for common components
     */
    object Size {
        // Icons
        val iconXs = 12.dp
        val iconSm = 16.dp
        val iconMd = 20.dp
        val iconLg = 24.dp
        val iconXl = 32.dp
        val iconXxl = 48.dp

        // Buttons
        val buttonHeightSm = 36.dp
        val buttonHeightMd = 44.dp
        val buttonHeightLg = 56.dp
        val buttonHeightXl = 64.dp

        // Touch targets
        val touchTarget = 48.dp
        val touchTargetSm = 40.dp

        // Avatars
        val avatarXs = 24.dp
        val avatarSm = 32.dp
        val avatarMd = 40.dp
        val avatarLg = 48.dp
        val avatarXl = 56.dp
        val avatarXxl = 72.dp

        // Cards
        val cardMinHeight = 80.dp
        val cardHeroHeight = 220.dp
    }

    /**
     * Opacity Scale
     * For consistent transparency usage
     */
    object Opacity {
        const val invisible = 0f
        const val hint = 0.08f
        const val faint = 0.12f
        const val subtle = 0.2f
        const val light = 0.4f
        const val medium = 0.6f
        const val strong = 0.8f
        const val full = 1f

        // Semantic
        const val disabled = 0.38f
        const val hover = 0.04f
        const val pressed = 0.12f
        const val focus = 0.12f
        const val selected = 0.16f
    }

    /**
     * Z-Index / Layer Order
     * For stacking context management
     */
    object Layer {
        const val base = 0f
        const val card = 1f
        const val elevated = 2f
        const val sticky = 3f
        const val overlay = 4f
        const val modal = 5f
        const val toast = 6f
        const val tooltip = 7f
    }

    /**
     * Animation Spring Configuration
     */
    object Spring {
        // Dampening ratios
        const val bouncy = 0.6f
        const val smooth = 0.8f
        const val stiff = 0.9f
        const val noBounce = 1f

        // Stiffness
        const val veryLow = 100f
        const val low = 200f
        const val medium = 400f
        const val high = 700f
        const val veryHigh = 1000f
    }

    /**
     * Gesture Thresholds
     */
    object Gesture {
        val swipeThreshold = 56.dp
        val swipeVelocity = 125f
        val pullRefreshThreshold = 80.dp
        val longPressTimeout = 500L  // milliseconds
        val doubleTapTimeout = 300L

        // Scale factors
        const val pressScale = 0.97f
        const val hoverScale = 1.02f
        const val activeScale = 0.95f
    }

    /**
     * Content Constraints
     */
    object Content {
        val maxWidthCompact = 600.dp
        val maxWidthMedium = 840.dp
        val maxWidthExpanded = 1200.dp

        val listItemHeight = 72.dp
        val compactListItemHeight = 56.dp

        const val maxLines1 = 1
        const val maxLines2 = 2
        const val maxLines3 = 3
    }
}
