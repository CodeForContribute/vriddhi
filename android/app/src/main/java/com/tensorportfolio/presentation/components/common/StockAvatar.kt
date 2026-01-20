package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.TrendingDown
import androidx.compose.material.icons.filled.TrendingUp
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import coil.compose.AsyncImagePainter
import coil.compose.SubcomposeAsyncImage
import coil.compose.SubcomposeAsyncImageContent
import coil.request.ImageRequest
import com.tensorportfolio.presentation.theme.TensorDesignTokens
import com.tensorportfolio.presentation.theme.TensorGradients

/**
 * Avatar size presets for consistent sizing
 */
enum class AvatarSize(val size: Dp, val fontSize: TextUnit, val cornerRadius: Dp) {
    XSmall(24.dp, 10.sp, 6.dp),
    Small(32.dp, 12.sp, 8.dp),
    Medium(40.dp, 14.sp, 10.dp),
    Large(48.dp, 16.sp, 12.dp),
    XLarge(56.dp, 18.sp, 14.dp),
    XXLarge(72.dp, 24.sp, 18.dp)
}

/**
 * Avatar shape options
 */
enum class AvatarShape {
    Circle,
    RoundedSquare
}

/**
 * Stock Avatar Component
 * Displays stock logo from URL with fallback to gradient initials
 */
@Composable
fun StockAvatar(
    symbol: String,
    modifier: Modifier = Modifier,
    logoUrl: String? = null,
    size: AvatarSize = AvatarSize.Large,
    shape: AvatarShape = AvatarShape.RoundedSquare,
    isPositive: Boolean? = null,
    showTrendIndicator: Boolean = false,
    enableBorder: Boolean = false,
    borderColor: Color = MaterialTheme.colorScheme.outline
) {
    val avatarShape = when (shape) {
        AvatarShape.Circle -> CircleShape
        AvatarShape.RoundedSquare -> RoundedCornerShape(size.cornerRadius)
    }

    // Generate consistent gradient based on symbol
    val gradientColors = remember(symbol) {
        getGradientForSymbol(symbol, isPositive)
    }

    Box(
        modifier = modifier
            .size(size.size)
            .then(
                if (enableBorder) {
                    Modifier.border(1.dp, borderColor, avatarShape)
                } else Modifier
            ),
        contentAlignment = Alignment.Center
    ) {
        if (logoUrl != null) {
            SubcomposeAsyncImage(
                model = ImageRequest.Builder(LocalContext.current)
                    .data(logoUrl)
                    .crossfade(true)
                    .build(),
                contentDescription = "$symbol logo",
                modifier = Modifier
                    .fillMaxSize()
                    .clip(avatarShape),
                contentScale = ContentScale.Crop
            ) {
                when (painter.state) {
                    is AsyncImagePainter.State.Success -> {
                        SubcomposeAsyncImageContent()
                    }
                    else -> {
                        GradientInitialsAvatar(
                            symbol = symbol,
                            gradientColors = gradientColors,
                            size = size,
                            shape = avatarShape
                        )
                    }
                }
            }
        } else {
            GradientInitialsAvatar(
                symbol = symbol,
                gradientColors = gradientColors,
                size = size,
                shape = avatarShape
            )
        }

        // Trend indicator
        if (showTrendIndicator && isPositive != null) {
            TrendIndicatorBadge(
                isPositive = isPositive,
                modifier = Modifier.align(Alignment.BottomEnd)
            )
        }
    }
}

/**
 * Gradient Initials Avatar fallback
 */
@Composable
private fun GradientInitialsAvatar(
    symbol: String,
    gradientColors: List<Color>,
    size: AvatarSize,
    shape: androidx.compose.ui.graphics.Shape
) {
    val initials = getInitials(symbol)

    Box(
        modifier = Modifier
            .fillMaxSize()
            .clip(shape)
            .background(
                brush = Brush.linearGradient(
                    colors = gradientColors,
                    start = Offset.Zero,
                    end = Offset(100f, 100f)
                )
            ),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = initials,
            style = MaterialTheme.typography.labelLarge.copy(
                fontSize = size.fontSize
            ),
            fontWeight = FontWeight.Bold,
            color = Color.White
        )
    }
}

