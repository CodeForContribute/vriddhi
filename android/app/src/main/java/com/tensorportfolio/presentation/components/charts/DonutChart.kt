package com.tensorportfolio.presentation.components.charts

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.theme.TensorGradients
import java.math.BigDecimal
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin

data class DonutChartData(
    val label: String,
    val value: BigDecimal,
    val color: Color
)

@Composable
fun InteractiveDonutChart(
    data: List<DonutChartData>,
    modifier: Modifier = Modifier,
    size: Dp = 200.dp,
    strokeWidth: Dp = 32.dp,
    animationDuration: Int = 1000,
    onSectorTap: (DonutChartData?) -> Unit = {},
    centerContent: @Composable () -> Unit = {}
) {
    if (data.isEmpty()) {
        EmptyDonutChart(modifier = modifier, size = size, strokeWidth = strokeWidth)
        return
    }

    val total = data.sumOf { it.value }
    val animatedProgress = remember { Animatable(0f) }
    var selectedIndex by remember { mutableIntStateOf(-1) }

    LaunchedEffect(data) {
        animatedProgress.snapTo(0f)
        animatedProgress.animateTo(
            targetValue = 1f,
            animationSpec = tween(animationDuration, easing = FastOutSlowInEasing)
        )
    }

    Box(
        modifier = modifier.size(size),
        contentAlignment = Alignment.Center
    ) {
        Canvas(
            modifier = Modifier
                .size(size)
                .pointerInput(data) {
                    detectTapGestures { offset ->
                        val center = Offset(size.toPx() / 2, size.toPx() / 2)
                        val angle = Math.toDegrees(
                            atan2(
                                (offset.y - center.y).toDouble(),
                                (offset.x - center.x).toDouble()
                            )
                        ).toFloat()

                        val normalizedAngle = if (angle < -90) angle + 450 else angle + 90

                        var currentAngle = 0f
                        var tappedIndex = -1

                        data.forEachIndexed { index, item ->
                            val sweepAngle = (item.value.toFloat() / total.toFloat()) * 360f
                            if (normalizedAngle >= currentAngle && normalizedAngle < currentAngle + sweepAngle) {
                                tappedIndex = index
                            }
                            currentAngle += sweepAngle
                        }

                        selectedIndex = if (selectedIndex == tappedIndex) -1 else tappedIndex
                        onSectorTap(if (selectedIndex >= 0) data[selectedIndex] else null)
                    }
                }
        ) {
            val canvasSize = size.toPx()
            val stroke = strokeWidth.toPx()
            val radius = (canvasSize - stroke) / 2
            val center = Offset(canvasSize / 2, canvasSize / 2)

            var startAngle = -90f

            data.forEachIndexed { index, item ->
                val sweepAngle = (item.value.toFloat() / total.toFloat()) * 360f * animatedProgress.value
                val isSelected = index == selectedIndex
                val actualStroke = if (isSelected) stroke * 1.15f else stroke

                drawArc(
                    color = if (isSelected) item.color else item.color.copy(alpha = 0.85f),
                    startAngle = startAngle,
                    sweepAngle = sweepAngle,
                    useCenter = false,
                    topLeft = Offset(
                        (canvasSize - radius * 2 - actualStroke) / 2 + if (isSelected) -4f else 0f,
                        (canvasSize - radius * 2 - actualStroke) / 2 + if (isSelected) -4f else 0f
                    ),
                    size = Size(
                        radius * 2 + actualStroke + if (isSelected) 8f else 0f,
                        radius * 2 + actualStroke + if (isSelected) 8f else 0f
                    ),
                    style = Stroke(
                        width = actualStroke,
                        cap = StrokeCap.Round
                    )
                )

                startAngle += (item.value.toFloat() / total.toFloat()) * 360f
            }
        }

        centerContent()
    }
}

@Composable
private fun EmptyDonutChart(
    modifier: Modifier = Modifier,
    size: Dp = 200.dp,
    strokeWidth: Dp = 32.dp
) {
    Box(
        modifier = modifier.size(size),
        contentAlignment = Alignment.Center
    ) {
        Canvas(modifier = Modifier.size(size)) {
            val canvasSize = size.toPx()
            val stroke = strokeWidth.toPx()
            val radius = (canvasSize - stroke) / 2

            drawArc(
                color = Color.Gray.copy(alpha = 0.2f),
                startAngle = 0f,
                sweepAngle = 360f,
                useCenter = false,
                topLeft = Offset((canvasSize - radius * 2 - stroke) / 2, (canvasSize - radius * 2 - stroke) / 2),
                size = Size(radius * 2 + stroke, radius * 2 + stroke),
                style = Stroke(width = stroke, cap = StrokeCap.Round)
            )
        }

        Text(
            text = "No data",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
fun DonutChartLegend(
    data: List<DonutChartData>,
    modifier: Modifier = Modifier,
    selectedIndex: Int = -1,
    onItemClick: (Int) -> Unit = {}
) {
    val total = data.sumOf { it.value }

    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        data.forEachIndexed { index, item ->
            val percentage = if (total > BigDecimal.ZERO) {
                (item.value.toFloat() / total.toFloat() * 100).toInt()
            } else 0

            DonutChartLegendItem(
                label = item.label,
                value = item.value,
                percentage = percentage,
                color = item.color,
                isSelected = index == selectedIndex,
                onClick = { onItemClick(index) }
            )
        }
    }
}

@Composable
private fun DonutChartLegendItem(
    label: String,
    value: BigDecimal,
    percentage: Int,
    color: Color,
    isSelected: Boolean,
    onClick: () -> Unit
) {
    val alpha by animateFloatAsState(
        targetValue = if (isSelected) 1f else 0.7f,
        label = "alpha"
    )

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(12.dp)
                    .padding(2.dp)
            ) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    drawCircle(color = color.copy(alpha = alpha))
                }
            }
            Text(
                text = label,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                color = MaterialTheme.colorScheme.onSurface.copy(alpha = alpha)
            )
        }
        Text(
            text = "$percentage%",
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.SemiBold,
            color = color.copy(alpha = alpha)
        )
    }
}
