package com.tensorportfolio.presentation.screens.notifications

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.koin.androidx.compose.koinViewModel
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit

// MARK: - Notification Model

data class AppNotification(
    val id: String,
    val type: NotificationType,
    val title: String,
    val message: String,
    val timestamp: LocalDateTime,
    val isRead: Boolean = false,
    val actionData: Map<String, String>? = null
)

enum class NotificationType(
    val displayName: String,
    val icon: ImageVector,
    val color: Color
) {
    TRADE("Trades", Icons.Default.SwapHoriz, Color(0xFF2196F3)),
    ALERT("Alerts", Icons.Default.Warning, Color(0xFFFF9800)),
    TAX("Tax", Icons.Default.Description, Color(0xFF9C27B0)),
    SYSTEM("System", Icons.Default.Notifications, Color(0xFF607D8B)),
    BROKER("Broker", Icons.Default.Link, Color(0xFF4CAF50))
}

// MARK: - ViewModel

class NotificationCenterViewModel : ViewModel() {
    private val _notifications = MutableStateFlow<List<AppNotification>>(emptyList())
    val notifications: StateFlow<List<AppNotification>> = _notifications.asStateFlow()

    private val _isLoading = MutableStateFlow(false)
    val isLoading: StateFlow<Boolean> = _isLoading.asStateFlow()

    private val _selectedFilter = MutableStateFlow<NotificationType?>(null)
    val selectedFilter: StateFlow<NotificationType?> = _selectedFilter.asStateFlow()

    val filteredNotifications: List<AppNotification>
        get() = _selectedFilter.value?.let { filter ->
            _notifications.value.filter { it.type == filter }
        } ?: _notifications.value

    val unreadCount: Int
        get() = _notifications.value.count { !it.isRead }

    val groupedNotifications: Map<String, List<AppNotification>>
        get() = filteredNotifications.groupBy { notification ->
            formatDateGroup(notification.timestamp)
        }

    init {
        loadNotifications()
    }

    fun loadNotifications() {
        viewModelScope.launch {
            _isLoading.value = true
            delay(500) // Simulate network

            _notifications.value = listOf(
                AppNotification(
                    id = "1",
                    type = NotificationType.TRADE,
                    title = "Trade Executed",
                    message = "Successfully bought 10 shares of RELIANCE at \u20B92,450",
                    timestamp = LocalDateTime.now(),
                    isRead = false,
                    actionData = mapOf("symbol" to "RELIANCE", "side" to "buy")
                ),
                AppNotification(
                    id = "2",
                    type = NotificationType.ALERT,
                    title = "Price Alert",
                    message = "INFY crossed your target price of \u20B91,500",
                    timestamp = LocalDateTime.now().minusHours(1),
                    isRead = false,
                    actionData = mapOf("symbol" to "INFY")
                ),
                AppNotification(
                    id = "3",
                    type = NotificationType.TAX,
                    title = "Tax-Loss Harvesting",
                    message = "\u20B925,000 in tax savings available. 3 stocks identified for harvesting.",
                    timestamp = LocalDateTime.now().minusHours(2),
                    isRead = true,
                    actionData = null
                ),
                AppNotification(
                    id = "4",
                    type = NotificationType.BROKER,
                    title = "Broker Sync Complete",
                    message = "Zerodha holdings synced. 15 holdings updated.",
                    timestamp = LocalDateTime.now().minusDays(1),
                    isRead = true,
                    actionData = mapOf("broker" to "zerodha")
                ),
                AppNotification(
                    id = "5",
                    type = NotificationType.SYSTEM,
                    title = "App Update Available",
                    message = "Version 2.0 is available with new features.",
                    timestamp = LocalDateTime.now().minusDays(2),
                    isRead = true,
                    actionData = null
                ),
                AppNotification(
                    id = "6",
                    type = NotificationType.TAX,
                    title = "Advance Tax Reminder",
                    message = "Q4 advance tax deadline is March 15. Estimated liability: \u20B945,000",
                    timestamp = LocalDateTime.now().minusDays(3),
                    isRead = false,
                    actionData = null
                )
            )

            _isLoading.value = false
        }
    }

    fun setFilter(filter: NotificationType?) {
        _selectedFilter.value = filter
    }

    fun markAsRead(notification: AppNotification) {
        _notifications.value = _notifications.value.map {
            if (it.id == notification.id) it.copy(isRead = true) else it
        }
    }

    fun markAllAsRead() {
        _notifications.value = _notifications.value.map { it.copy(isRead = true) }
    }

    fun deleteNotification(notification: AppNotification) {
        _notifications.value = _notifications.value.filter { it.id != notification.id }
    }

    fun clearAll() {
        _notifications.value = emptyList()
    }

