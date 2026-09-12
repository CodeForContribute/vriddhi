/**
 * Vriddhi - Login API Route
 *
 * Handles authentication and sets httpOnly cookies for secure token storage.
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
    const body = await request.json();

    // Forward login request to backend API
    // POST /api/v1/auth/login is an OAuth2 password form, not JSON, and the
    // username field carries the email.
    const form = new URLSearchParams();
    form.append('username', body.username ?? body.email ?? '');
    form.append('password', body.password ?? '');

    const response = await fetch(new URL('/api/v1/auth/login', API_URL), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: form,
    });

    const data = await response.json();

    if (!response.ok) {
      return NextResponse.json(
        { error: data.detail || 'Authentication failed' },
        { status: response.status }
      );
    }

    // Create response with user data (without tokens)
    const { access_token, refresh_token, ...userData } = data;

    const nextResponse = NextResponse.json({
      success: true,
      user: userData,
    });

    // Set access token cookie (short-lived)
    nextResponse.cookies.set('tensor_access_token', access_token, {
      ...COOKIE_OPTIONS,
      maxAge: 60 * 60, // 1 hour
    });

    // Set refresh token cookie (long-lived)
    nextResponse.cookies.set('tensor_refresh_token', refresh_token, {
      ...COOKIE_OPTIONS,
      maxAge: 60 * 60 * 24 * 7, // 7 days
    });

    return nextResponse;
  } catch (error) {
    console.error('Login error:', error);
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    );
  }
}
