package com.tensorportfolio

import android.app.Application
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import com.tensorportfolio.core.di.appModule
import com.tensorportfolio.core.di.networkModule
import com.tensorportfolio.core.di.repositoryModule
import com.tensorportfolio.core.di.viewModelModule
import com.tensorportfolio.data.sync.NetworkMonitor
import com.tensorportfolio.data.sync.SyncManager
import com.tensorportfolio.data.sync.SyncWorker
import com.tensorportfolio.widget.WidgetUpdateWorker
import org.koin.android.ext.android.inject
import org.koin.android.ext.koin.androidContext
import org.koin.android.ext.koin.androidLogger
import org.koin.core.context.startKoin
import org.koin.core.logger.Level

class TensorPortfolioApp : Application() {

    private val syncManager: SyncManager by inject()
    private val networkMonitor: NetworkMonitor by inject()

    override fun onCreate() {
        super.onCreate()

        // Initialize Koin for dependency injection
        startKoin {
            androidLogger(if (BuildConfig.DEBUG) Level.DEBUG else Level.NONE)
            androidContext(this@TensorPortfolioApp)
            modules(
                appModule,
                networkModule,
                repositoryModule,
                viewModelModule
            )
        }

        // Initialize Firebase
        // FirebaseApp.initializeApp(this)

        // Start network monitoring
        networkMonitor.startMonitoring()

        // Register SyncManager lifecycle callbacks
        setupSyncManager()

        // Schedule WorkManager-based background sync (more reliable for background)
        SyncWorker.schedulePeriodicSync(this)

        // Schedule periodic widget updates
        WidgetUpdateWorker.schedulePeriodicUpdates(this)
    }

    private fun setupSyncManager() {
        // Register network callback to sync when connectivity is restored
        syncManager.registerNetworkCallback()

        // Schedule periodic sync (every 15 minutes) - coroutine-based for foreground
        syncManager.schedulePeriodicSync(intervalMinutes = 15)

        // Observe app lifecycle to manage sync
        ProcessLifecycleOwner.get().lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStart(owner: LifecycleOwner) {
                // App came to foreground - request immediate sync
                syncManager.requestImmediateSync()
                // Also trigger WorkManager sync
                SyncWorker.triggerImmediateSync(this@TensorPortfolioApp)
            }

            override fun onStop(owner: LifecycleOwner) {
                // App went to background - nothing special needed
            }
        })
    }

    override fun onTerminate() {
        super.onTerminate()
        // Clean up resources
        syncManager.cleanup()
        networkMonitor.stopMonitoring()
    }
}
