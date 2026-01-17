package com.tensorportfolio.presentation.components.common

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.theme.TensorGradients

@Composable
fun GlassmorphismCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = 24.dp,
    backgroundColor: Color = TensorGradients.GlassLight,
    borderColor: Color = TensorGradients.GlassBorder,
    borderWidth: Dp = 1.dp,
    blurRadius: Dp = 0.dp,
    content: @Composable BoxScope.() -> Unit
) {
    val shape = RoundedCornerShape(cornerRadius)

    Box(
        modifier = modifier
            .then(
                if (blurRadius > 0.dp) Modifier.blur(blurRadius) else Modifier
            )
            .clip(shape)
            .background(backgroundColor)
            .border(borderWidth, borderColor, shape)
    ) {
        content()
    }
}

@Composable
fun GlassmorphismSurface(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = 24.dp,
    isDarkMode: Boolean = false,
    content: @Composable BoxScope.() -> Unit
) {
    val backgroundColor = if (isDarkMode) {
        Color.Black.copy(alpha = 0.3f)
    } else {
        Color.White.copy(alpha = 0.2f)
    }

    val borderColor = if (isDarkMode) {
        Color.White.copy(alpha = 0.1f)
    } else {
        Color.White.copy(alpha = 0.3f)
    }

    GlassmorphismCard(
        modifier = modifier,
        cornerRadius = cornerRadius,
        backgroundColor = backgroundColor,
        borderColor = borderColor,
        content = content
    )
}

@Composable
fun FrostedGlassCard(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = 24.dp,
    padding: Dp = 24.dp,
    content: @Composable ColumnScope.() -> Unit
) {
    GlassmorphismCard(
        modifier = modifier,
        cornerRadius = cornerRadius,
        backgroundColor = Color.White.copy(alpha = 0.15f),
        borderColor = Color.White.copy(alpha = 0.25f)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(padding)
        ) {
            content()
        }
    }
}
