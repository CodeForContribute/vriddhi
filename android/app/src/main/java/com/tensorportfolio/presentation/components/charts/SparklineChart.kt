package com.tensorportfolio.presentation.components.charts

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.theme.TensorGradients
import java.math.BigDecimal

data class SparklinePoint(
    val value: BigDecimal,
    val label: String? = null
)

@Composable
fun SparklineChart(
    data: List<SparklinePoint>,
    modifier: Modifier = Modifier,
    height: Dp = 60.dp,
    lineColor: Color = MaterialTheme.colorScheme.primary,
    fillGradient: Boolean = true,
    strokeWidth: Float = 2f,
    animate: Boolean = true
) {
    if (data.isEmpty()) return

    val animatedProgress = remember { Animatable(0f) }

    LaunchedEffect(data) {
        if (animate) {
            animatedProgress.snapTo(0f)
            animatedProgress.animateTo(
                targetValue = 1f,
                animationSpec = tween(800, easing = FastOutSlowInEasing)
            )
        } else {
            animatedProgress.snapTo(1f)
        }
    }

    val minValue = data.minOf { it.value }
    val maxValue = data.maxOf { it.value }
    val range = (maxValue - minValue).toFloat().coerceAtLeast(0.01f)

    Canvas(
        modifier = modifier
            .fillMaxWidth()
            .height(height)
    ) {
        val canvasWidth = size.width
        val canvasHeight = size.height
        val spacing = canvasWidth / (data.size - 1).coerceAtLeast(1)

        val path = Path()
        val fillPath = Path()

        data.forEachIndexed { index, point ->
            val x = index * spacing
            val normalizedY = ((point.value - minValue).toFloat() / range)
            val y = canvasHeight - (normalizedY * canvasHeight * 0.8f) - (canvasHeight * 0.1f)

            val animatedX = x * animatedProgress.value

            if (index == 0) {
                path.moveTo(animatedX, y)
                fillPath.moveTo(animatedX, canvasHeight)
                fillPath.lineTo(animatedX, y)
            } else {
                val prevX = (index - 1) * spacing * animatedProgress.value
                val prevPoint = data[index - 1]
                val prevNormalizedY = ((prevPoint.value - minValue).toFloat() / range)
                val prevY = canvasHeight - (prevNormalizedY * canvasHeight * 0.8f) - (canvasHeight * 0.1f)

                // Create smooth curve
                val controlX1 = prevX + (animatedX - prevX) / 2
                val controlX2 = prevX + (animatedX - prevX) / 2

                path.cubicTo(controlX1, prevY, controlX2, y, animatedX, y)
                fillPath.cubicTo(controlX1, prevY, controlX2, y, animatedX, y)
            }
        }

        fillPath.lineTo((data.size - 1) * spacing * animatedProgress.value, canvasHeight)
        fillPath.close()

        if (fillGradient) {
            drawPath(
                path = fillPath,
                brush = Brush.verticalGradient(
                    colors = listOf(
                        lineColor.copy(alpha = 0.3f),
                        lineColor.copy(alpha = 0.05f)
                    )
                )
            )
        }

        drawPath(
            path = path,
            color = lineColor,
            style = Stroke(
                width = strokeWidth,
                cap = StrokeCap.Round,
                join = StrokeJoin.Round
            )
        )
    }
}

