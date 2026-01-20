package com.tensorportfolio.presentation.components.inputs

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients

/**
 * Premium Toggle with spring physics animation
 */
@Composable
fun PremiumToggle(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    enableHaptics: Boolean = true,
    trackWidth: Dp = 56.dp,
    trackHeight: Dp = 32.dp,
    thumbSize: Dp = 28.dp
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    // Spring animation for thumb position
    val thumbOffset by animateFloatAsState(
        targetValue = if (checked) 1f else 0f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "thumbOffset"
    )

    // Animated track color
    val trackColor by animateColorAsState(
        targetValue = when {
            !enabled -> MaterialTheme.colorScheme.surfaceVariant
            checked -> TensorGradients.RiskLow
            else -> MaterialTheme.colorScheme.surfaceVariant
        },
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "trackColor"
    )

    // Scale animation on press
    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) 0.95f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    // Thumb scale animation
    val thumbScale by animateFloatAsState(
        targetValue = if (isPressed && enabled) 1.1f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "thumbScale"
    )

    Box(
        modifier = modifier
            .scale(scale)
            .width(trackWidth)
            .height(trackHeight)
            .clip(RoundedCornerShape(trackHeight / 2))
            .background(trackColor)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled
            ) {
                if (enableHaptics) {
                    if (checked) {
                        HapticUtils.toggleOff(view)
                    } else {
                        HapticUtils.toggleOn(view)
                    }
                }
                onCheckedChange(!checked)
            }
            .padding(2.dp)
    ) {
        // Thumb
        val thumbPadding = (trackHeight - thumbSize) / 2 - 2.dp
        val maxOffset = trackWidth - thumbSize - 4.dp

        Box(
            modifier = Modifier
                .size(thumbSize)
                .scale(thumbScale)
                .offset(x = maxOffset * thumbOffset)
                .shadow(4.dp, CircleShape)
                .background(Color.White, CircleShape),
            contentAlignment = Alignment.Center
        ) {
            // Check/X icon inside thumb
            if (checked) {
                Icon(
                    imageVector = Icons.Default.Check,
                    contentDescription = null,
                    modifier = Modifier.size(14.dp),
                    tint = TensorGradients.RiskLow
                )
            }
        }
    }
}

/**
 * Gradient Toggle with colorful track
 */
@Composable
fun GradientToggle(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    enableHaptics: Boolean = true,
    gradientColors: List<Color> = TensorGradients.PrimaryGradient,
    trackWidth: Dp = 56.dp,
    trackHeight: Dp = 32.dp,
    thumbSize: Dp = 28.dp
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }

    val thumbOffset by animateFloatAsState(
        targetValue = if (checked) 1f else 0f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "thumbOffset"
    )

    val trackAlpha by animateFloatAsState(
        targetValue = if (checked) 1f else 0.3f,
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "trackAlpha"
    )

    val maxOffset = trackWidth - thumbSize - 4.dp

    Box(
        modifier = modifier
            .width(trackWidth)
            .height(trackHeight)
            .clip(RoundedCornerShape(trackHeight / 2))
            .background(
                brush = Brush.linearGradient(
                    colors = gradientColors.map { it.copy(alpha = trackAlpha * (if (enabled) 1f else 0.5f)) }
                )
            )
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled
            ) {
                if (enableHaptics) {
                    if (checked) {
                        HapticUtils.toggleOff(view)
                    } else {
                        HapticUtils.toggleOn(view)
                    }
                }
                onCheckedChange(!checked)
            }
            .padding(2.dp)
    ) {
        Box(
            modifier = Modifier
                .size(thumbSize)
                .offset(x = maxOffset * thumbOffset)
                .shadow(4.dp, CircleShape)
                .background(Color.White, CircleShape)
        )
    }
}

/**
 * Labeled Toggle with text on both sides
 */
@Composable
fun LabeledToggle(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    offLabel: String,
    onLabel: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }

    val thumbOffset by animateFloatAsState(
        targetValue = if (checked) 1f else 0f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "thumbOffset"
    )

    val offLabelColor by animateColorAsState(
        targetValue = if (!checked) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
        label = "offLabelColor"
    )

    val onLabelColor by animateColorAsState(
        targetValue = if (checked) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
        label = "onLabelColor"
    )

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
    ) {
        Text(
            text = offLabel,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = if (!checked) FontWeight.SemiBold else FontWeight.Normal,
            color = offLabelColor
        )

        PremiumToggle(
            checked = checked,
            onCheckedChange = onCheckedChange,
            enabled = enabled,
            enableHaptics = enableHaptics
        )

        Text(
            text = onLabel,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = if (checked) FontWeight.SemiBold else FontWeight.Normal,
            color = onLabelColor
        )
    }
}

