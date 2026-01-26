package com.tensorportfolio.data.repositories

import com.tensorportfolio.data.local.database.dao.BrokerDao
import com.tensorportfolio.data.local.database.entities.CachedBroker
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.BrokerAuthCallbackResponse
import com.tensorportfolio.data.network.BrokerAuthUrlResponse
import com.tensorportfolio.data.network.GrowwImportResponse
import com.tensorportfolio.data.network.SyncResponse
import com.tensorportfolio.domain.repositories.BrokerRepository
import com.tensorportfolio.domain.repositories.ConnectedBroker
import com.tensorportfolio.domain.repositories.PortfolioRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import java.time.Duration
import java.time.Instant

class BrokerRepositoryImpl(
    private val apiService: ApiService,
    private val brokerDao: BrokerDao,
    private val portfolioRepository: PortfolioRepository
) : BrokerRepository {

    private val cacheConfig = CacheConfig(
        maxAge = Duration.ofMinutes(5),
        staleWhileRevalidate = Duration.ofMinutes(30),
        serveStaleOnError = true
    )

    override suspend fun getConnectedBrokers(): Result<List<ConnectedBroker>> {
        return cacheFirst(
            getCached = {
                val cached = brokerDao.getAll()
                cached.takeIf { it.isNotEmpty() }?.map { it.toDomain() }
            },
            getFromNetwork = {
                val response = apiService.getBrokerConnections()
                if (response.isSuccessful && response.body() != null) {
                    response.body()!!.map { brokerConnection ->
                        ConnectedBroker(
                            id = brokerConnection.brokerType,
                            type = brokerConnection.brokerType,
                            isActive = brokerConnection.isConnected,
                            lastSync = brokerConnection.connectedAt,
                            holdingsCount = 0 // Not available in connection response
                        )
                    }
                } else {
                    throw Exception(response.errorBody()?.string() ?: "Failed to get brokers")
                }
            },
            saveToCache = { brokers ->
                brokerDao.insertAll(brokers.map { it.toCached() })
            },
            getCacheTimestamp = {
                brokerDao.getAll().firstOrNull()?.cachedAt
            },
            config = cacheConfig
        )
    }

    override fun observeConnectedBrokers(): Flow<List<ConnectedBroker>> {
        return brokerDao.observeConnected().map { cached ->
            cached.map { it.toDomain() }
        }
    }

    override suspend fun connectBroker(type: String): Result<BrokerAuthUrlResponse> {
        return try {
            val response = apiService.connectBroker(type)
            if (response.isSuccessful && response.body() != null) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to connect broker"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun exchangeAuthCode(
        broker: String,
        code: String,
        state: String?
    ): Result<BrokerAuthCallbackResponse> {
        return try {
            val response = apiService.exchangeBrokerAuthCode(broker, code, state)
            if (response.isSuccessful && response.body() != null) {
                // Refresh broker connections after successful auth
                refreshBrokers()
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to exchange auth code"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun disconnectBroker(type: String): Result<Unit> {
        return try {
            val response = apiService.disconnectBroker(type)
            if (response.isSuccessful) {
                // Update local cache
                brokerDao.disconnect(type)
                Result.success(Unit)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to disconnect broker"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun syncBrokerHoldings(
        broker: String,
        portfolioId: String
    ): Result<SyncResponse> {
        return try {
            val response = apiService.syncBrokerHoldings(broker, portfolioId)
            if (response.isSuccessful && response.body() != null) {
                val syncResponse = response.body()!!

                // Update broker sync info
                brokerDao.updateSyncInfo(
                    type = broker,
                    lastSync = Instant.now().toString(),
                    holdingsCount = syncResponse.holdingsSynced
                )

                // Refresh holdings from network
                portfolioRepository.refreshHoldings(portfolioId)

                Result.success(syncResponse)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Sync failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun importGrowwCSV(
        portfolioId: String,
        csvContent: String
    ): Result<GrowwImportResponse> {
        return try {
            val response = apiService.importGrowwCSV(portfolioId, csvContent)
            if (response.isSuccessful && response.body() != null) {
                val importResponse = response.body()!!

                // Update broker info
                val cachedBroker = CachedBroker(
                    id = "groww",
                    brokerType = "groww",
                    isConnected = true,
                    lastSync = Instant.now().toString(),
                    holdingsCount = importResponse.holdingsImported
                )
                brokerDao.insert(cachedBroker)

                // Refresh holdings
                portfolioRepository.refreshHoldings(portfolioId)

                Result.success(importResponse)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Import failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    override suspend fun refreshBrokers(): Result<List<ConnectedBroker>> {
        return try {
            val response = apiService.getBrokerConnections()
            if (response.isSuccessful && response.body() != null) {
                val brokers = response.body()!!.map { brokerConnection ->
                    ConnectedBroker(
                        id = brokerConnection.brokerType,
                        type = brokerConnection.brokerType,
                        isActive = brokerConnection.isConnected,
                        lastSync = brokerConnection.connectedAt,
                        holdingsCount = 0
                    )
                }
                brokerDao.insertAll(brokers.map { it.toCached() })
                Result.success(brokers)
            } else {
                Result.failure(Exception(response.errorBody()?.string() ?: "Failed to refresh brokers"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    // Extension functions for mapping
    private fun CachedBroker.toDomain(): ConnectedBroker = ConnectedBroker(
        id = this.id,
        type = this.brokerType,
        isActive = this.isConnected,
        lastSync = this.lastSync,
        holdingsCount = this.holdingsCount
    )

    private fun ConnectedBroker.toCached(): CachedBroker = CachedBroker(
        id = this.id,
        brokerType = this.type,
        isConnected = this.isActive,
        lastSync = this.lastSync,
        holdingsCount = this.holdingsCount,
        cachedAt = Instant.now()
    )
}
