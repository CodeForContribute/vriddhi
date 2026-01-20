package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay

/**
 * Button state for success/error animations
 */
enum class ButtonState {
    Idle,
    Loading,
    Success,
    Error
}

/**
 * Enhanced Gradient Button with haptic feedback, state animations, and shimmer effect
 */
@Composable
fun GradientButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
    isLoading: Boolean = loading,
    state: ButtonState = if (loading || isLoading) ButtonState.Loading else ButtonState.Idle,
    gradientColors: List<Color> = TensorGradients.PrimaryGradient,
    gradient: Brush? = null,
    icon: ImageVector? = null,
    height: Dp = TensorDesignTokens.Size.buttonHeightLg,
    cornerRadius: Dp = TensorDesignTokens.Radius.lg,
    enableHaptics: Boolean = true,
    enableShimmer: Boolean = true,
    onStateChange: ((ButtonState) -> Unit)? = null
) {
    val view = LocalView.current
    val actualLoading = loading || isLoading || state == ButtonState.Loading
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    // Track internal state for animations
    var internalState by remember { mutableStateOf(state) }

    LaunchedEffect(state) {
        internalState = state
        if (state == ButtonState.Success || state == ButtonState.Error) {
            delay(2000)
            internalState = ButtonState.Idle
            onStateChange?.invoke(ButtonState.Idle)
        }
    }

    // Animated scale on press
    val scale by animateFloatAsState(
        targetValue = when {
            isPressed && enabled -> TensorDesignTokens.Gesture.pressScale
            internalState == ButtonState.Success -> 1.05f
            else -> 1f
        },
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    // Animated shadow on press
    val shadowElevation by animateDpAsState(
        targetValue = when {
            isPressed && enabled -> 4.dp
            internalState == ButtonState.Success -> 16.dp
            else -> 12.dp
        },
        animationSpec = spring(stiffness = TensorDesignTokens.Spring.high),
        label = "shadow"
    )

    // Shake animation for error state
    val shakeOffset by animateFloatAsState(
        targetValue = 0f,
        animationSpec = if (internalState == ButtonState.Error) {
            keyframes {
                durationMillis = TensorDesignTokens.Motion.cardReveal
                0f at 0
                -10f at 50
                10f at 100
                -10f at 150
                10f at 200
                -5f at 250
                5f at 300
                0f at 350
            }
        } else {
            spring()
        },
        label = "shake"
    )

    // Shimmer animation for loading
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = -500f,
        targetValue = 500f,
        animationSpec = infiniteRepeatable(
            animation = tween(TensorDesignTokens.Motion.shimmer, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    // Button colors based on state
    val currentGradientColors = when (internalState) {
        ButtonState.Success -> TensorGradients.SuccessGradient
        ButtonState.Error -> TensorGradients.DangerGradient
        else -> if (enabled) gradientColors else listOf(
            Color.Gray.copy(alpha = 0.5f),
            Color.Gray.copy(alpha = 0.7f)
        )
    }

    val actualBrush = if (internalState == ButtonState.Idle || internalState == ButtonState.Loading) {
        gradient ?: Brush.linearGradient(
            colors = currentGradientColors,
            start = Offset.Zero,
            end = Offset(500f, 0f)
        )
    } else {
        Brush.linearGradient(
            colors = currentGradientColors,
            start = Offset.Zero,
            end = Offset(500f, 0f)
        )
    }

    // Shimmer overlay brush
    val shimmerBrush = if (actualLoading && enableShimmer) {
        Brush.linearGradient(
            colors = listOf(
                Color.Transparent,
                Color.White.copy(alpha = 0.3f),
                Color.Transparent
            ),
            start = Offset(shimmerOffset - 200f, 0f),
            end = Offset(shimmerOffset + 200f, 0f)
        )
    } else null

    Box(
        modifier = modifier
            .scale(scale)
            .graphicsLayer {
                translationX = if (internalState == ButtonState.Error) shakeOffset else 0f
            }
            .height(height)
            .shadow(
                elevation = shadowElevation,
                shape = RoundedCornerShape(cornerRadius),
                ambientColor = currentGradientColors.first().copy(alpha = 0.3f),
                spotColor = currentGradientColors.first().copy(alpha = 0.3f)
            )
            .clip(RoundedCornerShape(cornerRadius))
            .background(brush = actualBrush)
            .then(
                shimmerBrush?.let {
                    Modifier.background(brush = it)
                } ?: Modifier
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled && !actualLoading && internalState == ButtonState.Idle,
                onClick = {
                    if (enableHaptics) {
                        HapticUtils.lightTap(view)
                    }
                    onClick()
                }
            ),
        contentAlignment = Alignment.Center
    ) {
        when (internalState) {
            ButtonState.Loading -> {
                CircularProgressIndicator(
                    modifier = Modifier.size(24.dp),
                    color = Color.White,
                    strokeWidth = 2.5.dp
                )
            }
            ButtonState.Success -> {
                LaunchedEffect(Unit) {
                    if (enableHaptics) {
                        HapticUtils.success(view)
                    }
                }
                Row(
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Check,
                        contentDescription = "Success",
                        tint = Color.White,
                        modifier = Modifier.size(24.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        text = "Success!",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                }
            }
            ButtonState.Error -> {
                LaunchedEffect(Unit) {
                    if (enableHaptics) {
                        HapticUtils.error(view)
                    }
                }
                Row(
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Close,
                        contentDescription = "Error",
                        tint = Color.White,
                        modifier = Modifier.size(24.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(
                        text = "Failed",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                }
            }
            ButtonState.Idle -> {
                Row(
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    icon?.let {
                        Icon(
                            imageVector = it,
                            contentDescription = null,
                            tint = Color.White,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                    }
                    Text(
                        text = text,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                }
            }
        }
    }
}

/**
 * Gradient Outlined Button with enhanced animations
 */
@Composable
fun GradientOutlinedButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
    gradientColors: List<Color> = TensorGradients.PrimaryGradient,
    icon: ImageVector? = null,
    height: Dp = TensorDesignTokens.Size.buttonHeightLg,
    cornerRadius: Dp = TensorDesignTokens.Radius.lg,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    // Animated background alpha on press
    val backgroundAlpha by animateFloatAsState(
        targetValue = if (isPressed) 0.1f else 0f,
        animationSpec = tween(TensorDesignTokens.Motion.press),
        label = "bgAlpha"
    )

    val activeColors = if (enabled) gradientColors else listOf(Color.Gray, Color.Gray)

    Box(
        modifier = modifier
            .scale(scale)
            .height(height)
            .clip(RoundedCornerShape(cornerRadius))
            .background(
                brush = Brush.linearGradient(colors = activeColors),
                shape = RoundedCornerShape(cornerRadius)
            )
            .padding(1.5.dp)
            .clip(RoundedCornerShape(cornerRadius - 1.dp))
            .background(MaterialTheme.colorScheme.surface)
            .then(
                if (backgroundAlpha > 0f) {
                    Modifier.background(
                        activeColors.first().copy(alpha = backgroundAlpha)
                    )
                } else Modifier
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled && !loading,
                onClick = {
                    if (enableHaptics) {
                        HapticUtils.lightTap(view)
                    }
                    onClick()
                }
            ),
        contentAlignment = Alignment.Center
    ) {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(24.dp),
                color = activeColors.first(),
                strokeWidth = 2.5.dp
            )
        } else {
            Row(
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically
            ) {
                icon?.let {
                    Icon(
                        imageVector = it,
                        contentDescription = null,
                        tint = activeColors.first(),
                        modifier = Modifier.size(20.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                }
                Text(
                    text = text,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = if (enabled) MaterialTheme.colorScheme.onSurface else Color.Gray
                )
            }
        }
    }
}

/**
 * Icon-only Gradient Button
 */
@Composable
fun GradientIconButton(
    icon: ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    gradientColors: List<Color> = TensorGradients.PrimaryGradient,
    size: Dp = TensorDesignTokens.Size.touchTarget,
    enableHaptics: Boolean = true,
    contentDescription: String? = null
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val activeColors = if (enabled) gradientColors else listOf(Color.Gray, Color.Gray)

    Box(
        modifier = modifier
            .scale(scale)
            .size(size)
            .shadow(
                elevation = 8.dp,
                shape = RoundedCornerShape(size / 4),
                ambientColor = activeColors.first().copy(alpha = 0.3f),
                spotColor = activeColors.first().copy(alpha = 0.3f)
            )
            .clip(RoundedCornerShape(size / 4))
            .background(
                brush = Brush.linearGradient(colors = activeColors)
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled,
                onClick = {
                    if (enableHaptics) {
                        HapticUtils.lightTap(view)
                    }
                    onClick()
                }
            ),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = Color.White,
            modifier = Modifier.size(size * 0.5f)
        )
    }
}

/**
 * Pill-shaped action button
 */
@Composable
fun PillButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    icon: ImageVector? = null,
    backgroundColor: Color = MaterialTheme.colorScheme.primaryContainer,
    contentColor: Color = MaterialTheme.colorScheme.onPrimaryContainer,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    Surface(
        modifier = modifier.scale(scale),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.full),
        color = if (enabled) backgroundColor else backgroundColor.copy(alpha = 0.5f),
        onClick = {
            if (enabled) {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onClick()
            }
        }
    ) {
        Row(
            modifier = Modifier.padding(
                horizontal = TensorDesignTokens.Spacing.lg,
                vertical = TensorDesignTokens.Spacing.sm
            ),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically
        ) {
            icon?.let {
                Icon(
                    imageVector = it,
                    contentDescription = null,
                    tint = contentColor,
                    modifier = Modifier.size(TensorDesignTokens.Size.iconSm)
                )
                Spacer(modifier = Modifier.width(TensorDesignTokens.Spacing.xs))
            }
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium,
                color = contentColor
            )
        }
    }
}

/**
 * Floating Action Button with gradient
 */
@Composable
fun GradientFAB(
    icon: ImageVector,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    gradientColors: List<Color> = TensorGradients.PrimaryGradient,
    size: Dp = 56.dp,
    enableHaptics: Boolean = true,
    contentDescription: String? = null
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed) TensorDesignTokens.Gesture.pressScale else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val shadowElevation by animateDpAsState(
        targetValue = if (isPressed) 8.dp else 16.dp,
        animationSpec = spring(stiffness = TensorDesignTokens.Spring.high),
        label = "shadow"
    )

    Box(
        modifier = modifier
            .scale(scale)
            .size(size)
            .shadow(
                elevation = shadowElevation,
                shape = RoundedCornerShape(size / 4),
                ambientColor = gradientColors.first().copy(alpha = 0.4f),
                spotColor = gradientColors.first().copy(alpha = 0.4f)
            )
            .clip(RoundedCornerShape(size / 4))
            .background(
                brush = Brush.linearGradient(colors = gradientColors)
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                onClick = {
                    if (enableHaptics) {
                        HapticUtils.mediumImpact(view)
                    }
                    onClick()
                }
            ),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = Color.White,
            modifier = Modifier.size(24.dp)
        )
    }
}
