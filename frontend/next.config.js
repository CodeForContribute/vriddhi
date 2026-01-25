/** @type {import('next').NextConfig} */

// Conditionally load Sentry to avoid errors if not installed
let withSentryConfig;
try {
  withSentryConfig = require("@sentry/nextjs").withSentryConfig;
} catch {
  // Sentry not installed, will use config without it
  withSentryConfig = null;
}

// Content Security Policy
const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const apiOrigin = apiUrl.replace(/\/api\/v1$/, ''); // Extract origin (http://localhost:8000)

const ContentSecurityPolicy = `
  default-src 'self';
  script-src 'self' 'unsafe-eval' 'unsafe-inline' https://cdn.jsdelivr.net;
  style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;
  img-src 'self' blob: data: https:;
  font-src 'self' https://fonts.gstatic.com;
  connect-src 'self' ${apiOrigin} http://localhost:8000 http://127.0.0.1:8000 https://*.sentry.io wss: ws:;
  frame-ancestors 'none';
  form-action 'self';
  base-uri 'self';
  object-src 'none';
`;

// Security headers
const securityHeaders = [
  // Content Security Policy
  {
    key: 'Content-Security-Policy',
    value: ContentSecurityPolicy.replace(/\s{2,}/g, ' ').trim(),
  },
  // Strict Transport Security
  {
    key: 'Strict-Transport-Security',
    value: 'max-age=31536000; includeSubDomains; preload',
  },
  // Prevent XSS attacks
  {
    key: 'X-XSS-Protection',
    value: '1; mode=block',
  },
  // Prevent clickjacking
  {
    key: 'X-Frame-Options',
    value: 'DENY',
  },
  // Prevent MIME type sniffing
  {
    key: 'X-Content-Type-Options',
    value: 'nosniff',
  },
  // Control referrer information
  {
    key: 'Referrer-Policy',
    value: 'strict-origin-when-cross-origin',
  },
  // Permissions Policy
  {
    key: 'Permissions-Policy',
    value: 'camera=(), microphone=(), geolocation=(), interest-cohort=()',
  },
  // DNS Prefetch Control
  {
    key: 'X-DNS-Prefetch-Control',
    value: 'on',
  },
];

