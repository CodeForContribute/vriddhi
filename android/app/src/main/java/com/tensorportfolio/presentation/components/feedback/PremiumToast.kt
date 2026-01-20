package com.tensorportfolio.presentation.components.feedback

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay

/**
 * Toast type for different feedback scenarios
 */
enum class ToastType {
    Success,
    Error,
    Warning,
    Info,
    Neutral
}

/**
 * Toast position on screen
 */
enum class ToastPosition {
    Top,
    Bottom
}

/**
 * Premium Toast state holder
 */
class PremiumToastState {
    var isVisible by mutableStateOf(false)
        private set
    var message by mutableStateOf("")
        private set
    var title by mutableStateOf<String?>(null)
        private set
    var type by mutableStateOf(ToastType.Neutral)
        private set
    var duration by mutableStateOf(3000L)
        private set
    var action by mutableStateOf<ToastAction?>(null)
        private set

    fun show(
        message: String,
        title: String? = null,
        type: ToastType = ToastType.Neutral,
        duration: Long = 3000L,
        action: ToastAction? = null
    ) {
        this.message = message
        this.title = title
        this.type = type
        this.duration = duration
        this.action = action
        this.isVisible = true
    }

    fun dismiss() {
        isVisible = false
    }
}

/**
 * Toast action button
 */
data class ToastAction(
    val label: String,
    val onClick: () -> Unit
)

/**
 * Remember toast state
 */
@Composable
fun rememberToastState(): PremiumToastState {
    return remember { PremiumToastState() }
}

/**
 * Premium Toast Component with slide-in animation and auto-dismiss
 */
@Composable
fun PremiumToast(
    state: PremiumToastState,
    modifier: Modifier = Modifier,
    position: ToastPosition = ToastPosition.Top,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current

    // Auto-dismiss
    LaunchedEffect(state.isVisible) {
        if (state.isVisible) {
            if (enableHaptics) {
                when (state.type) {
                    ToastType.Success -> HapticUtils.success(view)
                    ToastType.Error -> HapticUtils.error(view)
                    ToastType.Warning -> HapticUtils.mediumImpact(view)
                    else -> HapticUtils.lightTap(view)
                }
            }
            delay(state.duration)
            state.dismiss()
        }
    }

    AnimatedVisibility(
        visible = state.isVisible,
        modifier = modifier,
        enter = slideInVertically(
            initialOffsetY = { if (position == ToastPosition.Top) -it else it },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeIn(),
        exit = slideOutVertically(
            targetOffsetY = { if (position == ToastPosition.Top) -it else it },
            animationSpec = tween(TensorDesignTokens.Motion.cardReveal)
        ) + fadeOut()
    ) {
        ToastContent(
            message = state.message,
            title = state.title,
            type = state.type,
            action = state.action,
            onDismiss = { state.dismiss() },
            enableHaptics = enableHaptics
        )
    }
}

/**
 * Toast Content
 */
@Composable
private fun ToastContent(
    message: String,
    title: String?,
    type: ToastType,
    action: ToastAction?,
    onDismiss: () -> Unit,
    enableHaptics: Boolean
) {
    val view = LocalView.current
    val isDarkTheme = isSystemInDarkTheme()

    val (icon, iconColor, backgroundColor, borderColor) = getToastColors(type, isDarkTheme)

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = TensorDesignTokens.Spacing.lg)
            .shadow(
                elevation = TensorDesignTokens.CardElevation.Primary,
                shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)
            ),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg),
        color = backgroundColor
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .border(
                    width = 1.dp,
                    color = borderColor,
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)
                )
                .padding(TensorDesignTokens.Spacing.lg),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
        ) {
            // Icon
            Box(
                modifier = Modifier
                    .size(TensorDesignTokens.Size.avatarSm)
                    .clip(CircleShape)
                    .background(iconColor.copy(alpha = 0.15f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = iconColor,
                    modifier = Modifier.size(TensorDesignTokens.Size.iconSm)
                )
            }

            // Content
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.xxs)
            ) {
                title?.let {
                    Text(
                        text = it,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }

            // Action or dismiss
            if (action != null) {
                TextButton(
                    onClick = {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        action.onClick()
                        onDismiss()
                    }
                ) {
                    Text(
                        text = action.label,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = iconColor
                    )
                }
            } else {
                IconButton(
                    onClick = {
                        if (enableHaptics) {
                            HapticUtils.lightTap(view)
                        }
                        onDismiss()
                    },
                    modifier = Modifier.size(TensorDesignTokens.Size.touchTargetSm)
                ) {
                    Icon(
                        imageVector = Icons.Default.Close,
                        contentDescription = "Dismiss",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(TensorDesignTokens.Size.iconSm)
                    )
                }
            }
        }
    }
}

/**
 * Get toast colors based on type
 */
