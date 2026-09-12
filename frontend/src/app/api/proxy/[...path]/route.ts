/**
 * Vriddhi - API Proxy Route
 *
 * Proxies requests to the backend API, automatically including
 * authentication tokens from httpOnly cookies.
 */

import { NextRequest, NextResponse } from 'next/server';

// NEXT_PUBLIC_API_URL already ends in /api/v1, so `${API_URL}/api/auth/...`
// resolved to /api/v1/api/auth/... - a 404. Resolving an absolute path
// against the URL replaces the base path, which is how the proxy route
// builds its targets too.
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';
const API_VERSION = process.env.NEXT_PUBLIC_API_VERSION || 'v1';

// Methods that may have a body
const METHODS_WITH_BODY = ['POST', 'PUT', 'PATCH'];

async function proxyRequest(
  request: NextRequest,
  params: { path: string[] }
): Promise<NextResponse> {
  try {
    // Build the target URL
    const path = params.path.join('/');
    const targetUrl = new URL(`/api/${API_VERSION}/${path}`, API_URL);

    // Copy search params
    request.nextUrl.searchParams.forEach((value, key) => {
      targetUrl.searchParams.append(key, value);
    });

    // Get auth token from cookie
    const accessToken = request.cookies.get('tensor_access_token')?.value;

    // Build headers
    const headers: HeadersInit = {
      'Content-Type': request.headers.get('content-type') || 'application/json',
      'X-Request-ID': request.headers.get('x-request-id') || crypto.randomUUID(),
    };

    // Add authorization header if token exists
    if (accessToken) {
      headers['Authorization'] = `Bearer ${accessToken}`;
    }

    // Copy additional headers
    const forwardHeaders = ['accept', 'accept-language', 'x-timezone'];
    forwardHeaders.forEach((header) => {
      const value = request.headers.get(header);
      if (value) {
        headers[header] = value;
      }
    });

    // Prepare request options
    const fetchOptions: RequestInit = {
      method: request.method,
      headers,
    };

    // Add body for applicable methods
    if (METHODS_WITH_BODY.includes(request.method)) {
      const contentType = request.headers.get('content-type') || '';

      if (contentType.includes('application/json')) {
        fetchOptions.body = JSON.stringify(await request.json());
      } else if (contentType.includes('multipart/form-data')) {
        // Let fetch handle multipart
        fetchOptions.body = await request.formData();
        // Remove Content-Type to let fetch set it with boundary
        delete (headers as Record<string, string>)['Content-Type'];
      } else {
        fetchOptions.body = await request.text();
      }
    }

    // Make request to backend
    const response = await fetch(targetUrl.toString(), fetchOptions);

    // Get response body
    const contentType = response.headers.get('content-type') || '';
    let body: BodyInit;

    if (contentType.includes('application/json')) {
      body = JSON.stringify(await response.json());
    } else if (contentType.includes('application/octet-stream')) {
      body = new Uint8Array(await response.arrayBuffer());
    } else {
      body = await response.text();
    }

    // Build response
    const nextResponse = new NextResponse(body, {
      status: response.status,
      statusText: response.statusText,
    });

    // Copy response headers
    const copyHeaders = [
      'content-type',
      'content-disposition',
      'x-request-id',
      'x-response-time',
    ];
    copyHeaders.forEach((header) => {
      const value = response.headers.get(header);
      if (value) {
        nextResponse.headers.set(header, value);
      }
    });

    // Handle 401 responses (token expired)
    if (response.status === 401) {
      // Try to refresh token
      const refreshToken = request.cookies.get('tensor_refresh_token')?.value;

      if (refreshToken) {
        try {
          const refreshResponse = await fetch(new URL('/api/v1/auth/refresh', API_URL), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: refreshToken }),
          });

          if (refreshResponse.ok) {
            const refreshData = await refreshResponse.json();

            // Retry original request with new token
            headers['Authorization'] = `Bearer ${refreshData.access_token}`;
            const retryResponse = await fetch(targetUrl.toString(), {
              ...fetchOptions,
              headers,
            });

            const retryBody = await retryResponse.text();
            const retryNextResponse = new NextResponse(retryBody, {
              status: retryResponse.status,
              statusText: retryResponse.statusText,
            });

            // Set new token cookie
            retryNextResponse.cookies.set('tensor_access_token', refreshData.access_token, {
              httpOnly: true,
              secure: process.env.NODE_ENV === 'production',
              sameSite: 'lax',
              path: '/',
              maxAge: 60 * 60,
            });

            if (refreshData.refresh_token) {
              retryNextResponse.cookies.set('tensor_refresh_token', refreshData.refresh_token, {
                httpOnly: true,
                secure: process.env.NODE_ENV === 'production',
                sameSite: 'lax',
                path: '/',
                maxAge: 60 * 60 * 24 * 7,
              });
            }

            return retryNextResponse;
          }
        } catch {
          // Continue with 401 response
        }
      }

      // Clear invalid cookies
      nextResponse.cookies.set('tensor_access_token', '', {
        httpOnly: true,
        secure: process.env.NODE_ENV === 'production',
        sameSite: 'lax',
        path: '/',
        maxAge: 0,
      });
    }

    return nextResponse;
  } catch (error) {
    console.error('API proxy error:', error);
    return NextResponse.json(
      { error: 'Failed to connect to backend service' },
      { status: 502 }
    );
  }
}

// Export handlers for all HTTP methods
export async function GET(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, params);
}

export async function POST(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, params);
}

export async function PUT(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, params);
}

export async function PATCH(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, params);
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: { path: string[] } }
) {
  return proxyRequest(request, params);
}
