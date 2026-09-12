/**
 * Vriddhi - Logout API Route
 *
 * Handles logout by clearing authentication cookies.
 */

import { NextRequest, NextResponse } from 'next/server';

// NEXT_PUBLIC_API_URL already ends in /api/v1, so `${API_URL}/api/auth/...`
// resolved to /api/v1/api/auth/... - a 404. Resolving an absolute path
// against the URL replaces the base path, which is how the proxy route
// builds its targets too.
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export async function POST(request: NextRequest) {
  try {
    // Get access token from cookie to invalidate on backend
    const accessToken = request.cookies.get('tensor_access_token')?.value;

    // Notify backend of logout (optional - for token invalidation)
    if (accessToken) {
      try {
        await fetch(new URL('/api/v1/auth/logout', API_URL), {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${accessToken}`,
          },
        });
      } catch {
        // Continue even if backend call fails
      }
    }

    // Create response
    const response = NextResponse.json({ success: true });

    // Clear all auth cookies
    response.cookies.set('tensor_access_token', '', {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      path: '/',
      maxAge: 0, // Expire immediately
    });

    response.cookies.set('tensor_refresh_token', '', {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
      path: '/',
      maxAge: 0, // Expire immediately
    });

    return response;
  } catch (error) {
    console.error('Logout error:', error);
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    );
  }
}