/**
 * Segmented Toggle for multiple options
 */
@Composable
fun <T> SegmentedToggle(
    selectedOption: T,
    options: List<T>,
    onOptionSelected: (T) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    enableHaptics: Boolean = true,
    optionLabel: @Composable (T) -> Unit
) {
    val view = LocalView.current
    val selectedIndex = options.indexOf(selectedOption)

    // Animated indicator position
    val indicatorOffset by animateFloatAsState(
        targetValue = selectedIndex.toFloat() / (options.size - 1).coerceAtLeast(1),
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "indicatorOffset"
    )

    Surface(
        modifier = modifier.height(44.dp),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
    ) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(4.dp)
        ) {
            // Indicator
            val indicatorWidth = 1f / options.size

            Box(
                modifier = Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(indicatorWidth)
                    .offset(x = (indicatorOffset * (options.size - 1) * 100 / options.size).dp * 0.8f)
                    .clip(RoundedCornerShape(TensorDesignTokens.Radius.sm))
                    .background(MaterialTheme.colorScheme.surface)
                    .shadow(2.dp, RoundedCornerShape(TensorDesignTokens.Radius.sm))
            )

            // Options
            Row(
                modifier = Modifier.fillMaxSize(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                options.forEachIndexed { index, option ->
                    val isSelected = selectedOption == option

                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .clickable(
                                enabled = enabled,
                                indication = null,
                                interactionSource = remember { MutableInteractionSource() }
                            ) {
                                if (enableHaptics) {
                                    HapticUtils.selection(view)
                                }
                                onOptionSelected(option)
                            },
                        contentAlignment = Alignment.Center
                    ) {
                        optionLabel(option)
                    }
                }
            }
        }
    }
}

/**
 * Icon Toggle Button
 */
@Composable
fun IconToggle(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    checkedIcon: androidx.compose.ui.graphics.vector.ImageVector,
    uncheckedIcon: androidx.compose.ui.graphics.vector.ImageVector,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    enableHaptics: Boolean = true,
    checkedColor: Color = MaterialTheme.colorScheme.primary,
    uncheckedColor: Color = MaterialTheme.colorScheme.onSurfaceVariant
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) 0.85f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scale"
    )

    val iconColor by animateColorAsState(
        targetValue = if (checked) checkedColor else uncheckedColor,
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "iconColor"
    )

    val backgroundColor by animateColorAsState(
        targetValue = if (checked) checkedColor.copy(alpha = 0.15f) else Color.Transparent,
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "backgroundColor"
    )

    Box(
        modifier = modifier
            .scale(scale)
            .size(TensorDesignTokens.Size.touchTarget)
            .clip(CircleShape)
            .background(backgroundColor)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled
            ) {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onCheckedChange(!checked)
            },
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = if (checked) checkedIcon else uncheckedIcon,
            contentDescription = null,
            tint = iconColor,
            modifier = Modifier.size(TensorDesignTokens.Size.iconLg)
        )
    }
}

/**
 * Theme Toggle (Light/Dark mode)
 */
@Composable
fun ThemeToggle(
    isDarkMode: Boolean,
    onToggle: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }

    val thumbOffset by animateFloatAsState(
        targetValue = if (isDarkMode) 1f else 0f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "thumbOffset"
    )

    val trackColor by animateColorAsState(
        targetValue = if (isDarkMode) Color(0xFF1E293B) else Color(0xFFF1F5F9),
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "trackColor"
    )

    val thumbColor by animateColorAsState(
        targetValue = if (isDarkMode) Color(0xFF60A5FA) else Color(0xFFF59E0B),
        animationSpec = tween(TensorDesignTokens.Motion.toggle),
        label = "thumbColor"
    )

    Box(
        modifier = modifier
            .width(64.dp)
            .height(32.dp)
            .clip(RoundedCornerShape(16.dp))
            .background(trackColor)
            .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.2f), RoundedCornerShape(16.dp))
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                if (enableHaptics) {
                    HapticUtils.mediumImpact(view)
                }
                onToggle(!isDarkMode)
            }
            .padding(4.dp)
    ) {
        val maxOffset = 64.dp - 32.dp

        Box(
            modifier = Modifier
                .size(24.dp)
                .offset(x = maxOffset * thumbOffset)
                .shadow(2.dp, CircleShape)
                .background(thumbColor, CircleShape),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = if (isDarkMode) "🌙" else "☀️",
                style = MaterialTheme.typography.labelSmall
            )
        }
    }
}
