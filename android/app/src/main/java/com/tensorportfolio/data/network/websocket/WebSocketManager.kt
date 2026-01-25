package com.tensorportfolio.data.network.websocket

import android.util.Log
import com.squareup.moshi.Moshi
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.local.secure.SecureStorage
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import okhttp3.*
import java.math.BigDecimal
import java.util.concurrent.TimeUnit

/**
 * Real-time price update from WebSocket.
 */
data class PriceUpdate(
    val symbol: String,
    val currentPrice: BigDecimal,
    val dayChange: BigDecimal?,
    val dayChangePercent: BigDecimal?,
    val volume: Long?,
    val timestamp: Long
)

/**
 * Portfolio update from WebSocket.
 */
data class PortfolioUpdate(
    val portfolioId: String,
    val totalValue: BigDecimal,
    val totalPnl: BigDecimal,
    val totalPnlPercent: BigDecimal,
    val timestamp: Long
)

/**
 * Notification from WebSocket.
 */
data class NotificationUpdate(
    val id: String,
    val title: String,
    val body: String,
    val type: String,
    val data: Map<String, String>?,
    val timestamp: Long
)

/**
 * WebSocket message types.
 */
sealed class WebSocketMessage {
    data class Subscribe(val channel: String, val data: Map<String, String>? = null) : WebSocketMessage()
    data class Unsubscribe(val channel: String) : WebSocketMessage()
    data class Price(val update: PriceUpdate) : WebSocketMessage()
    data class Portfolio(val update: PortfolioUpdate) : WebSocketMessage()
    data class Notification(val update: NotificationUpdate) : WebSocketMessage()
    data class Error(val message: String) : WebSocketMessage()
    data object Connected : WebSocketMessage()
    data object Disconnected : WebSocketMessage()
    data object Heartbeat : WebSocketMessage()
}

/**
 * Connection state for WebSocket.
 */
enum class ConnectionState {
    DISCONNECTED,
    CONNECTING,
    CONNECTED,
    RECONNECTING
}

/**
 * Manages WebSocket connection for real-time updates.
 *
 * Supports:
 * - Price updates for subscribed symbols
 * - Portfolio value updates
 * - Notification events
 *
 * Message Protocol:
 * ```json
 * // Subscribe to price updates
 * {"action": "subscribe", "data": {"channel": "prices:RELIANCE"}}
 *
 * // Subscribe to portfolio updates
 * {"action": "subscribe", "data": {"channel": "portfolio:UUID"}}
 *
 * // Heartbeat
 * {"action": "heartbeat"}
 *
 * // Unsubscribe
 * {"action": "unsubscribe", "data": {"channel": "prices:RELIANCE"}}
 * ```
 */
