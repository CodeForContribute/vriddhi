package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.*

/**
 * Enhanced Animated Counter with rolling digit effect and color transitions
 */
@Composable
fun AnimatedCounter(
    targetValue: Long,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    prefix: String = "",
    suffix: String = "",
    duration: Int = TensorDesignTokens.Motion.counterAnimation,
    enableScalePop: Boolean = true,
    enableColorTransition: Boolean = false
) {
    var previousValue by remember { mutableLongStateOf(targetValue) }
    var showScalePop by remember { mutableStateOf(false) }

    val animatedValue by animateIntAsState(
        targetValue = targetValue.toInt(),
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "counter",
        finishedListener = {
            if (enableScalePop && previousValue != targetValue) {
                showScalePop = true
            }
            previousValue = targetValue
        }
    )

    // Scale pop animation
    val scale by animateFloatAsState(
        targetValue = if (showScalePop) 1.15f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scalePop",
        finishedListener = { showScalePop = false }
    )

    // Color transition based on value change
    val animatedColor by animateColorAsState(
        targetValue = when {
            !enableColorTransition -> color
            targetValue > previousValue -> TensorGradients.RiskLow
            targetValue < previousValue -> TensorGradients.RiskHigh
            else -> color
        },
        animationSpec = tween(duration / 2),
        label = "colorTransition"
    )

    Text(
        text = "$prefix${NumberFormat.getNumberInstance(Locale("en", "IN")).format(animatedValue)}$suffix",
        modifier = modifier.scale(if (enableScalePop) scale else 1f),
        style = style,
        color = if (enableColorTransition) animatedColor else color,
        fontWeight = fontWeight
    )
}

/**
 * AnimatedCounter overload that accepts Double values
 */
@Composable
fun AnimatedCounter(
    value: Double,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    prefix: String = "",
    suffix: String = "",
    duration: Int = TensorDesignTokens.Motion.counterAnimation,
    enableScalePop: Boolean = true
) {
    AnimatedCounter(
        targetValue = value.toLong(),
        modifier = modifier,
        style = style,
        color = color,
        fontWeight = fontWeight,
        prefix = prefix,
        suffix = suffix,
        duration = duration,
        enableScalePop = enableScalePop
    )
}

/**
 * Enhanced Animated Currency with rolling digits and color-coded P&L
 */
@Composable
fun AnimatedCurrency(
    amount: BigDecimal,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    showSign: Boolean = false,
    compact: Boolean = false,
    duration: Int = TensorDesignTokens.Motion.counterAnimation,
    enableScalePop: Boolean = true,
    colorByPnL: Boolean = false
) {
    val targetValue = amount.toLong()
    var previousValue by remember { mutableLongStateOf(targetValue) }
    var showPop by remember { mutableStateOf(false) }

    val animatedValue by animateLongAsState(
        targetValue = targetValue,
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "currency",
        finishedListener = {
            if (enableScalePop && previousValue != targetValue) {
                showPop = true
            }
            previousValue = targetValue
        }
    )

    val scale by animateFloatAsState(
        targetValue = if (showPop) 1.1f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scalePop",
        finishedListener = { showPop = false }
    )

    val displayColor = when {
        colorByPnL && amount > BigDecimal.ZERO -> TensorGradients.RiskLow
        colorByPnL && amount < BigDecimal.ZERO -> TensorGradients.RiskHigh
        else -> color
    }

    val formattedValue = formatCurrency(BigDecimal(animatedValue), showSign, compact)

    Text(
        text = formattedValue,
        modifier = modifier.scale(if (enableScalePop) scale else 1f),
        style = style,
        color = displayColor,
        fontWeight = fontWeight
    )
}

/**
 * Animated Percentage with color-coded P&L and rolling digits
 */
@Composable
fun AnimatedPercentage(
    percentage: BigDecimal,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    positiveColor: Color = TensorGradients.RiskLow,
    negativeColor: Color = TensorGradients.RiskHigh,
    neutralColor: Color = MaterialTheme.colorScheme.onSurface,
    fontWeight: FontWeight? = null,
    showSign: Boolean = true,
    duration: Int = TensorDesignTokens.Motion.counterAnimation,
    enableScalePop: Boolean = true
) {
    val targetValue = (percentage.toDouble() * 100).toInt()
    var previousValue by remember { mutableIntStateOf(targetValue) }
    var showPop by remember { mutableStateOf(false) }

    val animatedValue by animateIntAsState(
        targetValue = targetValue,
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "percentage",
        finishedListener = {
            if (enableScalePop && previousValue != targetValue) {
                showPop = true
            }
            previousValue = targetValue
        }
    )

    val scale by animateFloatAsState(
        targetValue = if (showPop) 1.1f else 1f,
        animationSpec = spring(
            dampingRatio = TensorDesignTokens.Spring.bouncy,
            stiffness = TensorDesignTokens.Spring.high
        ),
        label = "scalePop",
        finishedListener = { showPop = false }
    )

    val actualPercentage = animatedValue / 100.0
    val sign = when {
        !showSign -> ""
        actualPercentage > 0 -> "+"
        else -> ""
    }

    val displayColor = when {
        percentage > BigDecimal.ZERO -> positiveColor
        percentage < BigDecimal.ZERO -> negativeColor
        else -> neutralColor
    }

    Text(
        text = "$sign${String.format("%.2f", actualPercentage)}%",
        modifier = modifier.scale(if (enableScalePop) scale else 1f),
        style = style,
        color = displayColor,
        fontWeight = fontWeight
    )
}

/**
 * Rolling Counter with odometer-style digit animation
 */
