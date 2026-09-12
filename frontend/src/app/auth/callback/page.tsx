'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { TrendingUp } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';

export default function AuthCallbackPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Get tokens from URL params
    const params = new URLSearchParams(window.location.search);
    const accessToken = params.get('access_token');
    const refreshToken = params.get('refresh_token');
    const expiresIn = params.get('expires_in');
    const errorParam = params.get('error');
    const twoFactorChallenge = params.get('two_factor_challenge');

    if (errorParam) {
      setError(errorParam);
      return;
    }

    if (twoFactorChallenge) {
      // Google verified the first factor; the login page collects the 2FA code
      router.replace(`/login?two_factor_challenge=${encodeURIComponent(twoFactorChallenge)}`);
      return;
    }

    if (accessToken && refreshToken) {
      // Store tokens in localStorage
      localStorage.setItem('access_token', accessToken);
      localStorage.setItem('refresh_token', refreshToken);
      localStorage.setItem('isAuthenticated', 'true');

      // Set cookies for middleware
      try {
        const payload = JSON.parse(atob(accessToken.split('.')[1]));
        const maxAge = payload.exp ? payload.exp - Math.floor(Date.now() / 1000) : 86400;
        document.cookie = `tensor_access_token=${accessToken}; path=/; max-age=${maxAge}; SameSite=Lax`;
        document.cookie = `tensor_refresh_token=${refreshToken}; path=/; max-age=604800; SameSite=Lax`;

        // Store user info from token
        if (payload.email) {
          localStorage.setItem('user', JSON.stringify({
            email: payload.email,
            id: payload.sub,
          }));
        }
      } catch {
        document.cookie = `tensor_access_token=${accessToken}; path=/; max-age=86400; SameSite=Lax`;
        document.cookie = `tensor_refresh_token=${refreshToken}; path=/; max-age=604800; SameSite=Lax`;
      }

      // Redirect to home
      router.push('/');
    } else {
      setError('No authentication tokens received');
    }
  }, [router]);

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-background to-muted p-4">
        <Card className="w-full max-w-md">
          <CardContent className="p-6 text-center">
            <div className="mx-auto mb-4 h-12 w-12 rounded-xl bg-red-500 flex items-center justify-center">
              <TrendingUp className="h-7 w-7 text-white" />
            </div>
            <h2 className="text-xl font-semibold text-red-600 mb-2">Authentication Failed</h2>
            <p className="text-muted-foreground mb-4">{error}</p>
            <a href="/login" className="text-primary hover:underline">
              Back to Login
            </a>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-background to-muted p-4">
      <Card className="w-full max-w-md">
        <CardContent className="p-6 text-center">
          <div className="mx-auto mb-4 h-12 w-12 rounded-xl bg-primary flex items-center justify-center">
            <TrendingUp className="h-7 w-7 text-primary-foreground" />
          </div>
          <h2 className="text-xl font-semibold mb-2">Authenticating...</h2>
          <p className="text-muted-foreground">Please wait while we sign you in.</p>
          <div className="mt-4">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto"></div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
