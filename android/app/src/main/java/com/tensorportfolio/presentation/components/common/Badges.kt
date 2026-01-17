package com.tensorportfolio.presentation.components.common

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.tensorportfolio.core.utils.formatPercent
import java.math.BigDecimal

@Composable
fun PnLBadge(
    value: BigDecimal,
    percentage: BigDecimal? = null,
    modifier: Modifier = Modifier,
    showIcon: Boolean = true,
    compact: Boolean = false
) {
    val isPositive = value >= BigDecimal.ZERO
    val backgroundColor by animateColorAsState(
        targetValue = if (isPositive) Color(0xFF22C55E).copy(alpha = 0.1f)
                     else Color(0xFFEF4444).copy(alpha = 0.1f),
        animationSpec = spring(),
        label = "bg"
    )
    val contentColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = backgroundColor
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            if (showIcon) {
                Icon(
                    imageVector = if (isPositive) Icons.Default.ArrowUpward else Icons.Default.ArrowDownward,
                    contentDescription = null,
                    modifier = Modifier.size(14.dp),
                    tint = contentColor
                )
            }
            Text(
                text = percentage?.formatPercent() ?: formatPnLValue(value, compact),
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
                color = contentColor
            )
        }
    }
}

@Composable
fun StatusBadge(
    text: String,
    status: BadgeStatus,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    size: BadgeSize = BadgeSize.Medium
) {
    val (backgroundColor, contentColor) = when (status) {
        BadgeStatus.Success -> Color(0xFF22C55E).copy(alpha = 0.1f) to Color(0xFF22C55E)
        BadgeStatus.Warning -> Color(0xFFF59E0B).copy(alpha = 0.1f) to Color(0xFFF59E0B)
        BadgeStatus.Error -> Color(0xFFEF4444).copy(alpha = 0.1f) to Color(0xFFEF4444)
        BadgeStatus.Info -> Color(0xFF3B82F6).copy(alpha = 0.1f) to Color(0xFF3B82F6)
        BadgeStatus.Neutral -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
        BadgeStatus.Premium -> Color(0xFF7C3AED).copy(alpha = 0.1f) to Color(0xFF7C3AED)
    }

    val (padding, textStyle, iconSize) = when (size) {
        BadgeSize.Small -> Triple(
            PaddingValues(horizontal = 6.dp, vertical = 2.dp),
            MaterialTheme.typography.labelSmall,
            12.dp
        )
        BadgeSize.Medium -> Triple(
            PaddingValues(horizontal = 8.dp, vertical = 4.dp),
            MaterialTheme.typography.labelMedium,
            14.dp
        )
        BadgeSize.Large -> Triple(
            PaddingValues(horizontal = 12.dp, vertical = 6.dp),
            MaterialTheme.typography.labelLarge,
            16.dp
        )
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(6.dp),
        color = backgroundColor
    ) {
        Row(
            modifier = Modifier.padding(padding),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            icon?.let {
                Icon(
                    imageVector = it,
                    contentDescription = null,
                    modifier = Modifier.size(iconSize),
                    tint = contentColor
                )
            }
            Text(
                text = text,
                style = textStyle,
                fontWeight = FontWeight.Medium,
                color = contentColor
            )
        }
    }
}

@Composable
fun TradeBadge(
    type: TradeType,
    modifier: Modifier = Modifier
) {
    val (text, backgroundColor, contentColor) = when (type) {
        TradeType.Buy -> Triple("BUY", Color(0xFF22C55E), Color.White)
        TradeType.Sell -> Triple("SELL", Color(0xFFEF4444), Color.White)
        TradeType.Hold -> Triple("HOLD", Color(0xFFF59E0B), Color.White)
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(4.dp),
        color = backgroundColor
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.Bold,
            color = contentColor,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
        )
    }
}

/**
 * Convenience overload that accepts String type and isBuy parameter
 */
@Composable
fun TradeBadge(
    type: String,
    isBuy: Boolean = type.equals("BUY", ignoreCase = true),
    modifier: Modifier = Modifier
) {
    val tradeType = when {
        type.equals("BUY", ignoreCase = true) || isBuy -> TradeType.Buy
        type.equals("SELL", ignoreCase = true) -> TradeType.Sell
        else -> TradeType.Hold
    }
    TradeBadge(type = tradeType, modifier = modifier)
}

