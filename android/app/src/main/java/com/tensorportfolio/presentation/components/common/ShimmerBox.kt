package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

@Composable
fun ShimmerBox(
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(8.dp),
    baseColor: Color = MaterialTheme.colorScheme.surfaceVariant,
    highlightColor: Color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
) {
    val transition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(1200, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Box(
        modifier = modifier
            .clip(shape)
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(baseColor, highlightColor, baseColor),
                    start = Offset(shimmerOffset - 500f, 0f),
                    end = Offset(shimmerOffset, 0f)
                )
            )
    )
}

@Composable
fun ShimmerText(
    width: Dp = 100.dp,
    height: Dp = 16.dp,
    modifier: Modifier = Modifier
) {
    ShimmerBox(
        modifier = modifier.size(width, height),
        shape = RoundedCornerShape(4.dp)
    )
}

@Composable
fun ShimmerCard(
    modifier: Modifier = Modifier,
    height: Dp = 120.dp,
    cornerRadius: Dp = 16.dp
) {
    ShimmerBox(
        modifier = modifier
            .fillMaxWidth()
            .height(height),
        shape = RoundedCornerShape(cornerRadius)
    )
}

@Composable
fun ShimmerListItem(
    modifier: Modifier = Modifier,
    showAvatar: Boolean = true,
    showSecondaryLine: Boolean = true,
    showTrailing: Boolean = true
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (showAvatar) {
            ShimmerBox(
                modifier = Modifier.size(48.dp),
                shape = RoundedCornerShape(12.dp)
            )
        }

        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            ShimmerText(width = 120.dp)
            if (showSecondaryLine) {
                ShimmerText(width = 80.dp, height = 12.dp)
            }
        }

        if (showTrailing) {
            Column(horizontalAlignment = androidx.compose.ui.Alignment.End) {
                ShimmerText(width = 80.dp)
                if (showSecondaryLine) {
                    Spacer(modifier = Modifier.height(4.dp))
                    ShimmerText(width = 60.dp, height = 20.dp)
                }
            }
        }
    }
}

@Composable
fun ShimmerHoldingCard(
    modifier: Modifier = Modifier
) {
    val transition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(1200, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    val colors = listOf(
        MaterialTheme.colorScheme.surfaceVariant,
        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        MaterialTheme.colorScheme.surfaceVariant
    )

    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(
                modifier = Modifier
                    .size(48.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(
                        Brush.linearGradient(
                            colors = colors,
                            start = Offset(shimmerOffset - 500f, 0f),
                            end = Offset(shimmerOffset, 0f)
                        )
                    )
            )
            Column {
                Box(
                    modifier = Modifier
                        .size(80.dp, 16.dp)
                        .clip(RoundedCornerShape(4.dp))
                        .background(
                            Brush.linearGradient(
                                colors = colors,
                                start = Offset(shimmerOffset - 500f, 0f),
                                end = Offset(shimmerOffset, 0f)
                            )
                        )
                )
                Spacer(modifier = Modifier.height(4.dp))
                Box(
                    modifier = Modifier
                        .size(50.dp, 12.dp)
                        .clip(RoundedCornerShape(4.dp))
                        .background(
                            Brush.linearGradient(
                                colors = colors,
                                start = Offset(shimmerOffset - 500f, 0f),
                                end = Offset(shimmerOffset, 0f)
                            )
                        )
                )
            }
        }
        Column(horizontalAlignment = androidx.compose.ui.Alignment.End) {
            Box(
                modifier = Modifier
                    .size(90.dp, 16.dp)
                    .clip(RoundedCornerShape(4.dp))
                    .background(
                        Brush.linearGradient(
                            colors = colors,
                            start = Offset(shimmerOffset - 500f, 0f),
                            end = Offset(shimmerOffset, 0f)
                        )
                    )
            )
            Spacer(modifier = Modifier.height(4.dp))
            Box(
                modifier = Modifier
                    .size(60.dp, 20.dp)
                    .clip(RoundedCornerShape(6.dp))
                    .background(
                        Brush.linearGradient(
                            colors = colors,
                            start = Offset(shimmerOffset - 500f, 0f),
                            end = Offset(shimmerOffset, 0f)
                        )
                    )
            )
        }
    }
}
