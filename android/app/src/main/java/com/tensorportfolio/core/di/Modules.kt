package com.tensorportfolio.core.di

import com.squareup.moshi.Moshi
import com.squareup.moshi.kotlin.reflect.KotlinJsonAdapterFactory
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.local.database.AppDatabase
import com.tensorportfolio.data.local.secure.BiometricAuthManager
import com.tensorportfolio.data.local.secure.SecureStorage
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.data.network.interceptors.AuthInterceptor
import com.tensorportfolio.data.network.interceptors.CertificatePinningInterceptor
import com.tensorportfolio.data.network.interceptors.RateLimitInterceptor
import com.tensorportfolio.data.network.interceptors.RetryInterceptor
import com.tensorportfolio.data.network.websocket.SubscriptionPersistence
import com.tensorportfolio.data.repositories.AuthRepositoryImpl
import com.tensorportfolio.data.repositories.BrokerRepositoryImpl
import com.tensorportfolio.data.repositories.MarketsRepositoryImpl
import com.tensorportfolio.data.repositories.OptimizationRepositoryImpl
import com.tensorportfolio.data.repositories.PortfolioRepositoryImpl
import com.tensorportfolio.data.sync.NetworkMonitor
import com.tensorportfolio.data.sync.OfflineCacheManager
import com.tensorportfolio.data.sync.SyncManager
import com.tensorportfolio.data.network.websocket.WebSocketManager
import com.tensorportfolio.domain.repositories.AuthRepository
import com.tensorportfolio.domain.repositories.BrokerRepository
import com.tensorportfolio.domain.repositories.MarketsRepository
import com.tensorportfolio.domain.repositories.OptimizationRepository
import com.tensorportfolio.domain.repositories.PortfolioRepository
import com.tensorportfolio.presentation.viewmodels.auth.AuthViewModel
import com.tensorportfolio.presentation.screens.dashboard.DashboardViewModel
import com.tensorportfolio.presentation.screens.portfolio.PortfolioViewModel
import com.tensorportfolio.presentation.screens.portfolio.HoldingDetailViewModel
import com.tensorportfolio.presentation.screens.portfolio.AddHoldingViewModel
import com.tensorportfolio.presentation.screens.trade.TradeViewModel
import com.tensorportfolio.presentation.screens.kyc.KYCViewModel
import com.tensorportfolio.presentation.screens.settings.SettingsViewModel
import com.tensorportfolio.presentation.screens.optimize.OptimizationViewModel
import com.tensorportfolio.presentation.screens.analytics.RiskAnalyticsViewModel
import com.tensorportfolio.presentation.screens.analytics.TaxCenterViewModel
import com.tensorportfolio.presentation.screens.broker.BrokerConnectionViewModel
import com.tensorportfolio.presentation.screens.markets.MarketsViewModel
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import org.koin.android.ext.koin.androidContext
import org.koin.androidx.viewmodel.dsl.viewModel
import org.koin.dsl.module
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory
import java.util.concurrent.TimeUnit

val appModule = module {
    // Secure Storage
    single { SecureStorage(androidContext()) }

    // Biometric Manager
    single { BiometricAuthManager(androidContext()) }

    // SharedPreferences
    single<android.content.SharedPreferences> {
        androidContext().getSharedPreferences(
            "tensor_portfolio_prefs",
            android.content.Context.MODE_PRIVATE
        )
    }

    // Database
    single { AppDatabase.getInstance(androidContext()) }

    // DAOs
    single { get<AppDatabase>().portfolioDao() }
    single { get<AppDatabase>().holdingDao() }
    single { get<AppDatabase>().taxLotDao() }
    single { get<AppDatabase>().notificationDao() }
    single { get<AppDatabase>().marketDataDao() }
    single { get<AppDatabase>().brokerDao() }
    single { get<AppDatabase>().syncDao() }
    single { get<AppDatabase>().priceDao() }
}