const nextConfig = {
  // React strict mode for catching potential issues
  reactStrictMode: true,

  // Enable experimental features
  experimental: {
    // Optimize package imports
    optimizePackageImports: ['lucide-react', 'recharts', 'date-fns'],
  },

  // Production optimizations
  ...(process.env.NODE_ENV === 'production' && {
    // Output standalone build for Docker
    output: 'standalone',

    // Compress responses
    compress: true,

    // Generate ETags for caching
    generateEtags: true,

    // Power by header disabled
    poweredByHeader: false,
  }),

  // Image optimization
  images: {
    domains: [
      'tensor-portfolio.com',
      'cdn.tensor-portfolio.com',
      'images.unsplash.com',
    ],
    formats: ['image/avif', 'image/webp'],
    minimumCacheTTL: 60,
    deviceSizes: [640, 750, 828, 1080, 1200, 1920, 2048],
    imageSizes: [16, 32, 48, 64, 96, 128, 256, 384],
  },

  // Security headers
  async headers() {
    return [
      {
        // Apply headers to all routes
        source: '/:path*',
        headers: securityHeaders,
      },
      {
        // Cache static assets for 1 year
        source: '/static/:path*',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=31536000, immutable',
          },
        ],
      },
      {
        // Cache images for 1 week
        source: '/images/:path*',
        headers: [
          {
            key: 'Cache-Control',
            value: 'public, max-age=604800, stale-while-revalidate=86400',
          },
        ],
      },
    ];
  },

  // API rewrites - exclude /api/proxy which is handled by Next.js API routes
  async rewrites() {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
    return {
      beforeFiles: [
        // Don't rewrite /api/proxy/* - let Next.js API routes handle it
      ],
      afterFiles: [
        // Rewrite other API calls directly to backend (fallback)
        {
          source: '/api/v1/:path*',
          destination: `${apiUrl}/api/v1/:path*`,
        },
      ],
      fallback: [],
    };
  },

  // Redirects
  async redirects() {
    return [
      // Redirect HTTP to HTTPS in production
      ...(process.env.NODE_ENV === 'production'
        ? [
            {
              source: '/:path*',
              has: [{ type: 'header', key: 'x-forwarded-proto', value: 'http' }],
              destination: 'https://tensor-portfolio.com/:path*',
              permanent: true,
            },
          ]
        : []),
    ];
  },

  // Webpack configuration
  webpack: (config, { dev, isServer }) => {
    // Production optimizations
    if (!dev) {
      // Enable tree shaking
      config.optimization.usedExports = true;

      // Minimize bundle size
      config.optimization.minimize = true;

      // Split chunks for better caching
      config.optimization.splitChunks = {
        chunks: 'all',
        minSize: 20000,
        maxSize: 244000,
        cacheGroups: {
          // Vendor chunk for third-party libraries
          vendor: {
            test: /[\\/]node_modules[\\/]/,
            name: 'vendors',
            chunks: 'all',
            priority: 10,
          },
          // Common chunk for shared code
          common: {
            minChunks: 2,
            priority: 5,
            reuseExistingChunk: true,
          },
          // UI components chunk
          ui: {
            test: /[\\/]components[\\/]ui[\\/]/,
            name: 'ui',
            chunks: 'all',
            priority: 8,
          },
        },
      };
    }

    // Bundle analyzer (only when ANALYZE=true)
    if (process.env.ANALYZE === 'true') {
      try {
        const { BundleAnalyzerPlugin } = require('webpack-bundle-analyzer');
        config.plugins.push(
          new BundleAnalyzerPlugin({
            analyzerMode: 'static',
            reportFilename: isServer
              ? '../analyze/server.html'
              : './analyze/client.html',
            openAnalyzer: false,
          })
        );
      } catch {
        console.warn('webpack-bundle-analyzer not installed, skipping bundle analysis');
      }
    }

    return config;
  },

  // Environment variables available to the browser
  env: {
    NEXT_PUBLIC_VERSION: process.env.npm_package_version || '1.0.0',
  },

  // TypeScript configuration
  typescript: {
    // Dangerously allow builds with TypeScript errors in CI
    // (we check separately in CI)
    ignoreBuildErrors: process.env.CI === 'true',
  },

  // ESLint configuration
  eslint: {
    // Allow builds with ESLint errors in CI
    // (we check separately in CI)
    ignoreDuringBuilds: process.env.CI === 'true',
  },

  // Logging
  logging: {
    fetches: {
      fullUrl: process.env.NODE_ENV === 'development',
    },
  },
};

// Sentry configuration for error tracking
const sentryWebpackPluginOptions = {
  // Suppress source map upload logs
  silent: true,

  // Organization and project from Sentry
  org: process.env.SENTRY_ORG || 'tensor-portfolio',
  project: process.env.SENTRY_PROJECT || 'tensor-portfolio-frontend',

  // Auth token for uploading source maps
  authToken: process.env.SENTRY_AUTH_TOKEN,

  // Only upload source maps in production
  dryRun: process.env.NODE_ENV !== 'production',

  // Hide source maps from production
  hideSourceMaps: true,

  // Disable expanding source maps on build
  disableServerWebpackPlugin: false,
  disableClientWebpackPlugin: false,

  // Widens the scope of the upload
  widenClientFileUpload: true,
};

// Export with Sentry if DSN is configured and Sentry is installed
module.exports = process.env.NEXT_PUBLIC_SENTRY_DSN && withSentryConfig
  ? withSentryConfig(nextConfig, sentryWebpackPluginOptions)
  : nextConfig;
