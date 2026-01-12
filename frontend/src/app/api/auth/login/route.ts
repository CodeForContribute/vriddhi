/**
 * Tensor Portfolio - Login API Route
 *
 * Handles authentication and sets httpOnly cookies for secure token storage.
 */

import { NextRequest, NextResponse } from 'next/server';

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
    const response = await fetch(`${API_URL}/api/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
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
