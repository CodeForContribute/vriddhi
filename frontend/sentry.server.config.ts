// Tensor Portfolio - Sentry Server Configuration
// Server-side error tracking for Next.js API routes and SSR

import * as Sentry from "@sentry/nextjs";

const SENTRY_DSN = process.env.NEXT_PUBLIC_SENTRY_DSN;

Sentry.init({
  dsn: SENTRY_DSN,

  // Environment and release
  environment: process.env.NEXT_PUBLIC_ENVIRONMENT || "development",
  release: `tensor-portfolio-frontend@${process.env.NEXT_PUBLIC_VERSION || "1.0.0"}`,

  // Performance monitoring (lower for server-side)
  tracesSampleRate: process.env.NODE_ENV === "production" ? 0.05 : 1.0,

  // Before send hook for server-side
  beforeSend(event, hint) {
    // Scrub sensitive data from request
    if (event.request) {
      // Remove authorization headers
      if (event.request.headers) {
        const sensitiveHeaders = ["authorization", "cookie", "x-api-key"];
        event.request.headers = Object.fromEntries(
          Object.entries(event.request.headers).map(([key, value]) => [
            key,
            sensitiveHeaders.includes(key.toLowerCase()) ? "[Filtered]" : value,
          ])
        );
      }

      // Scrub sensitive body data
      if (event.request.data && typeof event.request.data === "object") {
        const sensitiveFields = ["password", "token", "secret", "apiKey", "creditCard"];
        event.request.data = Object.fromEntries(
          Object.entries(event.request.data).map(([key, value]) => [
            key,
            sensitiveFields.some((field) => key.toLowerCase().includes(field))
              ? "[Filtered]"
              : value,
          ])
        );
      }
    }

    return event;
  },

  // Ignore specific errors
  ignoreErrors: [
    // Common SSR errors that aren't actionable
    "NEXT_NOT_FOUND",
    "NEXT_REDIRECT",
  ],
});
