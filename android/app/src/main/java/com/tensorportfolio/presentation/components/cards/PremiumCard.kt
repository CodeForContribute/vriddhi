package com.tensorportfolio.presentation.components.cards

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients

/**
 * Card hierarchy levels for premium design system
 */
enum class CardLevel {
    Hero,       // Main portfolio card - highest elevation, mesh gradient
    Primary,    // Holding cards, config cards - medium elevation
    Secondary,  // Metric cards, chips - lower elevation
    Inline      // List items, tax lots - minimal elevation
}

/**
 * Premium Card component with glassmorphism, animated borders, and haptic feedback
 */
@Composable
fun PremiumCard(
    modifier: Modifier = Modifier,
    level: CardLevel = CardLevel.Primary,
    gradientColors: List<Color>? = null,
    enableMeshGradient: Boolean = level == CardLevel.Hero,
    enableAnimatedBorder: Boolean = level == CardLevel.Hero,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val view = LocalView.current
    val isDarkTheme = isSystemInDarkTheme()
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val elevation = when (level) {
        CardLevel.Hero -> TensorDesignTokens.CardElevation.Hero
        CardLevel.Primary -> TensorDesignTokens.CardElevation.Primary
        CardLevel.Secondary -> TensorDesignTokens.CardElevation.Secondary
        CardLevel.Inline -> TensorDesignTokens.CardElevation.Inline
    }

    val cornerRadius = when (level) {
        CardLevel.Hero -> TensorDesignTokens.Radius.xxl
        CardLevel.Primary -> TensorDesignTokens.Radius.xl
        CardLevel.Secondary -> TensorDesignTokens.Radius.lg
        CardLevel.Inline -> TensorDesignTokens.Radius.md
    }

    val shape = RoundedCornerShape(cornerRadius)

    // Animated scale on press
    val scale by animateFloatAsState(
        targetValue = if (isPressed && onClick != null) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    // Animated elevation on press
    val animatedElevation by animateDpAsState(
        targetValue = if (isPressed) elevation / 2 else elevation,
        animationSpec = spring(stiffness = TensorDesignTokens.Spring.high),
        label = "elevation"
    )

    val baseGradientColors = gradientColors ?: when (level) {
        CardLevel.Hero -> TensorGradients.PremiumGradient
        CardLevel.Primary -> TensorGradients.PrimaryGradient
        CardLevel.Secondary -> listOf(
            MaterialTheme.colorScheme.surface,
            MaterialTheme.colorScheme.surfaceVariant
        )
        CardLevel.Inline -> listOf(
            MaterialTheme.colorScheme.surface,
            MaterialTheme.colorScheme.surface
        )
    }

    val shadowColor = baseGradientColors.first()

    Box(
        modifier = modifier
            .scale(scale)
            .shadow(
                elevation = animatedElevation,
                shape = shape,
                ambientColor = shadowColor.copy(alpha = 0.3f),
                spotColor = shadowColor.copy(alpha = 0.3f)
            )
            .clip(shape)
            .then(
                if (enableMeshGradient) {
                    Modifier.meshGradientBackground(baseGradientColors)
                } else {
                    Modifier.background(
                        brush = Brush.linearGradient(
                            colors = baseGradientColors,
                            start = Offset.Zero,
                            end = Offset(1000f, 1000f)
                        )
                    )
                }
            )
            .then(
                if (enableAnimatedBorder) {
                    Modifier.animatedGradientBorder(cornerRadius, baseGradientColors)
                } else Modifier
            )
            .then(
                if (onClick != null) {
                    Modifier.clickable(
                        interactionSource = interactionSource,
                        indication = null
                    ) {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        onClick()
                    }
                } else Modifier
            )
    ) {
        // Decorative elements for Hero cards
        if (level == CardLevel.Hero) {
            DecorativeCircles()
        }
        content()
    }
}

/**
 * Hero Portfolio Card - highest prominence card for main portfolio display
 */
@Composable
fun HeroCard(
    modifier: Modifier = Modifier,
    gradientColors: List<Color> = TensorGradients.PremiumGradient,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    PremiumCard(
        modifier = modifier,
        level = CardLevel.Hero,
        gradientColors = gradientColors,
        enableMeshGradient = true,
        enableAnimatedBorder = true,
        enableHaptics = enableHaptics,
        onClick = onClick,
        content = content
    )
}

/**
 * Primary Card - for holding cards and important content
 */
@Composable
fun PrimaryCard(
    modifier: Modifier = Modifier,
    gradientColors: List<Color>? = null,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    PremiumCard(
        modifier = modifier,
        level = CardLevel.Primary,
        gradientColors = gradientColors,
        enableMeshGradient = false,
        enableAnimatedBorder = false,
        enableHaptics = enableHaptics,
        onClick = onClick,
        content = content
    )
}

/**
 * Secondary Card - for metric cards and supporting content
 */
@Composable
fun SecondaryCard(
    modifier: Modifier = Modifier,
    backgroundColor: Color = MaterialTheme.colorScheme.surface,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && onClick != null) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)

    Surface(
        modifier = modifier
            .scale(scale)
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Secondary,
                shape = shape
            )
            .then(
                if (onClick != null) {
                    Modifier.clickable(
                        interactionSource = interactionSource,
                        indication = null
                    ) {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        onClick()
                    }
                } else Modifier
            ),
        shape = shape,
        color = backgroundColor
    ) {
        Box { content() }
    }
}