/**
 * Trend Indicator Badge
 */
@Composable
private fun TrendIndicatorBadge(
    isPositive: Boolean,
    modifier: Modifier = Modifier
) {
    val backgroundColor = if (isPositive) {
        TensorGradients.RiskLow
    } else {
        TensorGradients.RiskHigh
    }

    Box(
        modifier = modifier
            .size(16.dp)
            .offset(x = 4.dp, y = 4.dp)
            .shadow(2.dp, CircleShape)
            .background(backgroundColor, CircleShape),
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = if (isPositive) Icons.Default.TrendingUp else Icons.Default.TrendingDown,
            contentDescription = if (isPositive) "Positive" else "Negative",
            modifier = Modifier.size(10.dp),
            tint = Color.White
        )
    }
}

/**
 * Enhanced Symbol Badge with P&L indicator
 */
@Composable
fun SymbolBadge(
    symbol: String,
    modifier: Modifier = Modifier,
    isPositive: Boolean? = null,
    size: Dp = TensorDesignTokens.Size.avatarLg,
    cornerRadius: Dp = TensorDesignTokens.Radius.md
) {
    val backgroundColor = when (isPositive) {
        true -> TensorGradients.RiskLow.copy(alpha = 0.1f)
        false -> TensorGradients.RiskHigh.copy(alpha = 0.1f)
        null -> MaterialTheme.colorScheme.primaryContainer
    }

    val textColor = when (isPositive) {
        true -> TensorGradients.RiskLow
        false -> TensorGradients.RiskHigh
        null -> MaterialTheme.colorScheme.onPrimaryContainer
    }

    Box(
        modifier = modifier
            .size(size)
            .background(backgroundColor, RoundedCornerShape(cornerRadius)),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = symbol.take(2),
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            color = textColor
        )
    }
}

/**
 * Animated Stock Avatar with shimmer loading effect
 */
@Composable
fun AnimatedStockAvatar(
    symbol: String,
    modifier: Modifier = Modifier,
    logoUrl: String? = null,
    size: AvatarSize = AvatarSize.Large,
    isLoading: Boolean = false
) {
    if (isLoading) {
        ShimmerStockAvatar(
            size = size,
            modifier = modifier
        )
    } else {
        StockAvatar(
            symbol = symbol,
            logoUrl = logoUrl,
            size = size,
            modifier = modifier
        )
    }
}

/**
 * Shimmer loading placeholder for Stock Avatar
 */
@Composable
fun ShimmerStockAvatar(
    size: AvatarSize = AvatarSize.Large,
    modifier: Modifier = Modifier
) {
    val infiniteTransition = rememberInfiniteTransition(label = "shimmer")
    val shimmerOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(TensorDesignTokens.Motion.shimmer, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "shimmerOffset"
    )

    Box(
        modifier = modifier
            .size(size.size)
            .clip(RoundedCornerShape(size.cornerRadius))
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(
                        MaterialTheme.colorScheme.surfaceVariant,
                        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                        MaterialTheme.colorScheme.surfaceVariant
                    ),
                    start = Offset(shimmerOffset - 500f, 0f),
                    end = Offset(shimmerOffset, 0f)
                )
            )
    )
}

/**
 * Stock Avatar with market status ring
 */
