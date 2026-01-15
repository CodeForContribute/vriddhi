package com.tensorportfolio

import android.app.Application
import com.tensorportfolio.core.di.appModule
import com.tensorportfolio.core.di.networkModule
import com.tensorportfolio.core.di.repositoryModule
import com.tensorportfolio.core.di.viewModelModule
import org.koin.android.ext.koin.androidContext
import org.koin.android.ext.koin.androidLogger
import org.koin.core.context.startKoin
import org.koin.core.logger.Level

class TensorPortfolioApp : Application() {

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
    }
}