/**
 * Inline Card - minimal elevation for list items
 */
@Composable
fun InlineCard(
    modifier: Modifier = Modifier,
    backgroundColor: Color = MaterialTheme.colorScheme.surface,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && onClick != null) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val shape = RoundedCornerShape(TensorDesignTokens.Radius.md)

    Surface(
        modifier = modifier
            .scale(scale)
            .then(
                if (onClick != null) {
                    Modifier.clickable(
                        interactionSource = interactionSource,
                        indication = null
                    ) {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        onClick()
                    }
                } else Modifier
            ),
        shape = shape,
        color = backgroundColor,
        tonalElevation = TensorDesignTokens.CardElevation.Inline
    ) {
        Box { content() }
    }
}

/**
 * Glass-style Hero Card with frosted effect
 */
@Composable
fun GlassHeroCard(
    modifier: Modifier = Modifier,
    tintColor: Color = MaterialTheme.colorScheme.primary,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val isDarkTheme = isSystemInDarkTheme()
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && onClick != null) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val shape = RoundedCornerShape(TensorDesignTokens.Radius.xxl)

    Box(
        modifier = modifier
            .scale(scale)
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Hero,
                shape = shape,
                ambientColor = tintColor.copy(alpha = 0.3f),
                spotColor = tintColor.copy(alpha = 0.3f)
            )
            .clip(shape)
            .background(
                if (isDarkTheme) Color.Black.copy(alpha = 0.4f)
                else Color.White.copy(alpha = 0.8f)
            )
            .border(
                width = 1.dp,
                brush = Brush.linearGradient(
                    colors = listOf(
                        tintColor.copy(alpha = 0.5f),
                        tintColor.copy(alpha = 0.1f)
                    )
                ),
                shape = shape
            )
            .then(
                if (onClick != null) {
                    Modifier.clickable(
                        interactionSource = interactionSource,
                        indication = null
                    ) {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        onClick()
                    }
                } else Modifier
            )
    ) {
        // Glass tint overlay
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    brush = Brush.verticalGradient(
                        colors = listOf(
                            tintColor.copy(alpha = 0.1f),
                            Color.Transparent
                        )
                    )
                )
        )
        content()
    }
}

/**
 * Decorative circles for Hero cards
 */
