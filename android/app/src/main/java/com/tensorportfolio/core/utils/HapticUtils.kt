package com.tensorportfolio.core.utils

import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.view.HapticFeedbackConstants
import android.view.View
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.hapticfeedback.HapticFeedback
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalView

/**
 * Haptic Feedback Utility for Premium Touch Interactions
 * Provides consistent haptic feedback across the app
 */
object HapticUtils {

    /**
     * Light tap feedback - for subtle interactions like button taps, toggles
     */
    fun lightTap(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            view.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }

    /**
     * Medium impact feedback - for selections, card presses
     */
    fun mediumImpact(view: View) {
        view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
    }

    /**
     * Heavy impact feedback - for important actions, confirmations
     */
    fun heavyImpact(view: View) {
        view.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
    }

    /**
     * Success feedback - for successful operations
     */
    fun success(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            view.performHapticFeedback(HapticFeedbackConstants.CONFIRM)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        }
    }

    /**
     * Error feedback - for failed operations, validation errors
     */
    fun error(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            view.performHapticFeedback(HapticFeedbackConstants.REJECT)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
        }
    }

    /**
     * Selection feedback - for item selections in lists
     */
    fun selection(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            view.performHapticFeedback(HapticFeedbackConstants.SEGMENT_TICK)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }

    /**
     * Gesture start feedback - beginning of swipe/drag
     */
    fun gestureStart(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            view.performHapticFeedback(HapticFeedbackConstants.GESTURE_START)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }

    /**
     * Gesture end feedback - completion of swipe/drag
     */
    fun gestureEnd(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            view.performHapticFeedback(HapticFeedbackConstants.GESTURE_END)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        }
    }

    /**
     * Toggle on feedback - for switch/toggle being enabled
     */
    fun toggleOn(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            view.performHapticFeedback(HapticFeedbackConstants.TOGGLE_ON)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        }
    }

    /**
     * Toggle off feedback - for switch/toggle being disabled
     */
    fun toggleOff(view: View) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            view.performHapticFeedback(HapticFeedbackConstants.TOGGLE_OFF)
        } else {
            view.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        }
    }

    /**
     * Custom vibration with duration
     */
    fun vibrate(context: Context, durationMs: Long = 50) {
        val vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val vibratorManager = context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
            vibratorManager.defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(
                VibrationEffect.createOneShot(durationMs, VibrationEffect.DEFAULT_AMPLITUDE)
            )
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(durationMs)
        }
    }

    /**
     * Pattern vibration for custom feedback sequences
     */
    fun vibratePattern(context: Context, pattern: LongArray, repeat: Int = -1) {
        val vibrator = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val vibratorManager = context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as VibratorManager
            vibratorManager.defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            context.getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(VibrationEffect.createWaveform(pattern, repeat))
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(pattern, repeat)
        }
    }

    /**
     * Double tap feedback pattern
     */
    fun doubleTap(context: Context) {
        vibratePattern(context, longArrayOf(0, 30, 50, 30))
    }

    /**
     * Success celebration pattern
     */
    fun successCelebration(context: Context) {
        vibratePattern(context, longArrayOf(0, 50, 100, 50, 100, 100))
    }

    /**
     * Error shake pattern
     */
    fun errorShake(context: Context) {
        vibratePattern(context, longArrayOf(0, 50, 50, 50, 50, 50))
    }
}

/**
 * Compose-friendly haptic feedback interface
 */
class ComposeHapticFeedback(
    private val view: View,
    private val context: Context,
    private val hapticFeedback: HapticFeedback
) {
    fun lightTap() = HapticUtils.lightTap(view)
    fun mediumImpact() = HapticUtils.mediumImpact(view)
    fun heavyImpact() = HapticUtils.heavyImpact(view)
    fun success() = HapticUtils.success(view)
    fun error() = HapticUtils.error(view)
    fun selection() = HapticUtils.selection(view)
    fun gestureStart() = HapticUtils.gestureStart(view)
    fun gestureEnd() = HapticUtils.gestureEnd(view)
    fun toggleOn() = HapticUtils.toggleOn(view)
    fun toggleOff() = HapticUtils.toggleOff(view)
    fun doubleTap() = HapticUtils.doubleTap(context)
    fun successCelebration() = HapticUtils.successCelebration(context)
    fun errorShake() = HapticUtils.errorShake(context)

    // Delegate to standard Compose haptics
    fun performHapticFeedback(feedbackType: HapticFeedbackType) {
        hapticFeedback.performHapticFeedback(feedbackType)
    }
}

/**
 * Composable function to access haptic feedback
 */
@Composable
fun rememberHapticFeedback(): ComposeHapticFeedback {
    val view = LocalView.current
    val context = LocalContext.current
    val hapticFeedback = LocalHapticFeedback.current

    return remember(view, context, hapticFeedback) {
        ComposeHapticFeedback(view, context, hapticFeedback)
    }
}