private fun getToastColors(
    type: ToastType,
    isDarkTheme: Boolean
): ToastColors {
    return when (type) {
        ToastType.Success -> ToastColors(
            icon = Icons.Default.CheckCircle,
            iconColor = TensorGradients.RiskLow,
            backgroundColor = if (isDarkTheme) Color(0xFF0A2515) else Color(0xFFF0FDF4),
            borderColor = TensorGradients.RiskLow.copy(alpha = 0.3f)
        )
        ToastType.Error -> ToastColors(
            icon = Icons.Default.Error,
            iconColor = TensorGradients.RiskHigh,
            backgroundColor = if (isDarkTheme) Color(0xFF2D1515) else Color(0xFFFEF2F2),
            borderColor = TensorGradients.RiskHigh.copy(alpha = 0.3f)
        )
        ToastType.Warning -> ToastColors(
            icon = Icons.Default.Warning,
            iconColor = TensorGradients.RiskMedium,
            backgroundColor = if (isDarkTheme) Color(0xFF2D2515) else Color(0xFFFFFBEB),
            borderColor = TensorGradients.RiskMedium.copy(alpha = 0.3f)
        )
        ToastType.Info -> ToastColors(
            icon = Icons.Default.Info,
            iconColor = Color(0xFF3B82F6),
            backgroundColor = if (isDarkTheme) Color(0xFF152540) else Color(0xFFEFF6FF),
            borderColor = Color(0xFF3B82F6).copy(alpha = 0.3f)
        )
        ToastType.Neutral -> ToastColors(
            icon = Icons.Default.Notifications,
            iconColor = if (isDarkTheme) Color.White else Color.Black,
            backgroundColor = if (isDarkTheme) Color(0xFF1E293B) else Color.White,
            borderColor = if (isDarkTheme) Color.White.copy(alpha = 0.1f) else Color.Black.copy(alpha = 0.1f)
        )
    }
}

private data class ToastColors(
    val icon: ImageVector,
    val iconColor: Color,
    val backgroundColor: Color,
    val borderColor: Color
)

/**
 * Toast Host - Container to display toasts at a specific position
 */
@Composable
fun ToastHost(
    state: PremiumToastState,
    modifier: Modifier = Modifier,
    position: ToastPosition = ToastPosition.Top
) {
    Box(
        modifier = modifier.fillMaxSize(),
        contentAlignment = when (position) {
            ToastPosition.Top -> Alignment.TopCenter
            ToastPosition.Bottom -> Alignment.BottomCenter
        }
    ) {
        PremiumToast(
            state = state,
            position = position,
            modifier = Modifier.padding(
                top = if (position == ToastPosition.Top) TensorDesignTokens.Spacing.huge else 0.dp,
                bottom = if (position == ToastPosition.Bottom) TensorDesignTokens.Spacing.huge else 0.dp
            )
        )
    }
}

/**
 * Inline Toast for embedding in layouts
 */
@Composable
fun InlineToast(
    message: String,
    type: ToastType,
    modifier: Modifier = Modifier,
    title: String? = null,
    onDismiss: (() -> Unit)? = null
) {
    val isDarkTheme = isSystemInDarkTheme()
    val (icon, iconColor, backgroundColor, borderColor) = getToastColors(type, isDarkTheme)

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
        color = backgroundColor
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .border(
                    width = 1.dp,
                    color = borderColor,
                    shape = RoundedCornerShape(TensorDesignTokens.Radius.md)
                )
                .padding(TensorDesignTokens.Spacing.md),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm)
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = iconColor,
                modifier = Modifier.size(TensorDesignTokens.Size.iconMd)
            )

            Column(modifier = Modifier.weight(1f)) {
                title?.let {
                    Text(
                        text = it,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                }
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            onDismiss?.let {
                IconButton(
                    onClick = it,
                    modifier = Modifier.size(TensorDesignTokens.Size.touchTargetSm)
                ) {
                    Icon(
                        imageVector = Icons.Default.Close,
                        contentDescription = "Dismiss",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(TensorDesignTokens.Size.iconSm)
                    )
                }
            }
        }
    }
}

/**
 * Snackbar-style Toast at bottom
 */
@Composable
fun BottomToast(
    visible: Boolean,
    message: String,
    modifier: Modifier = Modifier,
    action: ToastAction? = null,
    onDismiss: () -> Unit
) {
    AnimatedVisibility(
        visible = visible,
        modifier = modifier,
        enter = slideInVertically(
            initialOffsetY = { it },
            animationSpec = spring(
                dampingRatio = TensorDesignTokens.Spring.bouncy,
                stiffness = TensorDesignTokens.Spring.medium
            )
        ) + fadeIn(),
        exit = slideOutVertically(
            targetOffsetY = { it },
            animationSpec = tween(TensorDesignTokens.Motion.cardReveal)
        ) + fadeOut()
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.lg),
            shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
            color = MaterialTheme.colorScheme.inverseSurface,
            tonalElevation = TensorDesignTokens.CardElevation.Secondary
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(
                        horizontal = TensorDesignTokens.Spacing.lg,
                        vertical = TensorDesignTokens.Spacing.md
                    ),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.inverseOnSurface,
                    modifier = Modifier.weight(1f)
                )

                action?.let {
                    TextButton(onClick = {
                        it.onClick()
                        onDismiss()
                    }) {
                        Text(
                            text = it.label,
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.inversePrimary
                        )
                    }
                }
            }
        }
    }
}
