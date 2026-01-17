package com.tensorportfolio.presentation.components.common

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.theme.TensorGradients

@Composable
fun EmptyState(
    title: String,
    description: String = "",
    modifier: Modifier = Modifier,
    icon: ImageVector = Icons.Outlined.Inbox,
    message: String = description,
    primaryAction: String? = null,
    onPrimaryAction: () -> Unit = {},
    secondaryAction: String? = null,
    onSecondaryAction: () -> Unit = {},
    illustration: @Composable (() -> Unit)? = null
) {
    val actualDescription = message.ifEmpty { description }
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 32.dp, vertical = 24.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        if (illustration != null) {
            illustration()
        } else {
            DefaultEmptyIllustration(icon = icon)
        }

        Spacer(modifier = Modifier.height(24.dp))

        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onBackground
        )

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = actualDescription,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center
        )

        if (primaryAction != null || secondaryAction != null) {
            Spacer(modifier = Modifier.height(32.dp))
        }

        primaryAction?.let {
            GradientButton(
                text = it,
                onClick = onPrimaryAction,
                modifier = Modifier.fillMaxWidth()
            )
        }

        secondaryAction?.let {
            Spacer(modifier = Modifier.height(12.dp))
            GradientOutlinedButton(
                text = it,
                onClick = onSecondaryAction,
                modifier = Modifier.fillMaxWidth()
            )
        }
    }
}

@Composable
private fun DefaultEmptyIllustration(icon: ImageVector) {
    Box(
        modifier = Modifier
            .size(160.dp)
            .background(
                brush = Brush.radialGradient(
                    colors = listOf(
                        MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.3f),
                        Color.Transparent
                    )
                )
            ),
        contentAlignment = Alignment.Center
    ) {
        Box(
            modifier = Modifier
                .size(100.dp)
                .background(
                    MaterialTheme.colorScheme.primaryContainer,
                    RoundedCornerShape(28.dp)
                ),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                modifier = Modifier.size(48.dp),
                tint = MaterialTheme.colorScheme.primary
            )
        }
    }
}

@Composable
fun ErrorState(
    title: String = "Something went wrong",
    description: String = "We encountered an error. Please try again.",
    modifier: Modifier = Modifier,
    onRetry: () -> Unit = {}
) {
    EmptyState(
        title = title,
        description = description,
        modifier = modifier,
        icon = Icons.Outlined.ErrorOutline,
        primaryAction = "Try Again",
        onPrimaryAction = onRetry
    )
}

@Composable
fun NoDataState(
    title: String = "No data yet",
    description: String = "Data will appear here once available.",
    modifier: Modifier = Modifier,
    icon: ImageVector = Icons.Outlined.Assessment
) {
    EmptyState(
        title = title,
        description = description,
        modifier = modifier,
        icon = icon
    )
}

@Composable
fun NoSearchResultsState(
    query: String,
    modifier: Modifier = Modifier
) {
    EmptyState(
        title = "No results found",
        description = "We couldn't find anything matching \"$query\". Try a different search term.",
        modifier = modifier,
        icon = Icons.Outlined.SearchOff
    )
}

@Composable
fun PortfolioEmptyState(
    modifier: Modifier = Modifier,
    onAddHolding: () -> Unit,
    onConnectBroker: () -> Unit
) {
    EmptyState(
        title = "Build Your Portfolio",
        description = "Start your investment journey by adding your first holding or connecting your brokerage account",
        modifier = modifier,
        icon = Icons.Outlined.AccountBalance,
        primaryAction = "Add Your First Holding",
        onPrimaryAction = onAddHolding,
        secondaryAction = "Connect Brokerage Account",
        onSecondaryAction = onConnectBroker
    )
}
