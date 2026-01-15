package com.tensorportfolio.core.performance

import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.*
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map

/**
 * Lazy loading utilities for efficient list rendering and pagination.
 */

/**
 * Observes when the user scrolls near the end of a list for infinite scrolling.
 *
 * @param buffer Number of items from the end to trigger load more
 * @param onLoadMore Callback when more items should be loaded
 */
@Composable
fun LazyListState.OnBottomReached(
    buffer: Int = 3,
    onLoadMore: () -> Unit
) {
    val shouldLoadMore = remember {
        derivedStateOf {
            val lastVisibleItem = layoutInfo.visibleItemsInfo.lastOrNull()
                ?: return@derivedStateOf false

            lastVisibleItem.index >= layoutInfo.totalItemsCount - buffer
        }
    }

    LaunchedEffect(shouldLoadMore) {
        snapshotFlow { shouldLoadMore.value }
            .distinctUntilChanged()
            .collect { shouldLoad ->
                if (shouldLoad) onLoadMore()
            }
    }
}

/**
 * Tracks whether the list is currently scrolling
 */
@Composable
fun LazyListState.isScrollingUp(): Boolean {
    var previousIndex by remember { mutableIntStateOf(firstVisibleItemIndex) }
    var previousScrollOffset by remember { mutableIntStateOf(firstVisibleItemScrollOffset) }

    return remember {
        derivedStateOf {
            if (previousIndex != firstVisibleItemIndex) {
                previousIndex > firstVisibleItemIndex
            } else {
                previousScrollOffset >= firstVisibleItemScrollOffset
            }.also {
                previousIndex = firstVisibleItemIndex
                previousScrollOffset = firstVisibleItemScrollOffset
            }
        }
    }.value
}

/**
 * Pagination state for managing paginated API calls
 */
data class PaginationState<T>(
    val items: List<T> = emptyList(),
    val isLoading: Boolean = false,
    val isLoadingMore: Boolean = false,
    val hasMorePages: Boolean = true,
    val currentPage: Int = 1,
    val error: String? = null
) {
    val isEmpty: Boolean get() = items.isEmpty() && !isLoading
    val canLoadMore: Boolean get() = hasMorePages && !isLoading && !isLoadingMore
}

/**
 * Page size constants for different data types
 */
object PageSizes {
    const val HOLDINGS = 20
    const val NOTIFICATIONS = 25
    const val TRANSACTIONS = 30
    const val TRADE_HISTORY = 50
}

/**
 * Debounce utility for search and scroll events
 */
class Debouncer(
    private val delayMs: Long = 300L
) {
    private var lastExecutionTime = 0L

    fun shouldExecute(): Boolean {
        val currentTime = System.currentTimeMillis()
        return if (currentTime - lastExecutionTime >= delayMs) {
            lastExecutionTime = currentTime
            true
        } else {
            false
        }
    }
}

/**
 * Remember a debounced value that only updates after a delay
 */
@Composable
fun <T> rememberDebouncedValue(
    value: T,
    delayMs: Long = 300L
): State<T> {
    val debouncedValue = remember { mutableStateOf(value) }

    LaunchedEffect(value) {
        kotlinx.coroutines.delay(delayMs)
        debouncedValue.value = value
    }

    return debouncedValue
}