@Composable
private fun BoxScope.DecorativeCircles() {
    val infiniteTransition = rememberInfiniteTransition(label = "decorCircles")

    val offsetX by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 20f,
        animationSpec = infiniteRepeatable(
            animation = tween(4000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "offsetX"
    )

    val offsetY by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 15f,
        animationSpec = infiniteRepeatable(
            animation = tween(5000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "offsetY"
    )

    // Large decorative circle
    Box(
        modifier = Modifier
            .size(200.dp)
            .offset(x = (200 + offsetX).dp, y = (-50 + offsetY).dp)
            .blur(60.dp)
            .background(
                Color.White.copy(alpha = 0.1f),
                CircleShape
            )
    )

    // Medium decorative circle
    Box(
        modifier = Modifier
            .size(150.dp)
            .offset(x = (-50 - offsetX).dp, y = (150 - offsetY).dp)
            .blur(50.dp)
            .background(
                Color.White.copy(alpha = 0.08f),
                CircleShape
            )
    )

    // Small decorative circle
    Box(
        modifier = Modifier
            .size(80.dp)
            .align(Alignment.TopEnd)
            .offset(x = (-20 + offsetX * 0.5f).dp, y = (30 + offsetY * 0.5f).dp)
            .blur(30.dp)
            .background(
                Color.White.copy(alpha = 0.06f),
                CircleShape
            )
    )
}

/**
 * Extension function for animated mesh gradient background
 */
@Composable
private fun Modifier.meshGradientBackground(
    colors: List<Color>
): Modifier {
    val infiniteTransition = rememberInfiniteTransition(label = "meshGradient")

    val offset1 by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(6000, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "offset1"
    )

    val offset2 by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 0f,
        animationSpec = infiniteRepeatable(
            animation = tween(8000, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "offset2"
    )

    return this.drawBehind {
        val width = size.width
        val height = size.height

        // Create animated mesh gradient effect
        drawRect(
            brush = Brush.linearGradient(
                colors = colors,
                start = Offset(width * offset1, 0f),
                end = Offset(width * (1 - offset1), height)
            )
        )

        // Overlay gradient for depth
        drawRect(
            brush = Brush.radialGradient(
                colors = listOf(
                    colors.first().copy(alpha = 0.3f),
                    Color.Transparent
                ),
                center = Offset(width * offset2, height * (1 - offset2)),
                radius = maxOf(width, height) * 0.8f
            )
        )
    }
}

/**
 * Extension function for animated gradient border
 */
@Composable
private fun Modifier.animatedGradientBorder(
    cornerRadius: Dp,
    colors: List<Color>
): Modifier {
    val infiniteTransition = rememberInfiniteTransition(label = "borderAnimation")

    val animatedOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(3000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "borderOffset"
    )

    val animatedBrush = Brush.linearGradient(
        colors = colors + colors.first(),
        start = Offset(animatedOffset, 0f),
        end = Offset(animatedOffset + 500f, 500f)
    )

    return this.border(
        width = 1.5.dp,
        brush = animatedBrush,
        shape = RoundedCornerShape(cornerRadius)
    )
}

/**
 * Stats Row for Hero Cards
 */
@Composable
fun HeroStatsRow(
    modifier: Modifier = Modifier,
    stats: List<Pair<String, String>>
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = Color.White.copy(alpha = TensorDesignTokens.Glass.backgroundAlpha)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.lg),
            horizontalArrangement = Arrangement.SpaceAround
        ) {
            stats.forEachIndexed { index, (value, label) ->
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        text = value,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                    Text(
                        text = label,
                        style = MaterialTheme.typography.labelSmall,
                        color = Color.White.copy(alpha = 0.7f)
                    )
                }
                if (index < stats.lastIndex) {
                    Box(
                        modifier = Modifier
                            .width(1.dp)
                            .height(32.dp)
                            .background(Color.White.copy(alpha = 0.3f))
                    )
                }
            }
        }
    }
}
