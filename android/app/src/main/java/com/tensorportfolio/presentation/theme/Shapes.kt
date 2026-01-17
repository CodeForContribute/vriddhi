package com.tensorportfolio.presentation.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp

object TensorShapes {
    // Corner radius system
    val RadiusXSmall = 4.dp
    val RadiusSmall = 8.dp
    val RadiusMedium = 12.dp
    val RadiusLarge = 16.dp
    val RadiusXLarge = 20.dp
    val RadiusXXLarge = 24.dp
    val RadiusFull = 999.dp

    // Common shapes
    val CardSmall = RoundedCornerShape(RadiusSmall)
    val CardMedium = RoundedCornerShape(RadiusMedium)
    val CardLarge = RoundedCornerShape(RadiusLarge)
    val CardXLarge = RoundedCornerShape(RadiusXLarge)
    val CardXXLarge = RoundedCornerShape(RadiusXXLarge)

    // Button shapes
    val ButtonSmall = RoundedCornerShape(RadiusSmall)
    val ButtonMedium = RoundedCornerShape(RadiusMedium)
    val ButtonLarge = RoundedCornerShape(RadiusLarge)
    val ButtonFull = RoundedCornerShape(RadiusFull)

    // Input shapes
    val InputSmall = RoundedCornerShape(RadiusSmall)
    val InputMedium = RoundedCornerShape(RadiusMedium)
    val InputLarge = RoundedCornerShape(RadiusLarge)

    // Badge shapes
    val BadgeSmall = RoundedCornerShape(RadiusXSmall)
    val BadgeMedium = RoundedCornerShape(RadiusSmall)
    val BadgePill = RoundedCornerShape(RadiusFull)

    // Bottom sheet shape
    val BottomSheet = RoundedCornerShape(
        topStart = RadiusXXLarge,
        topEnd = RadiusXXLarge,
        bottomStart = 0.dp,
        bottomEnd = 0.dp
    )

    // Dialog shape
    val Dialog = RoundedCornerShape(RadiusXXLarge)
}