class WebSocketManager(
    private val okHttpClient: OkHttpClient,
    private val secureStorage: SecureStorage,
    private val moshi: Moshi,
    private val subscriptionPersistence: SubscriptionPersistence
) {
    companion object {
        private const val TAG = "WebSocketManager"
        private const val HEARTBEAT_INTERVAL_MS = 30000L // 30 seconds
    }

    private var webSocket: WebSocket? = null
    private var reconnectAttempts = 0
    private var reconnectJob: Job? = null
    private var heartbeatJob: Job? = null
    private val coroutineScope = CoroutineScope(Dispatchers.IO + SupervisorJob())

    private val _connectionState = MutableStateFlow(ConnectionState.DISCONNECTED)
    val connectionState: StateFlow<ConnectionState> = _connectionState.asStateFlow()

    private val _priceUpdates = MutableSharedFlow<PriceUpdate>(replay = 0, extraBufferCapacity = 100)
    val priceUpdates: SharedFlow<PriceUpdate> = _priceUpdates.asSharedFlow()

    private val _portfolioUpdates = MutableSharedFlow<PortfolioUpdate>(replay = 0, extraBufferCapacity = 10)
    val portfolioUpdates: SharedFlow<PortfolioUpdate> = _portfolioUpdates.asSharedFlow()

    private val _notificationUpdates = MutableSharedFlow<NotificationUpdate>(replay = 0, extraBufferCapacity = 20)
    val notificationUpdates: SharedFlow<NotificationUpdate> = _notificationUpdates.asSharedFlow()

    private val _messages = MutableSharedFlow<WebSocketMessage>(replay = 0, extraBufferCapacity = 50)
    val messages: SharedFlow<WebSocketMessage> = _messages.asSharedFlow()

    private val subscribedChannels = mutableSetOf<String>()

    /**
     * Connect to the WebSocket server.
     * Authentication is handled via JWT token in query parameter.
     */
    fun connect() {
        if (_connectionState.value == ConnectionState.CONNECTED ||
            _connectionState.value == ConnectionState.CONNECTING
        ) {
            return
        }

        _connectionState.value = ConnectionState.CONNECTING

        val token = secureStorage.getAccessToken()
        if (token.isNullOrEmpty()) {
            Log.w(TAG, "No auth token available, cannot connect")
            _connectionState.value = ConnectionState.DISCONNECTED
            return
        }

        // Build WebSocket URL with token as query parameter
        val wsUrl = "${Constants.Api.WS_URL}?token=$token"

        val request = Request.Builder()
            .url(wsUrl)
            .build()

        webSocket = okHttpClient.newWebSocket(request, createWebSocketListener())
    }

    /**
     * Disconnect from the WebSocket server.
     */
    fun disconnect() {
        reconnectJob?.cancel()
        reconnectJob = null
        heartbeatJob?.cancel()
        heartbeatJob = null
        reconnectAttempts = 0

        webSocket?.close(1000, "Client disconnect")
        webSocket = null
        subscribedChannels.clear()

        _connectionState.value = ConnectionState.DISCONNECTED
        coroutineScope.launch {
            _messages.emit(WebSocketMessage.Disconnected)
        }
    }

    /**
     * Subscribe to price updates for symbols.
     *
     * @param symbols List of stock symbols (e.g., ["RELIANCE", "TCS", "INFY"])
     */
    fun subscribePrices(symbols: List<String>) {
        val newChannels = symbols.map { "prices:$it" }.filter { it !in subscribedChannels }
        if (newChannels.isEmpty()) return

        subscribedChannels.addAll(newChannels)
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            newChannels.forEach { channel ->
                sendSubscribe(channel)
            }
        } else if (_connectionState.value == ConnectionState.DISCONNECTED) {
            connect()
        }
    }

    /**
     * Subscribe to portfolio updates.
     *
     * @param portfolioId The UUID of the portfolio to monitor
     */
    fun subscribePortfolio(portfolioId: String) {
        val channel = "portfolio:$portfolioId"
        if (channel in subscribedChannels) return

        subscribedChannels.add(channel)
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendSubscribe(channel)
        } else if (_connectionState.value == ConnectionState.DISCONNECTED) {
            connect()
        }
    }

    /**
     * Subscribe to notifications for the current user.
     *
     * @param userId The user ID to receive notifications for
     */
    fun subscribeNotifications(userId: String) {
        val channel = "notifications:$userId"
        if (channel in subscribedChannels) return

        subscribedChannels.add(channel)
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendSubscribe(channel)
        } else if (_connectionState.value == ConnectionState.DISCONNECTED) {
            connect()
        }
    }

    /**
     * Unsubscribe from notifications.
     */
    fun unsubscribeNotifications(userId: String) {
        val channel = "notifications:$userId"
        if (channel !in subscribedChannels) return

        subscribedChannels.remove(channel)
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendUnsubscribe(channel)
        }

        if (subscribedChannels.isEmpty()) {
            disconnect()
        }
    }

    /**
     * Unsubscribe from price updates for symbols.
     */
    fun unsubscribePrices(symbols: List<String>) {
        val channelsToRemove = symbols.map { "prices:$it" }.filter { it in subscribedChannels }
        if (channelsToRemove.isEmpty()) return

        subscribedChannels.removeAll(channelsToRemove.toSet())
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            channelsToRemove.forEach { channel ->
                sendUnsubscribe(channel)
            }
        }

        if (subscribedChannels.isEmpty()) {
            disconnect()
        }
    }

    /**
     * Unsubscribe from portfolio updates.
     */
    fun unsubscribePortfolio(portfolioId: String) {
        val channel = "portfolio:$portfolioId"
        if (channel !in subscribedChannels) return

        subscribedChannels.remove(channel)
        subscriptionPersistence.saveSubscriptions(subscribedChannels)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendUnsubscribe(channel)
        }

        if (subscribedChannels.isEmpty()) {
            disconnect()
        }
    }

    /**
     * Send a subscribe message to the server.
     * Format: {"action": "subscribe", "data": {"channel": "prices:RELIANCE"}}
     */
    private fun sendSubscribe(channel: String) {
        val message = """{"action":"subscribe","data":{"channel":"$channel"}}"""
        webSocket?.send(message)
        Log.d(TAG, "Subscribed to channel: $channel")
    }

    /**
     * Send an unsubscribe message to the server.
     * Format: {"action": "unsubscribe", "data": {"channel": "prices:RELIANCE"}}
     */
    private fun sendUnsubscribe(channel: String) {
        val message = """{"action":"unsubscribe","data":{"channel":"$channel"}}"""
        webSocket?.send(message)
        Log.d(TAG, "Unsubscribed from channel: $channel")
    }

    /**
     * Send heartbeat to keep connection alive.
     * Format: {"action": "heartbeat"}
     */
    private fun sendHeartbeat() {
        val message = """{"action":"heartbeat"}"""
        webSocket?.send(message)
    }

    /**
     * Start the heartbeat timer.
     */
    private fun startHeartbeat() {
        heartbeatJob?.cancel()
        heartbeatJob = coroutineScope.launch {
            while (isActive && _connectionState.value == ConnectionState.CONNECTED) {
                delay(HEARTBEAT_INTERVAL_MS)
                if (_connectionState.value == ConnectionState.CONNECTED) {
                    sendHeartbeat()
                }
            }
        }
    }

    private fun createWebSocketListener(): WebSocketListener {
        return object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                Log.d(TAG, "WebSocket connected")
                reconnectAttempts = 0
                _connectionState.value = ConnectionState.CONNECTED

                coroutineScope.launch {
                    _messages.emit(WebSocketMessage.Connected)
                }

                // Start heartbeat
                startHeartbeat()

                // Restore persisted subscriptions on reconnect (e.g., after app restart)
                val persistedChannels = subscriptionPersistence.loadSubscriptions()
                if (persistedChannels.isNotEmpty()) {
                    subscribedChannels.addAll(persistedChannels)
                    Log.d(TAG, "Restored ${persistedChannels.size} persisted subscriptions")
                }

                // Re-subscribe to any pending channels
                if (subscribedChannels.isNotEmpty()) {
                    subscribedChannels.forEach { channel ->
                        sendSubscribe(channel)
                    }
                }
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                try {
                    parseAndEmitMessage(text)
                } catch (e: Exception) {
                    Log.e(TAG, "Error parsing message: $text", e)
                }
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                Log.d(TAG, "WebSocket closing: $code - $reason")
                webSocket.close(1000, null)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                Log.d(TAG, "WebSocket closed: $code - $reason")
                heartbeatJob?.cancel()
                _connectionState.value = ConnectionState.DISCONNECTED

                coroutineScope.launch {
                    _messages.emit(WebSocketMessage.Disconnected)
                }

                // Attempt reconnect if not intentional close
                if (code != 1000 && subscribedChannels.isNotEmpty()) {
                    scheduleReconnect()
                }
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.e(TAG, "WebSocket failure", t)
                heartbeatJob?.cancel()
                _connectionState.value = ConnectionState.DISCONNECTED

                coroutineScope.launch {
                    _messages.emit(WebSocketMessage.Error(t.message ?: "Connection failed"))
                }

                // Attempt reconnect
                if (subscribedChannels.isNotEmpty()) {
                    scheduleReconnect()
                }
            }
        }
    }

    /**
     * Parse incoming WebSocket message and emit appropriate event.
     *
     * Expected message formats:
     * - Price: {"type":"price","data":{"symbol":"RELIANCE","price":2450.50,"change":12.30,"changePercent":0.5,"volume":1234567}}
     * - Portfolio: {"type":"portfolio","data":{"portfolioId":"uuid","totalValue":100000,"totalPnl":5000,"totalPnlPercent":5.0}}
     * - Error: {"type":"error","message":"Error description"}
     * - Heartbeat ack: {"type":"heartbeat"}
     */
    private fun parseAndEmitMessage(text: String) {
        try {
            val jsonAdapter = moshi.adapter(Map::class.java)
            val map = jsonAdapter.fromJson(text) as? Map<String, Any> ?: return

            when (map["type"]) {
                "price" -> {
                    val data = map["data"] as? Map<String, Any> ?: return
                    val priceUpdate = PriceUpdate(
                        symbol = data["symbol"] as? String ?: return,
                        currentPrice = (data["price"] as? Number)?.let { BigDecimal(it.toString()) }
                            ?: return,
                        dayChange = (data["change"] as? Number)?.let { BigDecimal(it.toString()) },
                        dayChangePercent = (data["changePercent"] as? Number)?.let {
                            BigDecimal(it.toString())
                        },
                        volume = (data["volume"] as? Number)?.toLong(),
                        timestamp = (data["timestamp"] as? Number)?.toLong()
                            ?: System.currentTimeMillis()
                    )

                    coroutineScope.launch {
                        _priceUpdates.emit(priceUpdate)
                        _messages.emit(WebSocketMessage.Price(priceUpdate))
                    }
                }

                "portfolio" -> {
                    val data = map["data"] as? Map<String, Any> ?: return
                    val portfolioUpdate = PortfolioUpdate(
                        portfolioId = data["portfolioId"] as? String ?: return,
                        totalValue = (data["totalValue"] as? Number)?.let { BigDecimal(it.toString()) }
                            ?: return,
                        totalPnl = (data["totalPnl"] as? Number)?.let { BigDecimal(it.toString()) }
                            ?: BigDecimal.ZERO,
                        totalPnlPercent = (data["totalPnlPercent"] as? Number)?.let {
                            BigDecimal(it.toString())
                        } ?: BigDecimal.ZERO,
                        timestamp = (data["timestamp"] as? Number)?.toLong()
                            ?: System.currentTimeMillis()
                    )

                    coroutineScope.launch {
                        _portfolioUpdates.emit(portfolioUpdate)
                        _messages.emit(WebSocketMessage.Portfolio(portfolioUpdate))
                    }
                }

                "notification" -> {
                    val data = map["data"] as? Map<String, Any> ?: return
                    val notificationUpdate = NotificationUpdate(
                        id = data["id"] as? String ?: return,
                        title = data["title"] as? String ?: "",
                        body = data["body"] as? String ?: "",
                        type = data["type"] as? String ?: "general",
                        data = (data["data"] as? Map<*, *>)?.mapNotNull { (k, v) ->
                            if (k is String && v is String) k to v else null
                        }?.toMap(),
                        timestamp = (data["timestamp"] as? Number)?.toLong()
                            ?: System.currentTimeMillis()
                    )

                    coroutineScope.launch {
                        _notificationUpdates.emit(notificationUpdate)
                        _messages.emit(WebSocketMessage.Notification(notificationUpdate))
                    }
                }

                "error" -> {
                    val errorMessage = map["message"] as? String ?: "Unknown error"
                    coroutineScope.launch {
                        _messages.emit(WebSocketMessage.Error(errorMessage))
                    }
                }

                "heartbeat" -> {
                    // Heartbeat acknowledged
                    coroutineScope.launch {
                        _messages.emit(WebSocketMessage.Heartbeat)
                    }
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error parsing WebSocket message", e)
        }
    }

    private fun scheduleReconnect() {
        if (reconnectAttempts >= Constants.Api.WS_RECONNECT_MAX_ATTEMPTS) {
            Log.w(TAG, "Max reconnect attempts reached")
            return
        }

        reconnectJob?.cancel()
        reconnectJob = coroutineScope.launch {
            _connectionState.value = ConnectionState.RECONNECTING

            // Exponential backoff
            val backoffMs = minOf(
                Constants.Api.WS_RECONNECT_INITIAL_DELAY_MS * (1 shl reconnectAttempts),
                30000L // Max 30 seconds
            )
            reconnectAttempts++

            Log.d(TAG, "Reconnecting in ${backoffMs}ms (attempt $reconnectAttempts)")
            delay(backoffMs)

            if (isActive) {
                connect()
            }
        }
    }

    /**
     * Clean up resources.
     */
    fun cleanup() {
        disconnect()
        coroutineScope.cancel()
    }
}
