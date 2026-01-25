package com.tensorportfolio.widget

import android.content.Context
import android.content.Intent
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver

/**
 * Receiver for the Portfolio Widget.
 *
 * Handles widget updates and broadcasts.
 */
class PortfolioWidgetReceiver : GlanceAppWidgetReceiver() {

    override val glanceAppWidget: GlanceAppWidget = PortfolioWidget()

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)

        // Handle custom actions
        when (intent.action) {
            ACTION_REFRESH_WIDGET -> {
                // Trigger a widget refresh
                // The widget will reload data from SharedPreferences
            }
        }
    }

    companion object {
        const val ACTION_REFRESH_WIDGET = "com.tensorportfolio.widget.ACTION_REFRESH"

        /**
         * Send a broadcast to refresh all portfolio widgets
         */
        fun refreshWidgets(context: Context) {
            val intent = Intent(context, PortfolioWidgetReceiver::class.java).apply {
                action = ACTION_REFRESH_WIDGET
            }
            context.sendBroadcast(intent)
        }
    }
}
