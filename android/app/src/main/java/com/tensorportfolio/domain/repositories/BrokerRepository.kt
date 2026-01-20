package com.tensorportfolio.domain.repositories

import com.tensorportfolio.data.network.BrokerAuthCallbackResponse
import com.tensorportfolio.data.network.BrokerAuthUrlResponse
import com.tensorportfolio.data.network.GrowwImportResponse
import com.tensorportfolio.data.network.SyncResponse
import kotlinx.coroutines.flow.Flow

/**
 * Data class representing a connected broker.
 */
data class ConnectedBroker(
    val id: String,
    val type: String,
    val isActive: Boolean,
    val lastSync: String? = null,
    val holdingsCount: Int = 0
)

/**
 * Repository interface for broker operations.
 */
interface BrokerRepository {
    /**
     * Get list of connected brokers.
     * Returns cached data first, then refreshes from network.
     */
    suspend fun getConnectedBrokers(): Result<List<ConnectedBroker>>

    /**
     * Observe connected brokers as a reactive Flow.
     * Emits updates whenever the cached data changes.
     */
    fun observeConnectedBrokers(): Flow<List<ConnectedBroker>>

    /**
     * Initiate OAuth connection with a broker.
     * Returns the authorization URL to redirect the user to.
     */
    suspend fun connectBroker(type: String): Result<BrokerAuthUrlResponse>

    /**
     * Exchange OAuth authorization code for access token.
     * Called after user completes the OAuth flow.
     */
    suspend fun exchangeAuthCode(
        broker: String,
        code: String,
        state: String?
    ): Result<BrokerAuthCallbackResponse>

    /**
     * Disconnect a broker.
     */
    suspend fun disconnectBroker(type: String): Result<Unit>

    /**
     * Sync holdings from a connected broker.
     * After sync, refreshes the local holdings cache.
     */
    suspend fun syncBrokerHoldings(
        broker: String,
        portfolioId: String
    ): Result<SyncResponse>

    /**
     * Import holdings from Groww CSV export.
     */
    suspend fun importGrowwCSV(
        portfolioId: String,
        csvContent: String
    ): Result<GrowwImportResponse>

    /**
     * Force refresh broker connections from network.
     */
    suspend fun refreshBrokers(): Result<List<ConnectedBroker>>
}
