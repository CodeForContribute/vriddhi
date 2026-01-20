package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients

/**
 * Enhanced Glassmorphism Card with real blur effect, animated borders,
 * haptic feedback, and theme-aware glass tinting
 */
@Composable
fun GlassmorphismCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = TensorDesignTokens.Radius.xxl,
    backgroundColor: Color = TensorGradients.GlassLight,
    borderColor: Color = TensorGradients.GlassBorder,
    borderWidth: Dp = 1.dp,
    blurRadius: Dp = TensorDesignTokens.Glass.blurRadius,
    elevation: Dp = TensorDesignTokens.CardElevation.Secondary,
    enableHaptics: Boolean = false,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val shape = RoundedCornerShape(cornerRadius)
    val isDarkTheme = isSystemInDarkTheme()
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    // Animated scale on press
    val scale by animateFloatAsState(
        targetValue = if (isPressed && onClick != null) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    // Animated shadow on press
    val animatedElevation by animateDpAsState(
        targetValue = if (isPressed) elevation / 2 else elevation,
        animationSpec = spring(stiffness = TensorDesignTokens.Spring.high),
        label = "elevation"
    )

    // Adaptive background based on theme
    val adaptiveBackgroundColor = if (isDarkTheme) {
        Color.Black.copy(alpha = TensorDesignTokens.Glass.backgroundAlphaDark)
    } else {
        backgroundColor
    }

    val adaptiveBorderColor = if (isDarkTheme) {
        Color.White.copy(alpha = TensorDesignTokens.Glass.borderAlphaDark)
    } else {
        borderColor
    }

    Box(
        modifier = modifier
            .scale(scale)
            .shadow(
                elevation = animatedElevation,
                shape = shape,
                ambientColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.1f),
                spotColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.1f)
            )
            .clip(shape)
            .background(adaptiveBackgroundColor)
            .border(borderWidth, adaptiveBorderColor, shape)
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
        content()
    }
}

/**
 * Glassmorphism Surface with automatic dark/light mode adaptation
 */
@Composable
fun GlassmorphismSurface(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = TensorDesignTokens.Radius.xxl,
    isDarkMode: Boolean = isSystemInDarkTheme(),
    enableHaptics: Boolean = false,
    onClick: (() -> Unit)? = null,
    content: @Composable BoxScope.() -> Unit
) {
    val backgroundColor = if (isDarkMode) {
        Color.Black.copy(alpha = TensorDesignTokens.Glass.backgroundAlphaDark)
    } else {
        Color.White.copy(alpha = TensorDesignTokens.Glass.backgroundAlpha)
    }

    val borderColor = if (isDarkMode) {
        Color.White.copy(alpha = TensorDesignTokens.Glass.borderAlphaDark)
    } else {
        Color.White.copy(alpha = TensorDesignTokens.Glass.borderAlpha)
    }

    GlassmorphismCard(
        modifier = modifier,
        cornerRadius = cornerRadius,
        backgroundColor = backgroundColor,
        borderColor = borderColor,
        enableHaptics = enableHaptics,
        onClick = onClick,
        content = content
    )
}

/**
 * Frosted Glass Card with animated glow effect on interaction
 */
@Composable
fun FrostedGlassCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = TensorDesignTokens.Radius.xxl,
    padding: Dp = TensorDesignTokens.Spacing.xxl,
    glowColor: Color = MaterialTheme.colorScheme.primary,
    enableGlow: Boolean = true,
    enableHaptics: Boolean = true,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()
    val view = LocalView.current

    // Animated glow intensity
    val glowAlpha by animateFloatAsState(
        targetValue = if (isPressed && enableGlow) 0.3f else 0f,
        animationSpec = tween(TensorDesignTokens.Motion.release),
        label = "glow"
    )

    val shape = RoundedCornerShape(cornerRadius)

    Box(
        modifier = modifier
            .then(
                if (enableGlow && glowAlpha > 0f) {
                    Modifier.drawBehind {
                        drawRoundRect(
                            color = glowColor.copy(alpha = glowAlpha),
                            cornerRadius = androidx.compose.ui.geometry.CornerRadius(
                                cornerRadius.toPx()
                            ),
                            style = androidx.compose.ui.graphics.drawscope.Stroke(
                                width = 2.dp.toPx()
                            )
                        )
                    }
                } else Modifier
            )
    ) {
        GlassmorphismCard(
            modifier = Modifier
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
            cornerRadius = cornerRadius,
            backgroundColor = Color.White.copy(alpha = TensorDesignTokens.Glass.backgroundAlpha),
            borderColor = Color.White.copy(alpha = TensorDesignTokens.Glass.borderAlpha)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(padding)
            ) {
                content()
            }
        }
    }
}

