package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import java.math.BigDecimal
import java.text.NumberFormat
import java.util.*

@Composable
fun AnimatedCounter(
    targetValue: Long,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    prefix: String = "",
    suffix: String = "",
    duration: Int = 1000
) {
    var oldValue by remember { mutableLongStateOf(0L) }
    val animatedValue by animateIntAsState(
        targetValue = targetValue.toInt(),
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "counter"
    )

    LaunchedEffect(targetValue) {
        oldValue = targetValue
    }

    Text(
        text = "$prefix${NumberFormat.getNumberInstance(Locale("en", "IN")).format(animatedValue)}$suffix",
        modifier = modifier,
        style = style,
        color = color,
        fontWeight = fontWeight
    )
}

/**
 * AnimatedCounter overload that accepts Double values
 * Uses 'value' parameter name for convenience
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
    duration: Int = 1000
) {
    AnimatedCounter(
        targetValue = value.toLong(),
        modifier = modifier,
        style = style,
        color = color,
        fontWeight = fontWeight,
        prefix = prefix,
        suffix = suffix,
        duration = duration
    )
}

@Composable
fun AnimatedCurrency(
    amount: BigDecimal,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified,
    fontWeight: FontWeight? = null,
    showSign: Boolean = false,
    compact: Boolean = false,
    duration: Int = 1000
) {
    val targetValue = amount.toLong()
    val animatedValue by animateLongAsState(
        targetValue = targetValue,
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "currency"
    )

    val formattedValue = formatCurrency(BigDecimal(animatedValue), showSign, compact)

    Text(
        text = formattedValue,
        modifier = modifier,
        style = style,
        color = color,
        fontWeight = fontWeight
    )
}

@Composable
fun AnimatedPercentage(
    percentage: BigDecimal,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    positiveColor: Color = Color(0xFF22C55E),
    negativeColor: Color = Color(0xFFEF4444),
    fontWeight: FontWeight? = null,
    showSign: Boolean = true,
    duration: Int = 800
) {
    val targetValue = (percentage.toDouble() * 100).toInt()
    val animatedValue by animateIntAsState(
        targetValue = targetValue,
        animationSpec = tween(
            durationMillis = duration,
            easing = FastOutSlowInEasing
        ),
        label = "percentage"
    )

    val actualPercentage = animatedValue / 100.0
    val sign = when {
        !showSign -> ""
        actualPercentage > 0 -> "+"
        else -> ""
    }

    Text(
        text = "$sign${String.format("%.2f", actualPercentage)}%",
        modifier = modifier,
        style = style,
        color = if (percentage >= BigDecimal.ZERO) positiveColor else negativeColor,
        fontWeight = fontWeight
    )
}

@OptIn(ExperimentalAnimationApi::class)
@Composable
fun RollingCounter(
    count: Int,
    modifier: Modifier = Modifier,
    style: TextStyle = LocalTextStyle.current,
    color: Color = Color.Unspecified
) {
    Row(modifier = modifier) {
        count.toString().forEach { digit ->
            AnimatedContent(
                targetState = digit,
                transitionSpec = {
                    slideInVertically { -it } + fadeIn() togetherWith
                    slideOutVertically { it } + fadeOut()
                },
                label = "digit"
            ) { char ->
                Text(
                    text = char.toString(),
                    style = style,
                    color = color
                )
            }
        }
    }
}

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

private val LongToVector: TwoWayConverter<Long, AnimationVector1D> =
    TwoWayConverter(
        convertToVector = { AnimationVector1D(it.toFloat()) },
        convertFromVector = { it.value.toLong() }
    )

@Composable
private fun animateLongAsState(
    targetValue: Long,
    animationSpec: AnimationSpec<Long> = spring(),
    label: String = "longAnimation"
): State<Long> {
    val animatable = remember { Animatable(targetValue, LongToVector) }

    LaunchedEffect(targetValue) {
        animatable.animateTo(targetValue, animationSpec)
    }

    return animatable.asState()
}
