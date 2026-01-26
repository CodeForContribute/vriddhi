package com.tensorportfolio.data.network.websocket

import android.content.SharedPreferences

/**
 * Persists WebSocket subscriptions so they can be restored after app restart.
 * Stores channel subscriptions in SharedPreferences.
 */
class SubscriptionPersistence(
    private val sharedPreferences: SharedPreferences
) {
    companion object {
        private const val KEY_SUBSCRIPTIONS = "websocket_subscriptions"
        private const val SEPARATOR = ","
    }

    /**
     * Save the current set of subscriptions.
     */
    fun saveSubscriptions(channels: Set<String>) {
        val channelsString = channels.joinToString(SEPARATOR)
        sharedPreferences.edit()
            .putString(KEY_SUBSCRIPTIONS, channelsString)
            .apply()
    }

    /**
     * Load previously saved subscriptions.
     */
    fun loadSubscriptions(): Set<String> {
        val channelsString = sharedPreferences.getString(KEY_SUBSCRIPTIONS, null)
        if (channelsString.isNullOrEmpty()) {
            return emptySet()
        }
        return channelsString.split(SEPARATOR).toSet()
    }

    /**
     * Clear all saved subscriptions.
     */
    fun clearSubscriptions() {
        sharedPreferences.edit()
            .remove(KEY_SUBSCRIPTIONS)
            .apply()
    }

    /**
     * Add a single subscription.
     */
    fun addSubscription(channel: String) {
        val current = loadSubscriptions().toMutableSet()
        current.add(channel)
        saveSubscriptions(current)
    }

    /**
     * Remove a single subscription.
     */
    fun removeSubscription(channel: String) {
        val current = loadSubscriptions().toMutableSet()
        current.remove(channel)
        saveSubscriptions(current)
    }
}