    private fun formatDateGroup(dateTime: LocalDateTime): String {
        val now = LocalDateTime.now()
        val startOfToday = now.toLocalDate().atStartOfDay()
        val startOfYesterday = startOfToday.minusDays(1)

        return when {
            dateTime >= startOfToday -> "Today"
            dateTime >= startOfYesterday -> "Yesterday"
            else -> dateTime.format(DateTimeFormatter.ofPattern("EEEE, d MMMM"))
        }
    }
}

// MARK: - Main Screen

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationCenterScreen(
    onNavigateBack: () -> Unit,
    viewModel: NotificationCenterViewModel = koinViewModel()
) {
    val notifications by viewModel.notifications.collectAsState()
    val isLoading by viewModel.isLoading.collectAsState()
    val selectedFilter by viewModel.selectedFilter.collectAsState()
    var showMenu by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Notifications") },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    Box {
                        IconButton(onClick = { showMenu = true }) {
                            Icon(Icons.Default.MoreVert, contentDescription = "More options")
                        }
                        DropdownMenu(
                            expanded = showMenu,
                            onDismissRequest = { showMenu = false }
                        ) {
                            DropdownMenuItem(
                                text = { Text("Mark all as read") },
                                leadingIcon = { Icon(Icons.Default.CheckCircle, null) },
                                onClick = {
                                    viewModel.markAllAsRead()
                                    showMenu = false
                                }
                            )
                            DropdownMenuItem(
                                text = { Text("Clear all") },
                                leadingIcon = { Icon(Icons.Default.Delete, null) },
                                onClick = {
                                    viewModel.clearAll()
                                    showMenu = false
                                }
                            )
                        }
                    }
                }
            )
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
        ) {
            // Filter chips
            FilterChipsRow(
                notifications = notifications,
                selectedFilter = selectedFilter,
                onFilterSelected = { viewModel.setFilter(it) }
            )

            HorizontalDivider()

            when {
                isLoading -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center
                    ) {
                        CircularProgressIndicator()
                    }
                }
                viewModel.filteredNotifications.isEmpty() -> {
                    EmptyState(selectedFilter = selectedFilter)
                }
                else -> {
                    NotificationsList(
                        groupedNotifications = viewModel.groupedNotifications,
                        onNotificationClick = { viewModel.markAsRead(it) },
                        onDelete = { viewModel.deleteNotification(it) },
                        onMarkAsRead = { viewModel.markAsRead(it) },
                        onRefresh = { viewModel.loadNotifications() }
                    )
                }
            }
        }
    }
}

// MARK: - Filter Chips

@Composable
private fun FilterChipsRow(
    notifications: List<AppNotification>,
    selectedFilter: NotificationType?,
    onFilterSelected: (NotificationType?) -> Unit
) {
    LazyRow(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item {
            FilterChip(
                title = "All",
                count = notifications.size,
                isSelected = selectedFilter == null,
                color = MaterialTheme.colorScheme.primary,
                onClick = { onFilterSelected(null) }
            )
        }

        items(NotificationType.entries) { type ->
            val count = notifications.count { it.type == type }
            if (count > 0) {
                FilterChip(
                    title = type.displayName,
                    count = count,
                    isSelected = selectedFilter == type,
                    color = type.color,
                    onClick = { onFilterSelected(type) }
                )
            }
        }
    }
}

@Composable
private fun FilterChip(
    title: String,
    count: Int,
    isSelected: Boolean,
    color: Color,
    onClick: () -> Unit
) {
    val backgroundColor by animateColorAsState(
        if (isSelected) color.copy(alpha = 0.1f)
        else MaterialTheme.colorScheme.surfaceVariant,
        label = "chipBackground"
    )
    val contentColor by animateColorAsState(
        if (isSelected) color else MaterialTheme.colorScheme.onSurface,
        label = "chipContent"
    )

    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(20.dp),
        color = backgroundColor,
        border = if (isSelected) {
            ButtonDefaults.outlinedButtonBorder(enabled = true).copy(
                brush = androidx.compose.ui.graphics.SolidColor(color)
            )
        } else null
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                color = contentColor
            )
            Box(
                modifier = Modifier
                    .background(
                        color = if (isSelected) color.copy(alpha = 0.2f)
                        else MaterialTheme.colorScheme.surfaceContainerHighest,
                        shape = RoundedCornerShape(8.dp)
                    )
                    .padding(horizontal = 6.dp, vertical = 2.dp)
            ) {
                Text(
                    text = count.toString(),
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.Medium,
                    color = contentColor
                )
            }
        }
    }
}

// MARK: - Notifications List