@Composable
fun StockAvatarWithStatus(
    symbol: String,
    modifier: Modifier = Modifier,
    logoUrl: String? = null,
    size: AvatarSize = AvatarSize.Large,
    isMarketOpen: Boolean = false
) {
    val statusColor = if (isMarketOpen) {
        TensorGradients.RiskLow
    } else {
        MaterialTheme.colorScheme.outline
    }

    Box(
        modifier = modifier
            .size(size.size + 6.dp)
            .border(
                width = 2.dp,
                color = statusColor,
                shape = RoundedCornerShape(size.cornerRadius + 2.dp)
            )
            .padding(2.dp),
        contentAlignment = Alignment.Center
    ) {
        StockAvatar(
            symbol = symbol,
            logoUrl = logoUrl,
            size = size
        )
    }
}

/**
 * Get initials from stock symbol
 */
private fun getInitials(symbol: String): String {
    return symbol.take(2).uppercase()
}

/**
 * Generate consistent gradient colors based on symbol
 */
private fun getGradientForSymbol(symbol: String, isPositive: Boolean?): List<Color> {
    // If P&L status is known, use profit/loss colors
    if (isPositive != null) {
        return if (isPositive) {
            listOf(Color(0xFF059669), Color(0xFF10B981))
        } else {
            listOf(Color(0xFFDC2626), Color(0xFFEF4444))
        }
    }

    // Generate consistent gradient based on symbol hash
    val hash = symbol.hashCode()
    val gradientOptions = listOf(
        listOf(Color(0xFF2563EB), Color(0xFF3B82F6)), // Blue
        listOf(Color(0xFF7C3AED), Color(0xFFA855F7)), // Purple
        listOf(Color(0xFF059669), Color(0xFF10B981)), // Green
        listOf(Color(0xFFF59E0B), Color(0xFFF97316)), // Orange
        listOf(Color(0xFF06B6D4), Color(0xFF0EA5E9)), // Cyan
        listOf(Color(0xFFEC4899), Color(0xFFF472B6)), // Pink
        listOf(Color(0xFF6366F1), Color(0xFF818CF8)), // Indigo
        listOf(Color(0xFF14B8A6), Color(0xFF2DD4BF))  // Teal
    )

    return gradientOptions[kotlin.math.abs(hash) % gradientOptions.size]
}

/**
 * Sector-based Avatar with industry icon
 */
@Composable
fun SectorAvatar(
    sector: String,
    modifier: Modifier = Modifier,
    size: AvatarSize = AvatarSize.Medium,
    color: Color = MaterialTheme.colorScheme.primary
) {
    val initials = sector.take(2).uppercase()

    Box(
        modifier = modifier
            .size(size.size)
            .clip(CircleShape)
            .background(color.copy(alpha = 0.15f)),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = initials,
            style = MaterialTheme.typography.labelMedium.copy(
                fontSize = size.fontSize
            ),
            fontWeight = FontWeight.SemiBold,
            color = color
        )
    }
}

/**
 * Grouped Avatar Stack (for showing multiple stocks)
 */
@Composable
fun AvatarStack(
    symbols: List<String>,
    modifier: Modifier = Modifier,
    maxVisible: Int = 3,
    size: AvatarSize = AvatarSize.Small,
    overlapOffset: Dp = (-8).dp
) {
    Row(modifier = modifier) {
        symbols.take(maxVisible).forEachIndexed { index, symbol ->
            StockAvatar(
                symbol = symbol,
                size = size,
                shape = AvatarShape.Circle,
                enableBorder = true,
                borderColor = MaterialTheme.colorScheme.surface,
                modifier = Modifier
                    .offset(x = overlapOffset * index)
                    .shadow(2.dp, CircleShape)
            )
        }

        if (symbols.size > maxVisible) {
            val remaining = symbols.size - maxVisible
            Box(
                modifier = Modifier
                    .offset(x = overlapOffset * maxVisible)
                    .size(size.size)
                    .shadow(2.dp, CircleShape)
                    .background(MaterialTheme.colorScheme.surfaceVariant, CircleShape)
                    .border(1.dp, MaterialTheme.colorScheme.surface, CircleShape),
                contentAlignment = Alignment.Center
            ) {
                Text(
                    text = "+$remaining",
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}
