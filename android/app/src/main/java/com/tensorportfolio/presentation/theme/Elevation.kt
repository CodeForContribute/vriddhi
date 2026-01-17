package com.tensorportfolio.presentation.theme

import androidx.compose.ui.unit.dp

object TensorElevation {
    // Elevation levels
    val None = 0.dp
    val XSmall = 1.dp
    val Small = 2.dp
    val Medium = 4.dp
    val Large = 8.dp
    val XLarge = 12.dp
    val XXLarge = 16.dp
    val Hero = 24.dp

    // Common component elevations
    val Card = Small
    val CardHover = Medium
    val CardPressed = XSmall

    val Button = Small
    val ButtonHover = Medium
    val FAB = Large

    val Dialog = XLarge
    val BottomSheet = XXLarge
    val Drawer = XLarge

    val AppBar = None
    val AppBarScrolled = Small
}