@OptIn(ExperimentalAnimationApi::class)
@Composable
fun RollingCounter(
    count: Int,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    prefix: String = "",
    suffix: String = ""
) {
    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        if (prefix.isNotEmpty()) {
            Text(
                text = prefix,
                style = style,
                color = color,
                fontWeight = fontWeight
            )
        }

        count.toString().forEach { digit ->
            AnimatedContent(
                targetState = digit,
                transitionSpec = {
                    (slideInVertically { -it } + fadeIn()) togetherWith
                    (slideOutVertically { it } + fadeOut())
                },
                label = "digit"
            ) { char ->
                Text(
                    text = char.toString(),
                    style = style,
                    color = color,
                    fontWeight = fontWeight
                )
            }
        }

        if (suffix.isNotEmpty()) {
            Text(
                text = suffix,
                style = style,
                color = color,
                fontWeight = fontWeight
            )
        }
    }
}

/**
 * Rolling Currency Counter with formatted output
 */
@OptIn(ExperimentalAnimationApi::class)
@Composable
fun RollingCurrency(
    amount: BigDecimal,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    compact: Boolean = false
) {
    val formattedValue = remember(amount) {
        formatCurrency(amount, showSign = false, compact = compact)
    }

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        formattedValue.forEach { char ->
            if (char.isDigit()) {
                AnimatedContent(
                    targetState = char,
                    transitionSpec = {
                        (slideInVertically { -it } + fadeIn()) togetherWith
                        (slideOutVertically { it } + fadeOut())
                    },
                    label = "digit"
                ) { c ->
                    Text(
                        text = c.toString(),
                        style = style,
                        color = color,
                        fontWeight = fontWeight
                    )
                }
            } else {
                Text(
                    text = char.toString(),
                    style = style,
                    color = color,
                    fontWeight = fontWeight
                )
            }
        }
    }
}

/**
 * Countdown Timer with animated digits
 */
@OptIn(ExperimentalAnimationApi::class)
@Composable
fun CountdownTimer(
    seconds: Int,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    warningThreshold: Int = 30,
    warningColor: Color = TensorGradients.RiskMedium,
    criticalThreshold: Int = 10,
    criticalColor: Color = TensorGradients.RiskHigh
) {
    val displayColor = when {
        seconds <= criticalThreshold -> criticalColor
        seconds <= warningThreshold -> warningColor
        else -> color
    }

    val minutes = seconds / 60
    val remainingSeconds = seconds % 60
    val formattedTime = String.format("%02d:%02d", minutes, remainingSeconds)

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        formattedTime.forEach { char ->
            if (char.isDigit()) {
                AnimatedContent(
                    targetState = char,
                    transitionSpec = {
                        (slideInVertically { -it } + fadeIn()) togetherWith
                        (slideOutVertically { it } + fadeOut())
                    },
                    label = "timerDigit"
                ) { c ->
                    Text(
                        text = c.toString(),
                        style = style,
                        color = displayColor
                    )
                }
            } else {
                Text(
                    text = char.toString(),
                    style = style,
                    color = displayColor
                )
            }
        }
    }
}

/**
 * Progress Counter (e.g., "3 of 10")
 */
@Composable
fun ProgressCounter(
    current: Int,
    total: Int,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    currentColor: Color = MaterialTheme.colorScheme.primary,
    totalColor: Color = MaterialTheme.colorScheme.onSurfaceVariant,
    fontWeight: FontWeight? = null
) {
    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        RollingCounter(
            count = current,
            style = style,
            color = currentColor,
            fontWeight = fontWeight
        )
        Text(
            text = " of ",
            style = style,
            color = totalColor
        )
        Text(
            text = total.toString(),
            style = style,
            color = totalColor,
            fontWeight = fontWeight
        )
    }
}

// Helper function to format currency
private fun formatCurrency(amount: BigDecimal, showSign: Boolean, compact: Boolean): String {
    val absAmount = amount.abs()
    val sign = when {
        !showSign -> ""
        amount > BigDecimal.ZERO -> "+"
        amount < BigDecimal.ZERO -> "-"
        else -> ""
    }

    val formatted = if (compact) {
        when {
            absAmount >= BigDecimal(10000000) -> "${absAmount.divide(BigDecimal(10000000)).setScale(1, java.math.RoundingMode.HALF_UP)}Cr"
            absAmount >= BigDecimal(100000) -> "${absAmount.divide(BigDecimal(100000)).setScale(1, java.math.RoundingMode.HALF_UP)}L"
            absAmount >= BigDecimal(1000) -> "${absAmount.divide(BigDecimal(1000)).setScale(1, java.math.RoundingMode.HALF_UP)}K"
            else -> NumberFormat.getNumberInstance(Locale("en", "IN")).format(absAmount)
        }
    } else {
        NumberFormat.getNumberInstance(Locale("en", "IN")).format(absAmount)
    }

    return "$sign\u20B9$formatted"
}

// Custom TwoWayConverter for Long animation
private val LongToVector: TwoWayConverter<Long, AnimationVector1D> =
    TwoWayConverter(
        convertToVector = { AnimationVector1D(it.toFloat()) },
        convertFromVector = { it.value.toLong() }
    )

@Composable
private fun animateLongAsState(
    targetValue: Long,
    animationSpec: AnimationSpec<Long> = spring(),
    label: String = "longAnimation",
    finishedListener: ((Long) -> Unit)? = null
): State<Long> {
    val animatable = remember { Animatable(targetValue, LongToVector) }

    LaunchedEffect(targetValue) {
        animatable.animateTo(targetValue, animationSpec)
        finishedListener?.invoke(targetValue)
    }

    return animatable.asState()
}
