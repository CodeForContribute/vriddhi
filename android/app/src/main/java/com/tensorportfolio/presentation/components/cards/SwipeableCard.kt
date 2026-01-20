package com.tensorportfolio.presentation.components.cards

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.HapticUtils
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlin.math.abs
import kotlin.math.roundToInt

/**
 * Swipe action configuration
 */
data class SwipeAction(
    val icon: ImageVector,
    val label: String,
    val color: Color,
    val onAction: () -> Unit
)

/**
 * Swipeable Card with reveal actions (Buy/Sell or custom actions)
 */
@Composable
fun SwipeableCard(
    modifier: Modifier = Modifier,
    leftAction: SwipeAction? = null,
    rightAction: SwipeAction? = null,
    swipeThreshold: Dp = TensorDesignTokens.Gesture.swipeThreshold,
    enableHaptics: Boolean = true,
    cornerRadius: Dp = TensorDesignTokens.Radius.lg,
    content: @Composable BoxScope.() -> Unit
) {
    val view = LocalView.current
    val density = LocalDensity.current
    val swipeThresholdPx = with(density) { swipeThreshold.toPx() }
    val maxSwipePx = with(density) { 100.dp.toPx() }

    var offsetX by remember { mutableFloatStateOf(0f) }
    var isSwipedLeft by remember { mutableStateOf(false) }
    var isSwipedRight by remember { mutableStateOf(false) }
    var hasTriggeredHaptic by remember { mutableStateOf(false) }

    // Animated offset
    val animatedOffset by animateFloatAsState(
        targetValue = offsetX,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.smooth,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "swipeOffset"
    )

    // Background reveal progress
    val revealProgress = (abs(animatedOffset) / maxSwipePx).coerceIn(0f, 1f)

    // Background color based on swipe direction
    val backgroundColor by animateColorAsState(
        targetValue = when {
            animatedOffset > swipeThresholdPx / 2 && rightAction != null -> rightAction.color
            animatedOffset < -swipeThresholdPx / 2 && leftAction != null -> leftAction.color
            else -> MaterialTheme.colorScheme.surfaceVariant
        },
        label = "backgroundColor"
    )

    // Icon scale animation
    val iconScale by animateFloatAsState(
        targetValue = if (revealProgress > 0.5f) 1.2f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "iconScale"
    )

    val shape = RoundedCornerShape(cornerRadius)

    Box(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
    ) {
        // Background action layer
        Box(
            modifier = Modifier
                .matchParentSize()
                .background(backgroundColor, shape)
        ) {
            // Left action (revealed when swiping right)
            if (rightAction != null && animatedOffset > 0) {
                Row(
                    modifier = Modifier
                        .fillMaxHeight()
                        .padding(start = TensorDesignTokens.Spacing.lg)
                        .align(Alignment.CenterStart),
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = rightAction.icon,
                        contentDescription = rightAction.label,
                        tint = Color.White,
                        modifier = Modifier
                            .size(TensorDesignTokens.Size.iconLg)
                            .scale(iconScale)
                    )
                    if (revealProgress > 0.5f) {
                        Text(
                            text = rightAction.label,
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = Color.White
                        )
                    }
                }
            }

            // Right action (revealed when swiping left)
            if (leftAction != null && animatedOffset < 0) {
                Row(
                    modifier = Modifier
                        .fillMaxHeight()
                        .padding(end = TensorDesignTokens.Spacing.lg)
                        .align(Alignment.CenterEnd),
                    horizontalArrangement = Arrangement.spacedBy(TensorDesignTokens.Spacing.sm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (revealProgress > 0.5f) {
                        Text(
                            text = leftAction.label,
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = Color.White
                        )
                    }
                    Icon(
                        imageVector = leftAction.icon,
                        contentDescription = leftAction.label,
                        tint = Color.White,
                        modifier = Modifier
                            .size(TensorDesignTokens.Size.iconLg)
                            .scale(iconScale)
                    )
                }
            }
        }

        // Foreground content
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .offset { IntOffset(animatedOffset.roundToInt(), 0) }
                .pointerInput(Unit) {
                    detectHorizontalDragGestures(
                        onDragStart = {
                            hasTriggeredHaptic = false
                        },
                        onDragEnd = {
                            when {
                                offsetX > swipeThresholdPx && rightAction != null -> {
                                    rightAction.onAction()
                                    if (enableHaptics) {
                                        HapticUtils.mediumImpact(view)
                                    }
                                }
                                offsetX < -swipeThresholdPx && leftAction != null -> {
                                    leftAction.onAction()
                                    if (enableHaptics) {
                                        HapticUtils.mediumImpact(view)
                                    }
                                }
                            }
                            offsetX = 0f
                            isSwipedLeft = false
                            isSwipedRight = false
                        },
                        onDragCancel = {
                            offsetX = 0f
                            isSwipedLeft = false
                            isSwipedRight = false
                        },
                        onHorizontalDrag = { _, dragAmount ->
                            val newOffset = offsetX + dragAmount

                            // Limit swipe based on available actions
                            offsetX = when {
                                rightAction == null && newOffset > 0 -> 0f
                                leftAction == null && newOffset < 0 -> 0f
                                else -> newOffset.coerceIn(-maxSwipePx, maxSwipePx)
                            }

                            // Haptic feedback at threshold
                            if (enableHaptics && !hasTriggeredHaptic) {
                                if (abs(offsetX) > swipeThresholdPx) {
                                    HapticUtils.lightTap(view)
                                    hasTriggeredHaptic = true
                                }
                            }
                        }
                    )
                },
            shape = shape,
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = TensorDesignTokens.CardElevation.Secondary
        ) {
            Box { content() }
        }
    }
}

