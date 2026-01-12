/**
 * Tensor Portfolio - Logout API Route
 *
 * Handles logout by clearing authentication cookies.
 */

import { NextRequest, NextResponse } from 'next/server';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export async function POST(request: NextRequest) {
  try {
    // Get access token from cookie to invalidate on backend
    const accessToken = request.cookies.get('tensor_access_token')?.value;

    // Notify backend of logout (optional - for token invalidation)
    if (accessToken) {
      try {
        await fetch(`${API_URL}/api/auth/logout`, {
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