@Composable
fun TaxBadge(
    type: TaxType,
    modifier: Modifier = Modifier
) {
    val (text, backgroundColor, contentColor) = when (type) {
        TaxType.STCG -> Triple("STCG", Color(0xFFF59E0B).copy(alpha = 0.1f), Color(0xFFF59E0B))
        TaxType.LTCG -> Triple("LTCG", Color(0xFF22C55E).copy(alpha = 0.1f), Color(0xFF22C55E))
        TaxType.Exempt -> Triple("EXEMPT", Color(0xFF3B82F6).copy(alpha = 0.1f), Color(0xFF3B82F6))
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(4.dp),
        color = backgroundColor
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.Bold,
            color = contentColor,
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
        )
    }
}

/**
 * Convenience overload that accepts String type and isLongTerm parameter
 */
@Composable
fun TaxBadge(
    type: String,
    isLongTerm: Boolean = type.equals("LTCG", ignoreCase = true),
    modifier: Modifier = Modifier
) {
    val taxType = when {
        type.equals("LTCG", ignoreCase = true) || isLongTerm -> TaxType.LTCG
        type.equals("EXEMPT", ignoreCase = true) -> TaxType.Exempt
        else -> TaxType.STCG
    }
    TaxBadge(type = taxType, modifier = modifier)
}

@Composable
fun SymbolBadge(
    symbol: String,
    isPositive: Boolean = true,
    modifier: Modifier = Modifier,
    size: Dp = 48.dp
) {
    val backgroundColor = if (isPositive) {
        Color(0xFF22C55E).copy(alpha = 0.1f)
    } else {
        Color(0xFFEF4444).copy(alpha = 0.1f)
    }

    val textColor = if (isPositive) Color(0xFF22C55E) else Color(0xFFEF4444)

    Box(
        modifier = modifier
            .size(size)
            .clip(RoundedCornerShape(12.dp))
            .background(backgroundColor),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = symbol.take(2).uppercase(),
            style = if (size >= 48.dp) MaterialTheme.typography.titleMedium
                   else MaterialTheme.typography.labelLarge,
            fontWeight = FontWeight.Bold,
            color = textColor
        )
    }
}

@Composable
fun VerificationBadge(
    isVerified: Boolean,
    modifier: Modifier = Modifier
) {
    if (isVerified) {
        Surface(
            modifier = modifier,
            shape = RoundedCornerShape(12.dp),
            color = Color(0xFF22C55E)
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Icon(
                    imageVector = Icons.Default.Verified,
                    contentDescription = null,
                    modifier = Modifier.size(14.dp),
                    tint = Color.White
                )
                Text(
                    text = "KYC Verified",
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = Color.White
                )
            }
        }
    }
}

enum class BadgeStatus {
    Success, Warning, Error, Info, Neutral, Premium
}

enum class BadgeSize {
    Small, Medium, Large
}

enum class TradeType {
    Buy, Sell, Hold
}

enum class TaxType {
    STCG, LTCG, Exempt
}

private fun formatPnLValue(value: BigDecimal, compact: Boolean): String {
    val absValue = value.abs()
    val sign = if (value >= BigDecimal.ZERO) "+" else "-"

    return if (compact) {
        when {
            absValue >= BigDecimal(10000000) -> "$sign\u20B9${absValue.divide(BigDecimal(10000000)).setScale(1, java.math.RoundingMode.HALF_UP)}Cr"
            absValue >= BigDecimal(100000) -> "$sign\u20B9${absValue.divide(BigDecimal(100000)).setScale(1, java.math.RoundingMode.HALF_UP)}L"
            absValue >= BigDecimal(1000) -> "$sign\u20B9${absValue.divide(BigDecimal(1000)).setScale(1, java.math.RoundingMode.HALF_UP)}K"
            else -> "$sign\u20B9$absValue"
        }
    } else {
        "$sign\u20B9$absValue"
    }
}