/**
 * Stock Holding Swipeable Card with Buy/Sell actions
 */
@Composable
fun HoldingSwipeableCard(
    modifier: Modifier = Modifier,
    onBuy: () -> Unit,
    onSell: () -> Unit,
    enableHaptics: Boolean = true,
    content: @Composable BoxScope.() -> Unit
) {
    SwipeableCard(
        modifier = modifier,
        leftAction = SwipeAction(
            icon = Icons.Default.Remove,
            label = "Sell",
            color = TensorGradients.RiskHigh,
            onAction = onSell
        ),
        rightAction = SwipeAction(
            icon = Icons.Default.Add,
            label = "Buy",
            color = TensorGradients.RiskLow,
            onAction = onBuy
        ),
        enableHaptics = enableHaptics,
        content = content
    )
}

/**
 * Deletable Swipeable Card
 */
@Composable
fun DeletableCard(
    modifier: Modifier = Modifier,
    onDelete: () -> Unit,
    confirmDelete: Boolean = true,
    enableHaptics: Boolean = true,
    content: @Composable BoxScope.() -> Unit
) {
    var showConfirm by remember { mutableStateOf(false) }

    SwipeableCard(
        modifier = modifier,
        leftAction = SwipeAction(
            icon = Icons.Default.Delete,
            label = if (confirmDelete && !showConfirm) "Swipe to delete" else "Delete",
            color = TensorGradients.RiskHigh,
            onAction = {
                if (confirmDelete && !showConfirm) {
                    showConfirm = true
                } else {
                    onDelete()
                    showConfirm = false
                }
            }
        ),
        enableHaptics = enableHaptics,
        content = content
    )
}

/**
 * Cart Action Swipeable Card
 */
@Composable
fun CartSwipeableCard(
    modifier: Modifier = Modifier,
    onAddToCart: () -> Unit,
    onRemove: () -> Unit,
    enableHaptics: Boolean = true,
    content: @Composable BoxScope.() -> Unit
) {
    SwipeableCard(
        modifier = modifier,
        leftAction = SwipeAction(
            icon = Icons.Default.Delete,
            label = "Remove",
            color = TensorGradients.RiskHigh,
            onAction = onRemove
        ),
        rightAction = SwipeAction(
            icon = Icons.Default.ShoppingCart,
            label = "Add",
            color = TensorGradients.RiskLow,
            onAction = onAddToCart
        ),
        enableHaptics = enableHaptics,
        content = content
    )
}

/**
 * Expandable Swipeable Card that reveals more actions
 */
@Composable
fun ExpandableSwipeCard(
    modifier: Modifier = Modifier,
    actions: List<SwipeAction>,
    enableHaptics: Boolean = true,
    content: @Composable BoxScope.() -> Unit
) {
    val view = LocalView.current
    val density = LocalDensity.current
    val actionWidth = with(density) { 80.dp.toPx() }
    val maxSwipePx = actionWidth * actions.size

    var offsetX by remember { mutableFloatStateOf(0f) }

    val animatedOffset by animateFloatAsState(
        targetValue = offsetX,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.smooth,
            stiffness = TensorDesignTokens.Spring.medium
        ),
        label = "swipeOffset"
    )

    val shape = RoundedCornerShape(TensorDesignTokens.Radius.lg)

    Box(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
    ) {
        // Actions row
        Row(
            modifier = Modifier
                .fillMaxHeight()
                .align(Alignment.CenterEnd),
            horizontalArrangement = Arrangement.End
        ) {
            actions.forEach { action ->
                Box(
                    modifier = Modifier
                        .width(80.dp)
                        .fillMaxHeight()
                        .background(action.color),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center
                    ) {
                        Icon(
                            imageVector = action.icon,
                            contentDescription = action.label,
                            tint = Color.White,
                            modifier = Modifier.size(TensorDesignTokens.Size.iconMd)
                        )
                        Spacer(modifier = Modifier.height(TensorDesignTokens.Spacing.xxs))
                        Text(
                            text = action.label,
                            style = MaterialTheme.typography.labelSmall,
                            color = Color.White
                        )
                    }
                }
            }
        }

        // Foreground content
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .offset { IntOffset(animatedOffset.roundToInt(), 0) }
                .pointerInput(Unit) {
                    detectHorizontalDragGestures(
                        onDragEnd = {
                            // Snap to positions
                            offsetX = when {
                                offsetX < -maxSwipePx / 2 -> -maxSwipePx
                                offsetX < -actionWidth / 2 -> -actionWidth
                                else -> 0f
                            }
                        },
                        onDragCancel = {
                            offsetX = 0f
                        },
                        onHorizontalDrag = { _, dragAmount ->
                            offsetX = (offsetX + dragAmount).coerceIn(-maxSwipePx, 0f)
                        }
                    )
                },
            shape = shape,
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = TensorDesignTokens.CardElevation.Secondary
        ) {
            Box { content() }
        }
    }
}
