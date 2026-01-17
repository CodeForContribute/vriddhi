package com.tensorportfolio.presentation.components.common

import androidx.compose.material3.Divider
import androidx.compose.material3.DividerDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp

/**
 * Horizontal divider composable for Material 3 compatibility.
 * Wraps the standard Divider for consistency across the app.
 */
@Composable
fun HorizontalDivider(
    modifier: Modifier = Modifier,
    thickness: Dp = DividerDefaults.Thickness,
    color: Color = DividerDefaults.color
) {
    Divider(
        modifier = modifier,
        thickness = thickness,
        color = color
    )
}