@Composable
fun InteractiveSparklineChart(
    data: List<SparklinePoint>,
    modifier: Modifier = Modifier,
    height: Dp = 120.dp,
    positiveColor: Color = Color(0xFF22C55E),
    negativeColor: Color = Color(0xFFEF4444),
    onPointSelected: (SparklinePoint?) -> Unit = {}
) {
    if (data.isEmpty()) return

    var selectedIndex by remember { mutableIntStateOf(-1) }
    val firstValue = data.first().value
    val lastValue = data.last().value
    val isPositive = lastValue >= firstValue
    val lineColor = if (isPositive) positiveColor else negativeColor

    val animatedProgress = remember { Animatable(0f) }

    LaunchedEffect(data) {
        animatedProgress.snapTo(0f)
        animatedProgress.animateTo(
            targetValue = 1f,
            animationSpec = tween(800, easing = FastOutSlowInEasing)
        )
    }

    val minValue = data.minOf { it.value }
    val maxValue = data.maxOf { it.value }
    val range = (maxValue - minValue).toFloat().coerceAtLeast(0.01f)

    Canvas(
        modifier = modifier
            .fillMaxWidth()
            .height(height)
            .pointerInput(data) {
                detectHorizontalDragGestures(
                    onDragEnd = {
                        selectedIndex = -1
                        onPointSelected(null)
                    },
                    onDragCancel = {
                        selectedIndex = -1
                        onPointSelected(null)
                    }
                ) { change, _ ->
                    val spacing = size.width.toFloat() / (data.size - 1).coerceAtLeast(1)
                    val index = (change.position.x / spacing).toInt().coerceIn(0, data.size - 1)
                    if (index != selectedIndex) {
                        selectedIndex = index
                        onPointSelected(data[index])
                    }
                }
            }
            .pointerInput(data) {
                detectTapGestures { offset ->
                    val spacing = size.width.toFloat() / (data.size - 1).coerceAtLeast(1)
                    val index = (offset.x / spacing).toInt().coerceIn(0, data.size - 1)
                    selectedIndex = if (selectedIndex == index) -1 else index
                    onPointSelected(if (selectedIndex >= 0) data[selectedIndex] else null)
                }
            }
    ) {
        val canvasWidth = size.width
        val canvasHeight = size.height
        val spacing = canvasWidth / (data.size - 1).coerceAtLeast(1)

        val path = Path()
        val fillPath = Path()
        val points = mutableListOf<Offset>()

        data.forEachIndexed { index, point ->
            val x = index * spacing
            val normalizedY = ((point.value - minValue).toFloat() / range)
            val y = canvasHeight - (normalizedY * canvasHeight * 0.8f) - (canvasHeight * 0.1f)

            points.add(Offset(x, y))

            if (index == 0) {
                path.moveTo(x, y)
                fillPath.moveTo(x, canvasHeight)
                fillPath.lineTo(x, y)
            } else {
                val prevX = (index - 1) * spacing
                val prevY = points[index - 1].y

                val controlX1 = prevX + (x - prevX) / 2
                val controlX2 = prevX + (x - prevX) / 2

                path.cubicTo(controlX1, prevY, controlX2, y, x, y)
                fillPath.cubicTo(controlX1, prevY, controlX2, y, x, y)
            }
        }

        fillPath.lineTo((data.size - 1) * spacing, canvasHeight)
        fillPath.close()

        drawPath(
            path = fillPath,
            brush = Brush.verticalGradient(
                colors = listOf(
                    lineColor.copy(alpha = 0.25f * animatedProgress.value),
                    lineColor.copy(alpha = 0.02f)
                )
            )
        )

        drawPath(
            path = path,
            color = lineColor,
            style = Stroke(
                width = 2.5f,
                cap = StrokeCap.Round,
                join = StrokeJoin.Round,
                pathEffect = PathEffect.cornerPathEffect(10f)
            ),
            alpha = animatedProgress.value
        )

        // Draw selected point indicator
        if (selectedIndex >= 0 && selectedIndex < points.size) {
            val selectedPoint = points[selectedIndex]

            // Vertical line
            drawLine(
                color = lineColor.copy(alpha = 0.5f),
                start = Offset(selectedPoint.x, 0f),
                end = Offset(selectedPoint.x, canvasHeight),
                strokeWidth = 1f,
                pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 4f))
            )

            // Outer circle
            drawCircle(
                color = lineColor.copy(alpha = 0.3f),
                radius = 16f,
                center = selectedPoint
            )

            // Inner circle
            drawCircle(
                color = lineColor,
                radius = 6f,
                center = selectedPoint
            )

            // White center
            drawCircle(
                color = Color.White,
                radius = 3f,
                center = selectedPoint
            )
        }
    }
}

@Composable
fun MiniSparkline(
    values: List<BigDecimal>,
    modifier: Modifier = Modifier,
    positiveColor: Color = Color(0xFF22C55E),
    negativeColor: Color = Color(0xFFEF4444)
) {
    if (values.isEmpty()) return

    val isPositive = values.last() >= values.first()
    val lineColor = if (isPositive) positiveColor else negativeColor

    val data = values.map { SparklinePoint(it) }

    SparklineChart(
        data = data,
        modifier = modifier,
        lineColor = lineColor,
        fillGradient = false,
        strokeWidth = 1.5f,
        animate = false
    )
}