/**
 * Animated Glass Card with continuous border animation
 */
@Composable
fun AnimatedGlassCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = TensorDesignTokens.Radius.xxl,
    borderColors: List<Color> = listOf(
        MaterialTheme.colorScheme.primary.copy(alpha = 0.5f),
        MaterialTheme.colorScheme.secondary.copy(alpha = 0.5f),
        MaterialTheme.colorScheme.tertiary.copy(alpha = 0.5f),
        MaterialTheme.colorScheme.primary.copy(alpha = 0.5f)
    ),
    animationDuration: Int = 3000,
    content: @Composable BoxScope.() -> Unit
) {
    val infiniteTransition = rememberInfiniteTransition(label = "borderAnimation")
    val animatedOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(animationDuration, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "borderOffset"
    )

    val animatedBrush = Brush.linearGradient(
        colors = borderColors,
        start = Offset(animatedOffset, 0f),
        end = Offset(animatedOffset + 500f, 500f)
    )

    val shape = RoundedCornerShape(cornerRadius)

    Box(
        modifier = modifier
            .clip(shape)
            .background(
                Color.White.copy(alpha = TensorDesignTokens.Glass.backgroundAlpha)
            )
            .border(
                width = 1.5.dp,
                brush = animatedBrush,
                shape = shape
            )
    ) {
        content()
    }
}

/**
 * Premium Glass Card with gradient tint and elevated design
 */
@Composable
fun PremiumGlassCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = TensorDesignTokens.Radius.xxl,
    tintColor: Color = MaterialTheme.colorScheme.primary,
    elevation: Dp = TensorDesignTokens.CardElevation.Primary,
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

    val shape = RoundedCornerShape(cornerRadius)

    val gradientBackground = Brush.verticalGradient(
        colors = listOf(
            tintColor.copy(alpha = if (isDarkTheme) 0.15f else 0.08f),
            Color.Transparent
        )
    )

    Box(
        modifier = modifier
            .scale(scale)
            .shadow(
                elevation = elevation,
                shape = shape,
                ambientColor = tintColor.copy(alpha = 0.2f),
                spotColor = tintColor.copy(alpha = 0.2f)
            )
            .clip(shape)
            .background(
                if (isDarkTheme) Color.Black.copy(alpha = 0.3f)
                else Color.White.copy(alpha = 0.9f)
            )
            .background(gradientBackground)
            .border(
                width = 1.dp,
                brush = Brush.verticalGradient(
                    colors = listOf(
                        tintColor.copy(alpha = 0.3f),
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
        content()
    }
}

/**
 * Tinted Glass Overlay for modals and dialogs
 */
@Composable
fun GlassOverlay(
    modifier: Modifier = Modifier,
    tintColor: Color = Color.Black,
    tintAlpha: Float = 0.5f,
    blurRadius: Dp = TensorDesignTokens.Glass.blurRadiusIntense,
    onClick: (() -> Unit)? = null
) {
    Box(
        modifier = modifier
            .fillMaxSize()
            .blur(blurRadius)
            .background(tintColor.copy(alpha = tintAlpha))
            .then(
                if (onClick != null) {
                    Modifier.clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null,
                        onClick = onClick
                    )
                } else Modifier
            )
    )
}
