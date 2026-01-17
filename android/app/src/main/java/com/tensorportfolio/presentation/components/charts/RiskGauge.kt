package com.tensorportfolio.presentation.components.charts

import androidx.compose.animation.core.*
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlin.math.cos
import kotlin.math.sin

@Composable
fun RiskGauge(
    value: Float,
    modifier: Modifier = Modifier,
    size: Dp = 200.dp,
    minValue: Float = 0f,
    maxValue: Float = 100f,
    lowThreshold: Float = 30f,
    mediumThreshold: Float = 60f,
    highThreshold: Float = 80f,
    lowColor: Color = Color(0xFF22C55E),
    mediumColor: Color = Color(0xFFF59E0B),
    highColor: Color = Color(0xFFF97316),
    criticalColor: Color = Color(0xFFEF4444),
    label: String = "Risk Score",
    animationDuration: Int = 1000
) {
    val clampedValue = value.coerceIn(minValue, maxValue)
    val animatedValue = remember { Animatable(minValue) }

    LaunchedEffect(clampedValue) {
        animatedValue.animateTo(
            targetValue = clampedValue,
            animationSpec = tween(animationDuration, easing = FastOutSlowInEasing)
        )
    }

    val progress = (animatedValue.value - minValue) / (maxValue - minValue)
    val currentColor = when {
        animatedValue.value < lowThreshold -> lowColor
        animatedValue.value < mediumThreshold -> mediumColor
        animatedValue.value < highThreshold -> highColor
        else -> criticalColor
    }

    val riskLevel = when {
        animatedValue.value < lowThreshold -> "Low"
        animatedValue.value < mediumThreshold -> "Medium"
        animatedValue.value < highThreshold -> "High"
        else -> "Critical"
    }

    Box(
        modifier = modifier.size(size),
        contentAlignment = Alignment.Center
    ) {
        Canvas(modifier = Modifier.size(size)) {
            val canvasWidth = size.toPx()
            val canvasHeight = size.toPx()
            val strokeWidth = canvasWidth * 0.08f
            val radius = (canvasWidth - strokeWidth) / 2 * 0.85f
            val center = Offset(canvasWidth / 2, canvasHeight * 0.55f)

            val startAngle = 150f
            val sweepAngle = 240f

            // Background arc segments
            val segmentAngle = sweepAngle / 4

            // Draw colored segments
            listOf(
                lowColor.copy(alpha = 0.2f),
                mediumColor.copy(alpha = 0.2f),
                highColor.copy(alpha = 0.2f),
                criticalColor.copy(alpha = 0.2f)
            ).forEachIndexed { index, color ->
                drawArc(
                    color = color,
                    startAngle = startAngle + (index * segmentAngle),
                    sweepAngle = segmentAngle,
                    useCenter = false,
                    topLeft = Offset(center.x - radius, center.y - radius),
                    size = Size(radius * 2, radius * 2),
                    style = Stroke(width = strokeWidth, cap = StrokeCap.Butt)
                )
            }

            // Progress arc
            val progressSweep = sweepAngle * progress
            drawArc(
                color = currentColor,
                startAngle = startAngle,
                sweepAngle = progressSweep,
                useCenter = false,
                topLeft = Offset(center.x - radius, center.y - radius),
                size = Size(radius * 2, radius * 2),
                style = Stroke(width = strokeWidth, cap = StrokeCap.Round)
            )

            // Draw tick marks
            for (i in 0..8) {
                val tickAngle = startAngle + (sweepAngle * i / 8)
                val angleRad = Math.toRadians(tickAngle.toDouble())
                val innerRadius = radius - strokeWidth / 2 - 8
                val outerRadius = radius - strokeWidth / 2 - 16

                val startPoint = Offset(
                    center.x + (innerRadius * cos(angleRad)).toFloat(),
                    center.y + (innerRadius * sin(angleRad)).toFloat()
                )
                val endPoint = Offset(
                    center.x + (outerRadius * cos(angleRad)).toFloat(),
                    center.y + (outerRadius * sin(angleRad)).toFloat()
                )

                drawLine(
                    color = Color.Gray.copy(alpha = 0.5f),
                    start = startPoint,
                    end = endPoint,
                    strokeWidth = 2f
                )
            }

            // Draw needle
            val needleAngle = startAngle + (sweepAngle * progress)
            val needleLength = radius * 0.65f
            val needleAngleRad = Math.toRadians(needleAngle.toDouble())

            val needleEnd = Offset(
                center.x + (needleLength * cos(needleAngleRad)).toFloat(),
                center.y + (needleLength * sin(needleAngleRad)).toFloat()
            )

            // Needle shadow
            drawLine(
                color = Color.Black.copy(alpha = 0.2f),
                start = Offset(center.x + 2, center.y + 2),
                end = Offset(needleEnd.x + 2, needleEnd.y + 2),
                strokeWidth = 4f,
                cap = StrokeCap.Round
            )

            // Needle
            drawLine(
                color = currentColor,
                start = center,
                end = needleEnd,
                strokeWidth = 4f,
                cap = StrokeCap.Round
            )

            // Center circle
            drawCircle(
                color = currentColor,
                radius = 12f,
                center = center
            )
            drawCircle(
                color = Color.White,
                radius = 6f,
                center = center
            )
        }

        Column(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = size / 10),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = animatedValue.value.toInt().toString(),
                style = MaterialTheme.typography.displaySmall,
                fontWeight = FontWeight.Bold,
                color = currentColor
            )
            Text(
                text = riskLevel,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Medium,
                color = currentColor
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun MiniRiskIndicator(
    value: Float,
    modifier: Modifier = Modifier,
    size: Dp = 48.dp,
    maxValue: Float = 100f
) {
    val progress = (value / maxValue).coerceIn(0f, 1f)
    val color = when {
        progress < 0.3f -> Color(0xFF22C55E)
        progress < 0.6f -> Color(0xFFF59E0B)
        progress < 0.8f -> Color(0xFFF97316)
        else -> Color(0xFFEF4444)
    }

    val animatedProgress = remember { Animatable(0f) }

    LaunchedEffect(progress) {
        animatedProgress.animateTo(
            targetValue = progress,
            animationSpec = tween(800, easing = FastOutSlowInEasing)
        )
    }

    Box(
        modifier = modifier.size(size),
        contentAlignment = Alignment.Center
    ) {
        Canvas(modifier = Modifier.size(size)) {
            val canvasSize = size.toPx()
            val strokeWidth = canvasSize * 0.12f
            val radius = (canvasSize - strokeWidth) / 2

            // Track
            drawArc(
                color = Color.Gray.copy(alpha = 0.2f),
                startAngle = 135f,
                sweepAngle = 270f,
                useCenter = false,
                topLeft = Offset(strokeWidth / 2, strokeWidth / 2),
                size = Size(radius * 2, radius * 2),
                style = Stroke(width = strokeWidth, cap = StrokeCap.Round)
            )

            // Progress
            drawArc(
                color = color,
                startAngle = 135f,
                sweepAngle = 270f * animatedProgress.value,
                useCenter = false,
                topLeft = Offset(strokeWidth / 2, strokeWidth / 2),
                size = Size(radius * 2, radius * 2),
                style = Stroke(width = strokeWidth, cap = StrokeCap.Round)
            )
        }

        Text(
            text = value.toInt().toString(),
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.Bold,
            color = color
        )
    }
}

@Composable
fun FactorExposureBar(
    factor: String,
    value: Float,
    modifier: Modifier = Modifier,
    maxValue: Float = 1f,
    positiveColor: Color = Color(0xFF22C55E),
    negativeColor: Color = Color(0xFFEF4444)
) {
    val isPositive = value >= 0
    val normalizedValue = (value.coerceIn(-maxValue, maxValue) / maxValue)
    val animatedValue = remember { Animatable(0f) }

    LaunchedEffect(normalizedValue) {
        animatedValue.animateTo(
            targetValue = normalizedValue,
            animationSpec = tween(600, easing = FastOutSlowInEasing)
        )
    }

    Row(
        modifier = modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = factor,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.width(80.dp)
        )

        Spacer(modifier = Modifier.width(12.dp))

        Box(
            modifier = Modifier
                .weight(1f)
                .height(12.dp)
        ) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val barHeight = size.height
                val barWidth = size.width
                val center = barWidth / 2

                // Background track
                drawRoundRect(
                    color = Color.Gray.copy(alpha = 0.15f),
                    size = Size(barWidth, barHeight),
                    cornerRadius = androidx.compose.ui.geometry.CornerRadius(6f, 6f)
                )

                // Center line
                drawLine(
                    color = Color.Gray.copy(alpha = 0.4f),
                    start = Offset(center, 0f),
                    end = Offset(center, barHeight),
                    strokeWidth = 1f
                )

                // Value bar
                val barColor = if (animatedValue.value >= 0) positiveColor else negativeColor
                val fillWidth = kotlin.math.abs(animatedValue.value) * (barWidth / 2)

                if (animatedValue.value >= 0) {
                    drawRoundRect(
                        color = barColor,
                        topLeft = Offset(center, 0f),
                        size = Size(fillWidth, barHeight),
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(6f, 6f)
                    )
                } else {
                    drawRoundRect(
                        color = barColor,
                        topLeft = Offset(center - fillWidth, 0f),
                        size = Size(fillWidth, barHeight),
                        cornerRadius = androidx.compose.ui.geometry.CornerRadius(6f, 6f)
                    )
                }
            }
        }

        Spacer(modifier = Modifier.width(12.dp))

        Text(
            text = String.format("%.2f", value),
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = if (isPositive) positiveColor else negativeColor,
            modifier = Modifier.width(48.dp)
        )
    }
}
