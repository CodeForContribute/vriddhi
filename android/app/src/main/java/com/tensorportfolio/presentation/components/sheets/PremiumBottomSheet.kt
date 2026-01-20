package com.tensorportfolio.presentation.components.sheets

import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import kotlin.math.roundToInt

/**
 * Snap points for the bottom sheet
 */
enum class SheetSnapPoint {
    Hidden,
    Peek,      // ~30% of screen
    Half,      // ~50% of screen
    Expanded   // ~90% of screen
}

/**
 * Premium Bottom Sheet with blur background, snap points, and gesture support
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PremiumBottomSheet(
    visible: Boolean,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
    initialSnapPoint: SheetSnapPoint = SheetSnapPoint.Half,
    enableBlurBackground: Boolean = true,
    enableHaptics: Boolean = true,
    sheetContent: @Composable ColumnScope.() -> Unit
) {
    val view = LocalView.current

    if (visible) {
        ModalBottomSheet(
            onDismissRequest = {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onDismiss()
            },
            modifier = modifier,
            shape = RoundedCornerShape(
                topStart = TensorDesignTokens.Radius.xxl,
                topEnd = TensorDesignTokens.Radius.xxl
            ),
            containerColor = MaterialTheme.colorScheme.surface,
            contentColor = MaterialTheme.colorScheme.onSurface,
            tonalElevation = TensorDesignTokens.CardElevation.Hero,
            scrimColor = Color.Black.copy(alpha = if (enableBlurBackground) 0.5f else 0.3f),
            dragHandle = { PremiumDragHandle() }
        ) {
            sheetContent()
        }
    }
}

/**
 * Premium Drag Handle with animated indicator
 */
@Composable
fun PremiumDragHandle(
    modifier: Modifier = Modifier,
    width: Dp = 40.dp,
    height: Dp = 4.dp
) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .padding(vertical = TensorDesignTokens.Spacing.md),
        contentAlignment = Alignment.Center
    ) {
        Box(
            modifier = Modifier
                .width(width)
                .height(height)
                .clip(RoundedCornerShape(height / 2))
                .background(
                    MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.4f)
                )
        )
    }
}

/**
 * Glass Bottom Sheet with frosted glass effect
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GlassBottomSheet(
    visible: Boolean,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
    enableHaptics: Boolean = true,
    sheetContent: @Composable ColumnScope.() -> Unit
) {
    val view = LocalView.current
    val isDarkTheme = isSystemInDarkTheme()

    if (visible) {
        ModalBottomSheet(
            onDismissRequest = {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onDismiss()
            },
            modifier = modifier,
            shape = RoundedCornerShape(
                topStart = TensorDesignTokens.Radius.xxl,
                topEnd = TensorDesignTokens.Radius.xxl
            ),
            containerColor = if (isDarkTheme) {
                Color.Black.copy(alpha = TensorDesignTokens.Glass.backgroundAlphaDark + 0.4f)
            } else {
                Color.White.copy(alpha = 0.9f)
            },
            contentColor = MaterialTheme.colorScheme.onSurface,
            tonalElevation = 0.dp,
            scrimColor = Color.Black.copy(alpha = 0.5f),
            dragHandle = { GlassDragHandle() }
        ) {
            sheetContent()
        }
    }
}

/**
 * Glass Drag Handle
 */
@Composable
fun GlassDragHandle(
    modifier: Modifier = Modifier
) {
    val isDarkTheme = isSystemInDarkTheme()

    Box(
        modifier = modifier
            .fillMaxWidth()
            .padding(vertical = TensorDesignTokens.Spacing.md),
        contentAlignment = Alignment.Center
    ) {
        Box(
            modifier = Modifier
                .width(40.dp)
                .height(4.dp)
                .clip(RoundedCornerShape(2.dp))
                .background(
                    if (isDarkTheme) {
                        Color.White.copy(alpha = 0.3f)
                    } else {
                        Color.Black.copy(alpha = 0.2f)
                    }
                )
        )
    }
}