val networkModule = module {
    // Moshi
    single {
        Moshi.Builder()
            .add(KotlinJsonAdapterFactory())
            .build()
    }

    // Logging Interceptor (only in debug)
    single {
        HttpLoggingInterceptor().apply {
            level = if (com.tensorportfolio.BuildConfig.DEBUG) {
                HttpLoggingInterceptor.Level.BODY
            } else {
                HttpLoggingInterceptor.Level.NONE
            }
        }
    }

    // Auth Interceptor
    single { AuthInterceptor(get()) }

    // Certificate Pinning Interceptor
    single { CertificatePinningInterceptor() }

    // Retry Interceptor (handles network errors with exponential backoff)
    single { RetryInterceptor() }

    // Rate Limit Interceptor (handles HTTP 429 with Retry-After parsing)
    single { RateLimitInterceptor() }

    // WebSocket Subscription Persistence
    single { SubscriptionPersistence(get()) }

    // OkHttp Client
    single {
        OkHttpClient.Builder()
            .connectTimeout(Constants.Api.TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .readTimeout(Constants.Api.TIMEOUT_SECONDS, TimeUnit.SECONDS)
            .writeTimeout(Constants.Api.TIMEOUT_SECONDS, TimeUnit.SECONDS)
            // Order matters: Retry -> RateLimit -> Auth -> Logging -> CertPinning
            .addInterceptor(get<RetryInterceptor>())      // Retry on network errors
            .addInterceptor(get<RateLimitInterceptor>())  // Handle 429 rate limits
            .addInterceptor(get<AuthInterceptor>())       // Add auth token
            .addInterceptor(get<HttpLoggingInterceptor>()) // Log requests/responses
            .apply {
                // Enable certificate pinning in release builds for security
                if (!com.tensorportfolio.BuildConfig.DEBUG) {
                    addInterceptor(get<CertificatePinningInterceptor>())
                }
            }
            .build()
    }

    // Retrofit
    single {
        Retrofit.Builder()
            .baseUrl(Constants.Api.BASE_URL)
            .client(get())
            .addConverterFactory(MoshiConverterFactory.create(get()))
            .build()
    }

    // API Service
    single { get<Retrofit>().create(ApiService::class.java) }

    // WebSocket Manager
    single { WebSocketManager(get(), get(), get(), get()) }
}

val repositoryModule = module {
    single<AuthRepository> { AuthRepositoryImpl(get(), get()) }

    // Network Monitor for connectivity tracking
    single { NetworkMonitor(androidContext()) }

    // Offline Cache Manager
    single {
        OfflineCacheManager(
            context = androidContext(),
            portfolioDao = get(),
            holdingDao = get(),
            priceDao = get()
        )
    }

    // SyncManager needs to be created before PortfolioRepository
    single {
        SyncManager(
            context = androidContext(),
            syncDao = get(),
            apiService = get(),
            moshi = get(),
            holdingDao = get(),
            portfolioDao = get(),
            priceDao = get()
        )
    }

    single<PortfolioRepository> {
        PortfolioRepositoryImpl(
            apiService = get(),
            portfolioDao = get(),
            holdingDao = get(),
            taxLotDao = get(),
            marketDataDao = get(),
            syncManager = get()
        )
    }

    single<BrokerRepository> {
        BrokerRepositoryImpl(
            apiService = get(),
            brokerDao = get(),
            portfolioRepository = get()
        )
    }

    single<OptimizationRepository> {
        OptimizationRepositoryImpl(
            apiService = get(),
            moshi = get(),
            sharedPreferences = get()
        )
    }

    single<MarketsRepository> {
        MarketsRepositoryImpl(
            apiService = get()
        )
    }
}

val viewModelModule = module {
    // Auth
    viewModel { AuthViewModel(get(), get(), get()) }

    // Main screens
    viewModel { DashboardViewModel(get(), get(), get()) }  // PortfolioRepository, SharedPreferences, ApiService
    viewModel { PortfolioViewModel(get(), get()) }  // PortfolioRepository, SharedPreferences
    viewModel { HoldingDetailViewModel(get(), get()) }  // PortfolioRepository, SharedPreferences
    viewModel { AddHoldingViewModel(get<PortfolioRepository>(), get<BrokerRepository>(), get(), get()) }  // PortfolioRepository, BrokerRepository, ApiService, SharedPreferences
    viewModel { TradeViewModel(get(), get()) }  // ApiService, SharedPreferences

    // KYC
    viewModel { KYCViewModel(get()) }

    // Settings
    viewModel { SettingsViewModel(get(), get(), androidContext()) }  // ApiService, SharedPreferences, Context

    // Optimization & Analytics
    viewModel { OptimizationViewModel(get<OptimizationRepository>(), get()) }  // OptimizationRepository, SharedPreferences
    viewModel { RiskAnalyticsViewModel(get(), get()) }  // ApiService, SharedPreferences
    viewModel { TaxCenterViewModel(get(), get()) }  // ApiService, SharedPreferences

    // Broker
    viewModel { BrokerConnectionViewModel(get<BrokerRepository>()) }  // BrokerRepository

    // Markets
    viewModel { MarketsViewModel(get<MarketsRepository>()) }  // MarketsRepository
}
