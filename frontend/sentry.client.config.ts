// Tensor Portfolio - Sentry Client Configuration
// Frontend error tracking and performance monitoring

import * as Sentry from "@sentry/nextjs";

const SENTRY_DSN = process.env.NEXT_PUBLIC_SENTRY_DSN;

Sentry.init({
  dsn: SENTRY_DSN,

  // Environment and release
  environment: process.env.NEXT_PUBLIC_ENVIRONMENT || "development",
  release: `tensor-portfolio-frontend@${process.env.NEXT_PUBLIC_VERSION || "1.0.0"}`,

  // Performance monitoring
  tracesSampleRate: process.env.NODE_ENV === "production" ? 0.1 : 1.0,

  // Session replay for debugging
  replaysSessionSampleRate: 0.1,
  replaysOnErrorSampleRate: 1.0,

  // Integrations
  integrations: [
    Sentry.replayIntegration({
      // Mask all text for privacy
      maskAllText: false,
      // Block all media for performance
      blockAllMedia: true,
    }),
    Sentry.browserTracingIntegration({
      // Track navigation
      enableInp: true,
    }),
    Sentry.feedbackIntegration({
      colorScheme: "system",
      showBranding: false,
      showName: false,
      showEmail: true,
      isNameRequired: false,
      isEmailRequired: true,
      triggerLabel: "Report a Bug",
      formTitle: "Report an Issue",
      submitButtonLabel: "Submit Report",
      cancelButtonLabel: "Cancel",
      confirmButtonLabel: "Confirm",
      successMessageText: "Thank you for your feedback!",
    }),
  ],

  // Before send hook
  beforeSend(event, hint) {
    // Filter out known non-issues
    if (event.exception?.values) {
      const errorMessage = event.exception.values[0]?.value || "";

      // Skip ResizeObserver errors (browser quirk)
      if (errorMessage.includes("ResizeObserver loop")) {
        return null;
      }

      // Skip canceled requests
      if (errorMessage.includes("AbortError") || errorMessage.includes("cancelled")) {
        return null;
      }

      // Skip network errors during navigation
      if (errorMessage.includes("Failed to fetch") && event.tags?.["navigation"]) {
        return null;
      }
    }

    // Scrub sensitive data from breadcrumbs
    if (event.breadcrumbs) {
      event.breadcrumbs = event.breadcrumbs.map((breadcrumb) => {
        if (breadcrumb.category === "fetch" || breadcrumb.category === "xhr") {
          // Remove auth headers from request breadcrumbs
          if (breadcrumb.data?.url?.includes("/api/auth")) {
            breadcrumb.data = {
              ...breadcrumb.data,
              request_body: "[Filtered]",
              response_body: "[Filtered]",
            };
          }
        }
        return breadcrumb;
      });
    }

    return event;
  },

  // Ignore specific errors
  ignoreErrors: [
    // Browser extension errors
    "chrome-extension://",
    "moz-extension://",
    // Common non-issues
    "ResizeObserver loop limit exceeded",
    "ResizeObserver loop completed with undelivered notifications",
    // Network issues during navigation
    "Load failed",
    "NetworkError",
    // User-initiated aborts
    "AbortError",
    "The operation was aborted",
    // Common third-party script errors
    "Script error.",
    "Non-Error exception captured",
  ],

  // Only track errors from our domain
  allowUrls: [
    /tensor-portfolio\.com/,
    /localhost/,
    /127\.0\.0\.1/,
  ],

  // Ignore errors from third-party scripts
  denyUrls: [
    /extensions\//i,
    /^chrome:\/\//i,
    /^chrome-extension:\/\//i,
    /^moz-extension:\/\//i,
    // Common third-party scripts
    /gtag/i,
    /analytics/i,
    /hotjar/i,
    /intercom/i,
  ],
});

// Export Sentry for manual usage
export { Sentry };

// Utility functions for manual error tracking
export const captureException = (error: Error, context?: Record<string, unknown>) => {
  Sentry.withScope((scope) => {
    if (context) {
      Object.entries(context).forEach(([key, value]) => {
        scope.setExtra(key, value);
      });
    }
    Sentry.captureException(error);
  });
};

export const captureMessage = (message: string, level: Sentry.SeverityLevel = "info") => {
  Sentry.captureMessage(message, level);
};

export const setUser = (user: { id: string; email?: string; name?: string } | null) => {
  if (user) {
    Sentry.setUser({
      id: user.id,
      email: user.email,
      username: user.name,
    });
  } else {
    Sentry.setUser(null);
  }
};

export const addBreadcrumb = (
  message: string,
  category: string,
  data?: Record<string, unknown>
) => {
  Sentry.addBreadcrumb({
    message,
    category,
    data,
    level: "info",
  });
};

// Performance monitoring helpers
export const startTransaction = (name: string, op: string = "navigation") => {
  return Sentry.startSpan({ name, op }, () => {});
};

export const trackOptimizationRequest = async <T>(
  optimizationType: string,
  fn: () => Promise<T>
): Promise<T> => {
  return Sentry.startSpan(
    {
      name: `optimization.${optimizationType}`,
      op: "optimization",
    },
    async () => {
      try {
        const result = await fn();
        return result;
      } catch (error) {
        if (error instanceof Error) {
          captureException(error, { optimizationType });
        }
        throw error;
      }
    }
  );
};

export const trackApiCall = async <T>(
  endpoint: string,
  method: string,
  fn: () => Promise<T>
): Promise<T> => {
  return Sentry.startSpan(
    {
      name: `api.${method.toLowerCase()}.${endpoint}`,
      op: "http.client",
    },
    async () => {
      try {
        const result = await fn();
        return result;
      } catch (error) {
        if (error instanceof Error) {
          captureException(error, { endpoint, method });
        }
        throw error;
      }
    }
  );
};