@Composable
private fun NotificationsList(
    groupedNotifications: Map<String, List<AppNotification>>,
    onNotificationClick: (AppNotification) -> Unit,
    onDelete: (AppNotification) -> Unit,
    onMarkAsRead: (AppNotification) -> Unit,
    onRefresh: () -> Unit
) {
    val sortedGroups = remember(groupedNotifications) {
        groupedNotifications.entries.sortedByDescending { entry ->
            entry.value.maxOfOrNull { it.timestamp }
        }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(vertical = 8.dp)
    ) {
        sortedGroups.forEach { (dateHeader, notificationsInGroup) ->
            item(key = "header_$dateHeader") {
                Text(
                    text = dateHeader,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp)
                )
            }

            items(
                items = notificationsInGroup.sortedByDescending { it.timestamp },
                key = { it.id }
            ) { notification ->
                SwipeableNotificationRow(
                    notification = notification,
                    onClick = { onNotificationClick(notification) },
                    onDelete = { onDelete(notification) },
                    onMarkAsRead = { onMarkAsRead(notification) }
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SwipeableNotificationRow(
    notification: AppNotification,
    onClick: () -> Unit,
    onDelete: () -> Unit,
    onMarkAsRead: () -> Unit
) {
    val dismissState = rememberSwipeToDismissBoxState(
        confirmValueChange = { value ->
            when (value) {
                SwipeToDismissBoxValue.EndToStart -> {
                    onDelete()
                    true
                }
                SwipeToDismissBoxValue.StartToEnd -> {
                    onMarkAsRead()
                    false // Don't dismiss, just mark as read
                }
                else -> false
            }
        }
    )

    SwipeToDismissBox(
        state = dismissState,
        backgroundContent = {
            val direction = dismissState.dismissDirection
            val color = when (direction) {
                SwipeToDismissBoxValue.EndToStart -> MaterialTheme.colorScheme.error
                SwipeToDismissBoxValue.StartToEnd -> MaterialTheme.colorScheme.primary
                else -> Color.Transparent
            }
            val icon = when (direction) {
                SwipeToDismissBoxValue.EndToStart -> Icons.Default.Delete
                SwipeToDismissBoxValue.StartToEnd -> Icons.Default.Check
                else -> null
            }
            val alignment = when (direction) {
                SwipeToDismissBoxValue.EndToStart -> Alignment.CenterEnd
                else -> Alignment.CenterStart
            }

            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(color)
                    .padding(horizontal = 20.dp),
                contentAlignment = alignment
            ) {
                icon?.let {
                    Icon(
                        imageVector = it,
                        contentDescription = null,
                        tint = Color.White
                    )
                }
            }
        },
        enableDismissFromStartToEnd = !notification.isRead,
        enableDismissFromEndToStart = true
    ) {
        NotificationRow(
            notification = notification,
            onClick = onClick
        )
    }
}

@Composable
private fun NotificationRow(
    notification: AppNotification,
    onClick: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .background(MaterialTheme.colorScheme.surface)
            .padding(horizontal = 16.dp, vertical = 12.dp)
            .alpha(if (notification.isRead) 0.7f else 1f),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.Top
    ) {
        // Icon
        Box(
            modifier = Modifier
                .size(40.dp)
                .clip(CircleShape)
                .background(notification.type.color.copy(alpha = 0.15f)),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = notification.type.icon,
                contentDescription = null,
                tint = notification.type.color,
                modifier = Modifier.size(20.dp)
            )
        }

        // Content
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = notification.title,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = if (notification.isRead) {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    } else {
                        MaterialTheme.colorScheme.onSurface
                    },
                    modifier = Modifier.weight(1f)
                )

                if (!notification.isRead) {
                    Box(
                        modifier = Modifier
                            .size(8.dp)
                            .clip(CircleShape)
                            .background(MaterialTheme.colorScheme.primary)
                    )
                }
            }

            Text(
                text = notification.message,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )

            Text(
                text = formatTimestamp(notification.timestamp),
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

// MARK: - Empty State

@Composable
private fun EmptyState(selectedFilter: NotificationType?) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Icon(
            imageVector = Icons.Default.NotificationsOff,
            contentDescription = null,
            modifier = Modifier.size(48.dp),
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Spacer(modifier = Modifier.height(16.dp))

        Text(
            text = "No Notifications",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold
        )

        Spacer(modifier = Modifier.height(8.dp))

        Text(
            text = if (selectedFilter != null) {
                "No ${selectedFilter.displayName.lowercase()} notifications"
            } else {
                "You're all caught up!"
            },
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

// MARK: - Helpers

private fun formatTimestamp(dateTime: LocalDateTime): String {
    val now = LocalDateTime.now()
    val minutes = ChronoUnit.MINUTES.between(dateTime, now)
    val hours = ChronoUnit.HOURS.between(dateTime, now)
    val days = ChronoUnit.DAYS.between(dateTime, now)

    return when {
        minutes < 60 -> "${minutes}m ago"
        hours < 24 -> "${hours}h ago"
        days < 7 -> "${days}d ago"
        else -> dateTime.format(DateTimeFormatter.ofPattern("dd MMM"))
    }
}
