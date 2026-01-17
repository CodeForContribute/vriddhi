package com.tensorportfolio.presentation.components.inputs

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.math.BigDecimal

@Composable
fun QuantityStepper(
    value: BigDecimal,
    onValueChange: (BigDecimal) -> Unit,
    modifier: Modifier = Modifier,
    minValue: BigDecimal = BigDecimal.ONE,
    maxValue: BigDecimal = BigDecimal(999999),
    step: BigDecimal = BigDecimal.ONE,
    label: String? = null,
    quickSelectOptions: List<BigDecimal> = emptyList(),
    quickSelectValues: List<Int> = emptyList(),
    accentColor: Color? = null
) {
    // Convert Int quickSelectValues to BigDecimal if provided
    val actualQuickSelectOptions = if (quickSelectValues.isNotEmpty()) {
        quickSelectValues.map { BigDecimal(it) }
    } else {
        quickSelectOptions
    }
    Column(modifier = modifier) {
        label?.let {
            Text(
                text = it,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(bottom = 8.dp)
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Decrement button
            StepperButton(
                icon = Icons.Default.Remove,
                onClick = {
                    val newValue = (value - step).coerceAtLeast(minValue)
                    onValueChange(newValue)
                },
                enabled = value > minValue
            )

            // Value display
            Box(
                modifier = Modifier
                    .weight(1f)
                    .height(56.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f))
                    .border(
                        1.dp,
                        MaterialTheme.colorScheme.outline.copy(alpha = 0.3f),
                        RoundedCornerShape(16.dp)
                    ),
                contentAlignment = Alignment.Center
            ) {
                var textValue by remember(value) { mutableStateOf(value.stripTrailingZeros().toPlainString()) }

                BasicTextField(
                    value = textValue,
                    onValueChange = { newText ->
                        if (newText.isEmpty() || newText.matches(Regex("^\\d*\\.?\\d*$"))) {
                            textValue = newText
                            newText.toBigDecimalOrNull()?.let { parsed ->
                                val clamped = parsed.coerceIn(minValue, maxValue)
                                onValueChange(clamped)
                            }
                        }
                    },
                    textStyle = TextStyle(
                        fontSize = 24.sp,
                        fontWeight = FontWeight.Bold,
                        textAlign = TextAlign.Center,
                        color = MaterialTheme.colorScheme.onSurface
                    ),
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp)
                )
            }

            // Increment button
            StepperButton(
                icon = Icons.Default.Add,
                onClick = {
                    val newValue = (value + step).coerceAtMost(maxValue)
                    onValueChange(newValue)
                },
                enabled = value < maxValue
            )
        }

        // Quick select chips
        if (actualQuickSelectOptions.isNotEmpty()) {
            Spacer(modifier = Modifier.height(12.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                actualQuickSelectOptions.forEach { option ->
                    QuickSelectChip(
                        value = option,
                        isSelected = value == option,
                        onClick = { onValueChange(option) },
                        modifier = Modifier.weight(1f),
                        accentColor = accentColor
                    )
                }
            }
        }
    }
}

/**
 * Convenience overload that accepts Int parameters
 */
@Composable
fun QuantityStepper(
    value: Int,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    minValue: Int = 1,
    maxValue: Int = 999999,
    step: Int = 1,
    label: String? = null,
    quickSelectValues: List<Int> = emptyList(),
    accentColor: Color? = null
) {
    QuantityStepper(
        value = BigDecimal(value),
        onValueChange = { onValueChange(it.toPlainString()) },
        modifier = modifier,
        minValue = BigDecimal(minValue),
        maxValue = BigDecimal(maxValue),
        step = BigDecimal(step),
        label = label,
        quickSelectValues = quickSelectValues,
        accentColor = accentColor
    )
}

@Composable
private fun StepperButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    onClick: () -> Unit,
    enabled: Boolean,
    size: Dp = 48.dp
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val scale by animateFloatAsState(
        targetValue = if (isPressed && enabled) 0.9f else 1f,
        animationSpec = spring(stiffness = Spring.StiffnessHigh),
        label = "scale"
    )

    val backgroundColor by animateColorAsState(
        targetValue = if (enabled) MaterialTheme.colorScheme.primary
                     else MaterialTheme.colorScheme.surfaceVariant,
        label = "bg"
    )

    Box(
        modifier = Modifier
            .size(size)
            .scale(scale)
            .clip(CircleShape)
            .background(backgroundColor)
            .clickable(
                interactionSource = interactionSource,
                indication = null,
                enabled = enabled,
                onClick = onClick
            ),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = if (enabled) Color.White else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.size(24.dp)
        )
    }
}

@Composable
private fun QuickSelectChip(
    value: BigDecimal,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    accentColor: Color? = null
) {
    val primaryColor = accentColor ?: MaterialTheme.colorScheme.primary
    val containerColor = accentColor?.copy(alpha = 0.15f) ?: MaterialTheme.colorScheme.primaryContainer

    val backgroundColor by animateColorAsState(
        targetValue = if (isSelected) containerColor
                     else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        label = "bg"
    )

    val borderColor by animateColorAsState(
        targetValue = if (isSelected) primaryColor
                     else Color.Transparent,
        label = "border"
    )

    Surface(
        modifier = modifier
            .height(36.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = backgroundColor,
        border = if (isSelected) androidx.compose.foundation.BorderStroke(1.5.dp, borderColor) else null
    ) {
        Box(
            contentAlignment = Alignment.Center,
            modifier = Modifier.fillMaxSize()
        ) {
            Text(
                text = value.stripTrailingZeros().toPlainString(),
                style = MaterialTheme.typography.labelLarge,
                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                color = if (isSelected) primaryColor
                       else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
fun PercentageStepper(
    value: Float,
    onValueChange: (Float) -> Unit,
    modifier: Modifier = Modifier,
    minValue: Float = 0f,
    maxValue: Float = 100f,
    step: Float = 5f,
    label: String? = null
) {
    Column(modifier = modifier) {
        label?.let {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = it,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Medium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Text(
                    text = "${value.toInt()}%",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary
                )
            }
            Spacer(modifier = Modifier.height(8.dp))
        }

        Slider(
            value = value,
            onValueChange = { newValue ->
                // Snap to step values
                val snapped = (newValue / step).toInt() * step
                onValueChange(snapped.coerceIn(minValue, maxValue))
            },
            valueRange = minValue..maxValue,
            steps = ((maxValue - minValue) / step).toInt() - 1,
            colors = SliderDefaults.colors(
                thumbColor = MaterialTheme.colorScheme.primary,
                activeTrackColor = MaterialTheme.colorScheme.primary,
                inactiveTrackColor = MaterialTheme.colorScheme.surfaceVariant
            )
        )
    }
}
