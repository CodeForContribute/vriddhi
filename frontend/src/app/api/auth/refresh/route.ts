/**
 * Vriddhi - Token Refresh API Route
 *
 * Handles token refresh using httpOnly cookies.
 */

import { NextRequest, NextResponse } from 'next/server';

// NEXT_PUBLIC_API_URL already ends in /api/v1, so `${API_URL}/api/auth/...`
// resolved to /api/v1/api/auth/... - a 404. Resolving an absolute path
// against the URL replaces the base path, which is how the proxy route
// builds its targets too.
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// Cookie configuration
const COOKIE_OPTIONS = {
  httpOnly: true,
  secure: process.env.NODE_ENV === 'production',
  sameSite: 'lax' as const,
  path: '/',
};

export async function POST(request: NextRequest) {
  try {
    // Get refresh token from cookie
    const refreshToken = request.cookies.get('tensor_refresh_token')?.value;

    if (!refreshToken) {
      return NextResponse.json(
        { error: 'No refresh token available' },
        { status: 401 }
      );
    }

    // Call backend to refresh tokens
    const response = await fetch(new URL('/api/v1/auth/refresh', API_URL), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    const data = await response.json();

    if (!response.ok) {
      // Clear invalid tokens
      const errorResponse = NextResponse.json(
        { error: data.detail || 'Token refresh failed' },
        { status: response.status }
      );

      errorResponse.cookies.set('tensor_access_token', '', {
        ...COOKIE_OPTIONS,
        maxAge: 0,
      });
      errorResponse.cookies.set('tensor_refresh_token', '', {
        ...COOKIE_OPTIONS,
        maxAge: 0,
      });

      return errorResponse;
    }

    // Create success response
    const { access_token, refresh_token: newRefreshToken } = data;

    const nextResponse = NextResponse.json({ success: true });

    // Set new access token
    nextResponse.cookies.set('tensor_access_token', access_token, {
      ...COOKIE_OPTIONS,
      maxAge: 60 * 60, // 1 hour
    });

    // Set new refresh token if provided (rotation)
    if (newRefreshToken) {
      nextResponse.cookies.set('tensor_refresh_token', newRefreshToken, {
        ...COOKIE_OPTIONS,
        maxAge: 60 * 60 * 24 * 7, // 7 days
      });
    }

    return nextResponse;
  } catch (error) {
    console.error('Token refresh error:', error);
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    );
  }
}

// Handle GET requests for middleware redirect
export async function GET(request: NextRequest) {
  const searchParams = request.nextUrl.searchParams;
  const redirectPath = searchParams.get('redirect') || '/dashboard';

  // Try to refresh the token
  const refreshToken = request.cookies.get('tensor_refresh_token')?.value;

  if (!refreshToken) {
    // Redirect to login if no refresh token
    const loginUrl = new URL('/login', request.url);
    loginUrl.searchParams.set('redirect', redirectPath);
    return NextResponse.redirect(loginUrl);
  }

  try {
    // Call backend to refresh tokens
    const response = await fetch(new URL('/api/v1/auth/refresh', API_URL), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!response.ok) {
      // Redirect to login if refresh fails
      const loginUrl = new URL('/login', request.url);
      loginUrl.searchParams.set('redirect', redirectPath);
      const errorResponse = NextResponse.redirect(loginUrl);

      // Clear invalid cookies
      errorResponse.cookies.set('tensor_access_token', '', {
        ...COOKIE_OPTIONS,
        maxAge: 0,
      });
      errorResponse.cookies.set('tensor_refresh_token', '', {
        ...COOKIE_OPTIONS,
        maxAge: 0,
      });

      return errorResponse;
    }

    const data = await response.json();
    const { access_token, refresh_token: newRefreshToken } = data;

    // Redirect to original destination with new tokens
    const redirectUrl = new URL(redirectPath, request.url);
    const successResponse = NextResponse.redirect(redirectUrl);

    // Set new cookies
    successResponse.cookies.set('tensor_access_token', access_token, {
      ...COOKIE_OPTIONS,
      maxAge: 60 * 60,
    });

    if (newRefreshToken) {
      successResponse.cookies.set('tensor_refresh_token', newRefreshToken, {
        ...COOKIE_OPTIONS,
        maxAge: 60 * 60 * 24 * 7,
      });
    }

    return successResponse;
  } catch (error) {
    console.error('Token refresh error:', error);
    const loginUrl = new URL('/login', request.url);
    loginUrl.searchParams.set('redirect', redirectPath);
    return NextResponse.redirect(loginUrl);
  }
}
