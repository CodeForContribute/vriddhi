/**
 * Tensor Portfolio - Next.js Middleware
 *
 * Handles authentication, redirects, and request preprocessing
 * at the edge before requests reach the application.
 */

import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

// =============================================================================
// Configuration
// =============================================================================

// Routes that require authentication (including home page)
const PROTECTED_ROUTES = [
  '/',
  '/dashboard',
  '/portfolio',
  '/optimize',
  '/trades',
  '/tax',
  '/settings',
  '/reports',
  '/risk',
  '/notifications',
];

// Routes that should redirect to dashboard if already authenticated
const AUTH_ROUTES = ['/login', '/register', '/forgot-password'];

// API routes that should pass through without middleware processing
const API_ROUTES = ['/api'];

// Static assets and public routes
const PUBLIC_ROUTES = ['/_next', '/static', '/images', '/favicon.ico'];

// Cookie names
const ACCESS_TOKEN_COOKIE = 'tensor_access_token';
const REFRESH_TOKEN_COOKIE = 'tensor_refresh_token';

// =============================================================================
// Helper Functions
// =============================================================================

/**
 * Check if the path matches any of the route patterns
 */
function matchesRoute(path: string, routes: string[]): boolean {
  return routes.some((route) => {
    // Exact match for root path
    if (route === '/') {
      return path === '/';
    }
    // Prefix match for other routes
    return path.startsWith(route);
  });
}

/**
 * Parse JWT token to extract payload (without verification)
 */
function parseJwt(token: string): { exp?: number; sub?: string } | null {
  try {
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(
      Buffer.from(base64, 'base64').toString('utf-8')
    );
    return payload;
  } catch {
    return null;
  }
}

/**
 * Check if token is expired or about to expire
 */
function isTokenExpired(token: string, bufferSeconds: number = 60): boolean {
  const payload = parseJwt(token);
  if (!payload?.exp) return true;

  const expirationTime = payload.exp * 1000; // Convert to milliseconds
  const currentTime = Date.now();
  const bufferTime = bufferSeconds * 1000;

  return currentTime >= expirationTime - bufferTime;
}

/**
 * Create response with security headers
 */
function withSecurityHeaders(response: NextResponse): NextResponse {
  // Add security headers (some are also set in next.config.js)
  response.headers.set('X-Content-Type-Options', 'nosniff');
  response.headers.set('X-Frame-Options', 'DENY');
  response.headers.set('X-XSS-Protection', '1; mode=block');

  return response;
}

// =============================================================================
// Middleware
// =============================================================================

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Skip middleware for static assets and API routes
  if (matchesRoute(pathname, PUBLIC_ROUTES) || matchesRoute(pathname, API_ROUTES)) {
    return NextResponse.next();
  }

  // Get authentication tokens from cookies
  const accessToken = request.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
  const refreshToken = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;

  // Check if user is authenticated
  const isAuthenticated = accessToken && !isTokenExpired(accessToken);
  const hasRefreshToken = refreshToken && !isTokenExpired(refreshToken, 0);

  // Handle protected routes
  if (matchesRoute(pathname, PROTECTED_ROUTES)) {
    if (!isAuthenticated) {
      // Try to refresh token if available
      if (hasRefreshToken) {
        // Redirect to token refresh endpoint
        const refreshUrl = new URL('/api/auth/refresh', request.url);
        refreshUrl.searchParams.set('redirect', pathname);
        return NextResponse.redirect(refreshUrl);
      }

      // Redirect to login with return URL
      const loginUrl = new URL('/login', request.url);
      loginUrl.searchParams.set('redirect', pathname);
      return withSecurityHeaders(NextResponse.redirect(loginUrl));
    }
  }

  // Handle auth routes (redirect to home if already authenticated)
  if (matchesRoute(pathname, AUTH_ROUTES)) {
    if (isAuthenticated) {
      const homeUrl = new URL('/', request.url);
      return withSecurityHeaders(NextResponse.redirect(homeUrl));
    }
  }

  // Add request ID for tracing
  const requestId = crypto.randomUUID();
  const response = NextResponse.next();
  response.headers.set('X-Request-ID', requestId);

  // Pass user info to downstream handlers
  if (isAuthenticated && accessToken) {
    const payload = parseJwt(accessToken);
    if (payload?.sub) {
      response.headers.set('X-User-ID', payload.sub);
    }
  }

  return withSecurityHeaders(response);
}

// =============================================================================
// Middleware Configuration
// =============================================================================

export const config = {
  matcher: [
    /*
     * Match all request paths except:
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     * - public folder
     */
    '/((?!_next/static|_next/image|favicon.ico|public/).*)',
  ],
};
