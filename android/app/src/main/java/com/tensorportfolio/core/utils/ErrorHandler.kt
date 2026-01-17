package com.tensorportfolio.core.utils

import retrofit2.HttpException
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

/**
 * Sealed class representing different types of app errors.
 */
sealed class AppError(
    override val message: String,
    val userMessage: String,
    val isRecoverable: Boolean = true
) : Exception(message) {

    /**
     * Network-related errors (no connectivity, timeout, etc.)
     */
    data class NetworkError(
        override val message: String = "Network error",
        val originalCause: Throwable? = null
    ) : AppError(
        message = message,
        userMessage = "Unable to connect. Please check your internet connection.",
        isRecoverable = true
    )

    /**
     * Authentication errors (401, token expired, etc.)
     */
    data class AuthError(
        override val message: String = "Authentication error",
        val statusCode: Int = 401
    ) : AppError(
        message = message,
        userMessage = "Your session has expired. Please log in again.",
        isRecoverable = false
    )

    /**
     * Server errors (5xx status codes)
     */
    data class ServerError(
        override val message: String = "Server error",
        val statusCode: Int = 500
    ) : AppError(
        message = message,
        userMessage = "Something went wrong on our end. Please try again later.",
        isRecoverable = true
    )

    /**
     * Validation errors (400, invalid input, etc.)
     */
    data class ValidationError(
        override val message: String = "Validation error",
        val field: String? = null,
        val details: Map<String, String>? = null
    ) : AppError(
        message = message,
        userMessage = message,
        isRecoverable = true
    )

    /**
     * Resource not found errors (404)
     */
    data class NotFoundError(
        override val message: String = "Not found",
        val resource: String? = null
    ) : AppError(
        message = message,
        userMessage = "The requested item was not found.",
        isRecoverable = false
    )

    /**
     * Rate limiting error (429)
     */
    data class RateLimitError(
        override val message: String = "Rate limited",
        val retryAfterSeconds: Int? = null
    ) : AppError(
        message = message,
        userMessage = "Too many requests. Please wait a moment and try again.",
        isRecoverable = true
    )

    /**
     * Forbidden access (403)
     */
    data class ForbiddenError(
        override val message: String = "Access denied"
    ) : AppError(
        message = message,
        userMessage = "You don't have permission to perform this action.",
        isRecoverable = false
    )

    /**
     * Generic/unknown errors
     */
    data class UnknownError(
        override val message: String = "Unknown error",
        val originalCause: Throwable? = null
    ) : AppError(
        message = message,
        userMessage = "An unexpected error occurred. Please try again.",
        isRecoverable = true
    )

    /**
     * Offline/no cache available
     */
    data class OfflineError(
        override val message: String = "Offline"
    ) : AppError(
        message = message,
        userMessage = "You're offline. Some features may be unavailable.",
        isRecoverable = true
    )

    /**
     * Business logic errors
     */
    data class BusinessError(
        override val message: String,
        val code: String? = null
    ) : AppError(
        message = message,
        userMessage = message,
        isRecoverable = true
    )
}

/**
 * Utility object for parsing and handling errors.
 */
object ErrorHandler {

    /**
     * Parse an exception and return the appropriate AppError.
     */
    fun parseError(throwable: Throwable): AppError {
        return when (throwable) {
            is AppError -> throwable

            is HttpException -> parseHttpError(throwable)

            is UnknownHostException -> AppError.NetworkError(
                message = "No internet connection",
                originalCause = throwable
            )

            is SocketTimeoutException -> AppError.NetworkError(
                message = "Connection timed out",
                originalCause = throwable
            )

            is SSLException -> AppError.NetworkError(
                message = "SSL/TLS error",
                originalCause = throwable
            )

            is IOException -> AppError.NetworkError(
                message = throwable.message ?: "Network I/O error",
                originalCause = throwable
            )

            else -> AppError.UnknownError(
                message = throwable.message ?: "Unknown error",
                originalCause = throwable
            )
        }
    }

    /**
     * Parse HTTP errors based on status code.
     */
    private fun parseHttpError(exception: HttpException): AppError {
        val statusCode = exception.code()
        val errorBody = try {
            exception.response()?.errorBody()?.string()
        } catch (e: Exception) {
            null
        }

        return when (statusCode) {
            400 -> {
                val message = parseErrorMessage(errorBody) ?: "Invalid request"
                AppError.ValidationError(message = message)
            }

            401 -> AppError.AuthError(
                message = parseErrorMessage(errorBody) ?: "Authentication required",
                statusCode = statusCode
            )

            403 -> AppError.ForbiddenError(
                message = parseErrorMessage(errorBody) ?: "Access denied"
            )

            404 -> AppError.NotFoundError(
                message = parseErrorMessage(errorBody) ?: "Resource not found"
            )

            429 -> {
                val retryAfter = exception.response()?.headers()?.get("Retry-After")?.toIntOrNull()
                AppError.RateLimitError(retryAfterSeconds = retryAfter)
            }

            in 500..599 -> AppError.ServerError(
                message = parseErrorMessage(errorBody) ?: "Server error",
                statusCode = statusCode
            )

            else -> AppError.UnknownError(
                message = parseErrorMessage(errorBody) ?: "HTTP error $statusCode"
            )
        }
    }

    /**
     * Try to parse an error message from the response body.
     */
    private fun parseErrorMessage(errorBody: String?): String? {
        if (errorBody.isNullOrBlank()) return null

        // Try to parse JSON error response
        // Common formats: {"error": "message"}, {"message": "message"}, {"detail": "message"}
        return try {
            val patterns = listOf(
                """"error"\s*:\s*"([^"]+)"""".toRegex(),
                """"message"\s*:\s*"([^"]+)"""".toRegex(),
                """"detail"\s*:\s*"([^"]+)"""".toRegex()
            )

            for (pattern in patterns) {
                val match = pattern.find(errorBody)
                if (match != null) {
                    return match.groupValues[1]
                }
            }

            // Return raw body if no pattern matched
            errorBody.take(200)
        } catch (e: Exception) {
            null
        }
    }

    /**
     * Get a user-friendly error message.
     */
    fun getUserMessage(throwable: Throwable): String {
        val appError = parseError(throwable)
        return appError.userMessage
    }

    /**
     * Check if the error is recoverable (user can retry).
     */
    fun isRecoverable(throwable: Throwable): Boolean {
        val appError = parseError(throwable)
        return appError.isRecoverable
    }

    /**
     * Check if the error requires re-authentication.
     */
    fun requiresReauth(throwable: Throwable): Boolean {
        val appError = parseError(throwable)
        return appError is AppError.AuthError
    }
}

/**
 * Extension function to convert Result to AppError-based Result.
 */
inline fun <T> Result<T>.mapError(): Result<T> {
    return this.fold(
        onSuccess = { Result.success(it) },
        onFailure = { Result.failure(ErrorHandler.parseError(it)) }
    )
}

/**
 * Extension function to get user-friendly message from a Result failure.
 */
fun <T> Result<T>.getUserMessage(): String? {
    return this.exceptionOrNull()?.let { ErrorHandler.getUserMessage(it) }
}
