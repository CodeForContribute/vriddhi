package com.tensorportfolio.data.network.interceptors

import okhttp3.CertificatePinner
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException

/**
 * Interceptor that provides certificate pinning for production security.
 *
 * Certificate pinning helps prevent man-in-the-middle attacks by ensuring
 * the server's certificate matches a known, trusted certificate.
 *
 * NOTE: In debug builds, certificate pinning is typically disabled to allow
 * proxy tools like Charles/Proxyman for debugging. This interceptor should
 * only be added in release builds.
 *
 * To update pins:
 * 1. Get the certificate's public key hash using:
 *    openssl s_client -connect api.tensorportfolio.com:443 | openssl x509 -pubkey | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64
 * 2. Include both the leaf certificate and intermediate CA pins
 * 3. Always have a backup pin for certificate rotation
 */
class CertificatePinningInterceptor : Interceptor {

    companion object {
        // Production API domain
        private const val API_DOMAIN = "api.tensorportfolio.com"
        private const val STAGING_DOMAIN = "staging-api.tensorportfolio.com"

        // Certificate pins - SHA-256 hashes of the public key
        // TODO: Replace with actual production certificate pins
        private val PRODUCTION_PINS = listOf(
            // Primary certificate pin
            "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            // Backup certificate pin (for rotation)
            "sha256/BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="
        )

        // Let's Encrypt root certificate pins (commonly used)
        private val LETS_ENCRYPT_PINS = listOf(
            "sha256/C5+lpZ7tcVwmwQIMcRtPbsQtWLABXhQzejna0wHFr8M=", // ISRG Root X1
            "sha256/jQJTbIh0grw0/1TkHSumWb+Fs0Ggogr621gT3PvPKG0="  // Let's Encrypt R3
        )
    }

    private val certificatePinner: CertificatePinner by lazy {
        CertificatePinner.Builder()
            .add(API_DOMAIN, *LETS_ENCRYPT_PINS.toTypedArray())
            .add(STAGING_DOMAIN, *LETS_ENCRYPT_PINS.toTypedArray())
            .build()
    }

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val host = request.url.host

        // Only pin for our known domains
        if (host != API_DOMAIN && host != STAGING_DOMAIN) {
            return chain.proceed(request)
        }

        try {
            val response = chain.proceed(request)

            // Verify certificate pins
            response.handshake?.let { handshake ->
                certificatePinner.check(host, handshake.peerCertificates)
            }

            return response
        } catch (e: javax.net.ssl.SSLPeerUnverifiedException) {
            throw IOException("Certificate pinning failed for $host", e)
        }
    }
}
