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
 * WebSocket message types.
 */
sealed class WebSocketMessage {
    data class Subscribe(val symbols: List<String>) : WebSocketMessage()
    data class Unsubscribe(val symbols: List<String>) : WebSocketMessage()
    data class Price(val update: PriceUpdate) : WebSocketMessage()
    data class Error(val message: String) : WebSocketMessage()
    data object Connected : WebSocketMessage()
    data object Disconnected : WebSocketMessage()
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
 * Manages WebSocket connection for real-time price updates.
 */
class WebSocketManager(
    private val okHttpClient: OkHttpClient,
    private val secureStorage: SecureStorage,
    private val moshi: Moshi
) {
    companion object {
        private const val TAG = "WebSocketManager"
        private const val WS_URL = "wss://api.tensorportfolio.com/ws/prices"
        private const val MAX_RECONNECT_ATTEMPTS = 5
        private const val INITIAL_BACKOFF_MS = 1000L
        private const val MAX_BACKOFF_MS = 30000L
    }

    private var webSocket: WebSocket? = null
    private var reconnectAttempts = 0
    private var reconnectJob: Job? = null
    private val coroutineScope = CoroutineScope(Dispatchers.IO + SupervisorJob())

    private val _connectionState = MutableStateFlow(ConnectionState.DISCONNECTED)
    val connectionState: StateFlow<ConnectionState> = _connectionState.asStateFlow()

    private val _priceUpdates = MutableSharedFlow<PriceUpdate>(replay = 0, extraBufferCapacity = 100)
    val priceUpdates: SharedFlow<PriceUpdate> = _priceUpdates.asSharedFlow()

    private val _messages = MutableSharedFlow<WebSocketMessage>(replay = 0, extraBufferCapacity = 50)
    val messages: SharedFlow<WebSocketMessage> = _messages.asSharedFlow()

    private val subscribedSymbols = mutableSetOf<String>()

    /**
     * Connect to the WebSocket server.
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

        val request = Request.Builder()
            .url(WS_URL)
            .addHeader("Authorization", "Bearer $token")
            .build()

        webSocket = okHttpClient.newWebSocket(request, createWebSocketListener())
    }

    /**
     * Disconnect from the WebSocket server.
     */
    fun disconnect() {
        reconnectJob?.cancel()
        reconnectJob = null
        reconnectAttempts = 0

        webSocket?.close(1000, "Client disconnect")
        webSocket = null
        subscribedSymbols.clear()

        _connectionState.value = ConnectionState.DISCONNECTED
        coroutineScope.launch {
            _messages.emit(WebSocketMessage.Disconnected)
        }
    }

    /**
     * Subscribe to price updates for symbols.
     */
    fun subscribe(symbols: List<String>) {
        val newSymbols = symbols.filter { it !in subscribedSymbols }
        if (newSymbols.isEmpty()) return

        subscribedSymbols.addAll(newSymbols)

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendSubscribe(newSymbols)
        } else if (_connectionState.value == ConnectionState.DISCONNECTED) {
            // Auto-connect when subscribing
            connect()
        }
    }

    /**
     * Unsubscribe from price updates for symbols.
     */
    fun unsubscribe(symbols: List<String>) {
        val toUnsubscribe = symbols.filter { it in subscribedSymbols }
        if (toUnsubscribe.isEmpty()) return

        subscribedSymbols.removeAll(toUnsubscribe.toSet())

        if (_connectionState.value == ConnectionState.CONNECTED) {
            sendUnsubscribe(toUnsubscribe)
        }

        // Disconnect if no more subscriptions
        if (subscribedSymbols.isEmpty()) {
            disconnect()
        }
    }

    private fun sendSubscribe(symbols: List<String>) {
        val message = """{"action":"subscribe","symbols":${symbols.map { "\"$it\"" }}}"""
        webSocket?.send(message)
    }

    private fun sendUnsubscribe(symbols: List<String>) {
        val message = """{"action":"unsubscribe","symbols":${symbols.map { "\"$it\"" }}}"""
        webSocket?.send(message)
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

                // Re-subscribe to any pending symbols
                if (subscribedSymbols.isNotEmpty()) {
                    sendSubscribe(subscribedSymbols.toList())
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
                _connectionState.value = ConnectionState.DISCONNECTED

                coroutineScope.launch {
                    _messages.emit(WebSocketMessage.Disconnected)
                }

                // Attempt reconnect if not intentional close
                if (code != 1000 && subscribedSymbols.isNotEmpty()) {
                    scheduleReconnect()
                }
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.e(TAG, "WebSocket failure", t)
                _connectionState.value = ConnectionState.DISCONNECTED

                coroutineScope.launch {
                    _messages.emit(WebSocketMessage.Error(t.message ?: "Connection failed"))
                }

                // Attempt reconnect
                if (subscribedSymbols.isNotEmpty()) {
                    scheduleReconnect()
                }
            }
        }
    }

    private fun parseAndEmitMessage(text: String) {
        // Parse the incoming message
        // Expected format: {"type":"price","symbol":"RELIANCE","price":2450.50,"change":12.30,"changePercent":0.5,"volume":1234567,"timestamp":1234567890}

        try {
            val jsonAdapter = moshi.adapter(Map::class.java)
            val map = jsonAdapter.fromJson(text) as? Map<String, Any> ?: return

            when (map["type"]) {
                "price" -> {
                    val priceUpdate = PriceUpdate(
                        symbol = map["symbol"] as? String ?: return,
                        currentPrice = (map["price"] as? Number)?.let { BigDecimal(it.toString()) }
                            ?: return,
                        dayChange = (map["change"] as? Number)?.let { BigDecimal(it.toString()) },
                        dayChangePercent = (map["changePercent"] as? Number)?.let {
                            BigDecimal(
                                it.toString()
                            )
                        },
                        volume = (map["volume"] as? Number)?.toLong(),
                        timestamp = (map["timestamp"] as? Number)?.toLong()
                            ?: System.currentTimeMillis()
                    )

                    coroutineScope.launch {
                        _priceUpdates.emit(priceUpdate)
                        _messages.emit(WebSocketMessage.Price(priceUpdate))
                    }
                }

                "error" -> {
                    val errorMessage = map["message"] as? String ?: "Unknown error"
                    coroutineScope.launch {
                        _messages.emit(WebSocketMessage.Error(errorMessage))
                    }
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error parsing WebSocket message", e)
        }
    }

    private fun scheduleReconnect() {
        if (reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
            Log.w(TAG, "Max reconnect attempts reached")
            return
        }

        reconnectJob?.cancel()
        reconnectJob = coroutineScope.launch {
            _connectionState.value = ConnectionState.RECONNECTING

            // Exponential backoff
            val backoffMs = minOf(
                INITIAL_BACKOFF_MS * (1 shl reconnectAttempts),
                MAX_BACKOFF_MS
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