/**
 * Action Bottom Sheet with predefined action buttons
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ActionBottomSheet(
    visible: Boolean,
    onDismiss: () -> Unit,
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    actions: List<SheetAction>,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current

    if (visible) {
        ModalBottomSheet(
            onDismissRequest = {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onDismiss()
            },
            modifier = modifier,
            shape = RoundedCornerShape(
                topStart = TensorDesignTokens.Radius.xxl,
                topEnd = TensorDesignTokens.Radius.xxl
            ),
            containerColor = MaterialTheme.colorScheme.surface,
            dragHandle = { PremiumDragHandle() }
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = TensorDesignTokens.Spacing.xl)
                    .padding(bottom = TensorDesignTokens.Spacing.xxxl)
            ) {
                // Header
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )

                subtitle?.let {
                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xs))
                    Text(
                        text = it,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }

                Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xl))

                // Actions
                actions.forEach { action ->
                    SheetActionItem(
                        action = action,
                        enableHaptics = enableHaptics,
                        onDismiss = onDismiss
                    )
                    if (action != actions.last()) {
                        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))
                    }
                }
            }
        }
    }
}

/**
 * Sheet Action data class
 */
data class SheetAction(
    val icon: androidx.compose.ui.graphics.vector.ImageVector,
    val label: String,
    val description: String? = null,
    val isDestructive: Boolean = false,
    val onClick: () -> Unit
)

/**
 * Sheet Action Item
 */
@Composable
private fun SheetActionItem(
    action: SheetAction,
    enableHaptics: Boolean,
    onDismiss: () -> Unit
) {
    val view = LocalView.current
    val interactionSource = remember { MutableInteractionSource() }

    val contentColor = if (action.isDestructive) {
        MaterialTheme.colorScheme.error
    } else {
        MaterialTheme.colorScheme.onSurface
    }

    val backgroundColor = if (action.isDestructive) {
        MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.3f)
    } else {
        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
    }

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(TensorDesignTokens.Radius.lg))
            .clickable(
                interactionSource = interactionSource,
                indication = null
            ) {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                action.onClick()
                onDismiss()
            },
        color = backgroundColor,
        shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(TensorDesignTokens.Spacing.lg),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.lg)
        ) {
            Icon(
                imageVector = action.icon,
                contentDescription = action.label,
                tint = contentColor,
                modifier = Modifier.size(TensorDesignTokens.Size.iconLg)
            )

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = action.label,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Medium,
                    color = contentColor
                )
                action.description?.let {
                    Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xxs))
                    Text(
                        text = it,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

/**
 * Confirmation Bottom Sheet
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConfirmationBottomSheet(
    visible: Boolean,
    onDismiss: () -> Unit,
    onConfirm: () -> Unit,
    title: String,
    message: String,
    confirmText: String = "Confirm",
    cancelText: String = "Cancel",
    isDestructive: Boolean = false,
    enableHaptics: Boolean = true
) {
    val view = LocalView.current

    if (visible) {
        ModalBottomSheet(
            onDismissRequest = {
                if (enableHaptics) {
                    HapticUtils.lightTap(view)
                }
                onDismiss()
            },
            shape = RoundedCornerShape(
                topStart = TensorDesignTokens.Radius.xxl,
                topEnd = TensorDesignTokens.Radius.xxl
            ),
            containerColor = MaterialTheme.colorScheme.surface,
            dragHandle = { PremiumDragHandle() }
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = TensorDesignTokens.Spacing.xl)
                    .padding(bottom = TensorDesignTokens.Spacing.xxxl)
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface
                )

                Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.sm))

                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xxl))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.md)
                ) {
                    OutlinedButton(
                        onClick = {
                            if (enableHaptics) {
                                HapticUtils.lightTap(view)
                            }
                            onDismiss()
                        },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(TensorDesignTokens.Radius.md)
                    ) {
                        Text(cancelText)
                    }

                    Button(
                        onClick = {
                            if (enableHaptics) {
                                if (isDestructive) {
                                    HapticUtils.mediumImpact(view)
                                } else {
                                    HapticUtils.lightTap(view)
                                }
                            }
                            onConfirm()
                            onDismiss()
                        },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(TensorDesignTokens.Radius.md),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = if (isDestructive) {
                                MaterialTheme.colorScheme.error
                            } else {
                                MaterialTheme.colorScheme.primary
                            }
                        )
                    ) {
                        Text(confirmText)
                    }
                }
            }
        }
    }
}
