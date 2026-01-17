package com.tensorportfolio.core.utils

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.IntOffset

object TensorAnimations {
    // Duration constants (in milliseconds)
    const val INSTANT = 0
    const val FAST = 150
    const val NORMAL = 300
    const val SLOW = 500
    const val VERY_SLOW = 800

    // Spring specifications
    val SpringFast = spring<Float>(
        dampingRatio = Spring.DampingRatioMediumBouncy,
        stiffness = Spring.StiffnessHigh
    )

    val SpringNormal = spring<Float>(
        dampingRatio = Spring.DampingRatioMediumBouncy,
        stiffness = Spring.StiffnessMedium
    )

    val SpringGentle = spring<Float>(
        dampingRatio = Spring.DampingRatioLowBouncy,
        stiffness = Spring.StiffnessLow
    )

    // Easing functions
    val EaseInOut = FastOutSlowInEasing
    val EaseOut = LinearOutSlowInEasing
    val EaseIn = FastOutLinearInEasing
    val EaseOutBack = CubicBezierEasing(0.34f, 1.56f, 0.64f, 1f)

    // Tween specifications
    fun <T> tweenFast() = tween<T>(FAST, easing = EaseOut)
    fun <T> tweenNormal() = tween<T>(NORMAL, easing = EaseInOut)
    fun <T> tweenSlow() = tween<T>(SLOW, easing = EaseInOut)

    // Shimmer animation specification
    val ShimmerSpec = infiniteRepeatable<Float>(
        animation = tween(1200, easing = LinearEasing),
        repeatMode = RepeatMode.Restart
    )

    // Pulse animation specification
    val PulseSpec = infiniteRepeatable<Float>(
        animation = tween(1000, easing = EaseInOut),
        repeatMode = RepeatMode.Reverse
    )

    // Rotation animation specification
    val RotateSpec = infiniteRepeatable<Float>(
        animation = tween(2000, easing = LinearEasing),
        repeatMode = RepeatMode.Restart
    )
}

// Enter/Exit transition helpers
@OptIn(ExperimentalAnimationApi::class)
object TensorTransitions {
    val fadeIn = fadeIn(animationSpec = tween(TensorAnimations.NORMAL))
    val fadeOut = fadeOut(animationSpec = tween(TensorAnimations.NORMAL))

    val slideInFromRight = slideInHorizontally(
        initialOffsetX = { it },
        animationSpec = tween(TensorAnimations.NORMAL)
    )
    val slideOutToLeft = slideOutHorizontally(
        targetOffsetX = { -it },
        animationSpec = tween(TensorAnimations.NORMAL)
    )

    val slideInFromBottom = slideInVertically(
        initialOffsetY = { it },
        animationSpec = tween(TensorAnimations.NORMAL)
    )
    val slideOutToBottom = slideOutVertically(
        targetOffsetY = { it },
        animationSpec = tween(TensorAnimations.NORMAL)
    )

    val scaleIn = scaleIn(
        initialScale = 0.8f,
        animationSpec = tween(TensorAnimations.NORMAL)
    )
    val scaleOut = scaleOut(
        targetScale = 0.8f,
        animationSpec = tween(TensorAnimations.NORMAL)
    )

    // Combined transitions
    val enterDefault = fadeIn + slideInFromRight
    val exitDefault = fadeOut + slideOutToLeft

    val enterBottom = fadeIn + slideInFromBottom
    val exitBottom = fadeOut + slideOutToBottom

    val enterScale = fadeIn + scaleIn
    val exitScale = fadeOut + scaleOut
}
