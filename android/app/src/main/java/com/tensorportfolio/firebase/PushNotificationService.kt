package com.tensorportfolio.firebase

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.ActivityCompat
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.tensorportfolio.R
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import com.tensorportfolio.presentation.MainActivity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import org.koin.core.component.KoinComponent
import org.koin.core.component.inject

class TensorFirebaseMessagingService : FirebaseMessagingService(), KoinComponent {

    private val apiService: ApiService by inject()
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    companion object {
        const val CHANNEL_ID_TRADES = "trades"
        const val CHANNEL_ID_ALERTS = "price_alerts"
        const val CHANNEL_ID_GENERAL = "general"
        const val CHANNEL_ID_TAX = "tax_reminders"

        private const val NOTIFICATION_ID_TRADE = 1000
        private const val NOTIFICATION_ID_ALERT = 2000
        private const val NOTIFICATION_ID_GENERAL = 3000
        private const val NOTIFICATION_ID_TAX = 4000
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannels()
    }

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        // Register new token with backend
        serviceScope.launch {
            registerDeviceToken(token)
        }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)

        // Handle notification payload
        message.notification?.let { notification ->
            showNotification(
                title = notification.title ?: "Tensor Portfolio",
                body = notification.body ?: "",
                data = message.data
            )
        }

        // Handle data payload
        if (message.data.isNotEmpty()) {
            handleDataMessage(message.data)
        }
    }

    private fun createNotificationChannels() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

            // Trades Channel
            val tradesChannel = NotificationChannel(
                CHANNEL_ID_TRADES,
                "Trade Notifications",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Notifications for trade executions and confirmations"
                enableVibration(true)
            }

            // Price Alerts Channel
            val alertsChannel = NotificationChannel(
                CHANNEL_ID_ALERTS,
                "Price Alerts",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Notifications for price alerts and market movements"
                enableVibration(true)
            }

            // General Channel
            val generalChannel = NotificationChannel(
                CHANNEL_ID_GENERAL,
                "General",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "General app notifications"
            }

            // Tax Reminders Channel
            val taxChannel = NotificationChannel(
                CHANNEL_ID_TAX,
                "Tax Reminders",
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = "Tax deadline and filing reminders"
            }

            notificationManager.createNotificationChannels(
                listOf(tradesChannel, alertsChannel, generalChannel, taxChannel)
            )
        }
    }

    private fun handleDataMessage(data: Map<String, String>) {
        val type = data["type"] ?: return

        when (type) {
            "trade_executed" -> handleTradeNotification(data)
            "optimization_complete" -> handleOptimizationNotification(data)
            "price_alert" -> handlePriceAlertNotification(data)
            "tax_deadline" -> handleTaxDeadlineNotification(data)
        }
    }

    private fun handleTradeNotification(data: Map<String, String>) {
        val orderId = data["order_id"]
        val symbol = data["symbol"]
        val side = data["side"]
        val status = data["status"]

        val title = when (status) {
            "completed" -> "Trade Executed"
            "rejected" -> "Trade Rejected"
            else -> "Trade Update"
        }

        val body = "$side $symbol - Order ${status?.uppercase()}"

        showNotification(
            title = title,
            body = body,
            data = data,
            channelId = CHANNEL_ID_TRADES,
            notificationId = NOTIFICATION_ID_TRADE + (orderId?.hashCode() ?: 0)
        )
    }

    private fun handleOptimizationNotification(data: Map<String, String>) {
        val jobId = data["job_id"]
        val status = data["status"]

        val title = "Optimization Complete"
        val body = if (status == "completed") {
            "Your portfolio optimization is ready. Tap to view recommendations."
        } else {
            "Optimization encountered an issue. Please try again."
        }

        showNotification(
            title = title,
            body = body,
            data = data,
            channelId = CHANNEL_ID_GENERAL,
            notificationId = NOTIFICATION_ID_GENERAL + (jobId?.hashCode() ?: 0)
        )
    }

    private fun handlePriceAlertNotification(data: Map<String, String>) {
        val symbol = data["symbol"]
        val price = data["price"]
        val alertType = data["alert_type"] // "above" or "below"

        val title = "Price Alert: $symbol"
        val body = "$symbol is now at ₹$price"

        showNotification(
            title = title,
            body = body,
            data = data,
            channelId = CHANNEL_ID_ALERTS,
            notificationId = NOTIFICATION_ID_ALERT + (symbol?.hashCode() ?: 0)
        )
    }

    private fun handleTaxDeadlineNotification(data: Map<String, String>) {
        val deadline = data["deadline"]
        val daysRemaining = data["days_remaining"]

        val title = "Tax Deadline Reminder"
        val body = "$deadline is due in $daysRemaining days"

        showNotification(
            title = title,
            body = body,
            data = data,
            channelId = CHANNEL_ID_TAX,
            notificationId = NOTIFICATION_ID_TAX + (deadline?.hashCode() ?: 0)
        )
    }

    private fun showNotification(
        title: String,
        body: String,
        data: Map<String, String>,
        channelId: String = CHANNEL_ID_GENERAL,
        notificationId: Int = NOTIFICATION_ID_GENERAL
    ) {
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            data.forEach { (key, value) ->
                putExtra(key, value)
            }
        }

        val pendingIntent = PendingIntent.getActivity(
            this,
            0,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notification = NotificationCompat.Builder(this, channelId)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .build()

        if (ActivityCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            NotificationManagerCompat.from(this).notify(notificationId, notification)
        }
    }

    private suspend fun registerDeviceToken(token: String) {
        try {
            val sharedPrefs = getSharedPreferences(Constants.SharedPrefs.PREFS_NAME, Context.MODE_PRIVATE)
            val userId = sharedPrefs.getString(Constants.SharedPrefs.USER_ID, null) ?: return

            val deviceId = android.provider.Settings.Secure.getString(
                contentResolver,
                android.provider.Settings.Secure.ANDROID_ID
            )

            val appVersion = packageManager.getPackageInfo(packageName, 0).versionName

            val response = apiService.registerDevice(
                DeviceRegistrationRequest(
                    deviceToken = token,
                    platform = "android",
                    deviceId = deviceId,
                    appVersion = appVersion ?: "1.0"
                )
            )

            if (response.isSuccessful) {
                // Save token locally
                sharedPrefs.edit()
                    .putString(Constants.SharedPrefs.FCM_TOKEN, token)
                    .apply()
            }
        } catch (e: Exception) {
            // Log error
        }
    }
}

// Data classes for API
data class DeviceRegistrationRequest(
    val deviceToken: String,
    val platform: String,
    val deviceId: String,
    val appVersion: String
)

data class DeviceRegistrationResponse(
    val success: Boolean,
    val message: String?
)
