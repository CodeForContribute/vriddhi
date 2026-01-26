package com.tensorportfolio.data.network.interceptors

import com.tensorportfolio.data.local.secure.SecureStorage
import okhttp3.Interceptor
import okhttp3.Response

/**
 * Interceptor that adds the Authorization header to all requests.
 * Retrieves the access token from secure storage.
 */
class AuthInterceptor(
    private val secureStorage: SecureStorage
) : Interceptor {

    companion object {
        private const val AUTHORIZATION_HEADER = "Authorization"
        private const val BEARER_PREFIX = "Bearer "

        // Endpoints that don't require authentication
        private val PUBLIC_ENDPOINTS = setOf(
            "auth/login",
            "auth/register",
            "auth/refresh"
        )
    }

    override fun intercept(chain: Interceptor.Chain): Response {
        val originalRequest = chain.request()

        // Check if this is a public endpoint
        val path = originalRequest.url.encodedPath
        val isPublicEndpoint = PUBLIC_ENDPOINTS.any { path.contains(it) }

        if (isPublicEndpoint) {
            return chain.proceed(originalRequest)
        }

        // Get access token from secure storage
        val accessToken = secureStorage.getAccessToken()

        // If no token, proceed without authorization
        if (accessToken.isNullOrEmpty()) {
            return chain.proceed(originalRequest)
        }

        // Add authorization header
        val authenticatedRequest = originalRequest.newBuilder()
            .header(AUTHORIZATION_HEADER, "$BEARER_PREFIX$accessToken")
            .build()

        return chain.proceed(authenticatedRequest)
    }
}
