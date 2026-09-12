'use client';

import { useState, useEffect } from 'react';
import { TrendingUp, Mail, Lock, Eye, EyeOff } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

// Set both to offer a demo sign-in; the button is hidden otherwise.
const DEMO_EMAIL = process.env.NEXT_PUBLIC_DEMO_EMAIL || '';
const DEMO_PASSWORD = process.env.NEXT_PUBLIC_DEMO_PASSWORD || '';
const DEMO_AVAILABLE = Boolean(DEMO_EMAIL && DEMO_PASSWORD);

console.log('API_BASE_URL:', API_BASE_URL);

export default function LoginPage() {
  const [redirectUrl, setRedirectUrl] = useState('/');
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [isSignUp, setIsSignUp] = useState(false);
  const [formData, setFormData] = useState({
    email: '',
    password: '',
    name: '',
  });
  const [error, setError] = useState('');
  // Set when the password (or Google) step passed but the account has 2FA on
  const [twoFactorChallenge, setTwoFactorChallenge] = useState<string | null>(null);
  const [twoFactorCode, setTwoFactorCode] = useState('');

  useEffect(() => {
    // Get redirect URL from query params on client side
    const params = new URLSearchParams(window.location.search);
    const redirect = params.get('redirect');
    if (redirect) {
      setRedirectUrl(redirect);
    }
    // Google sign-in for a 2FA account lands here via /auth/callback
    const challenge = params.get('two_factor_challenge');
    if (challenge) {
      setTwoFactorChallenge(challenge);
    }
  }, []);

  const errorMessageFrom = (errorData: any, fallback: string) => {
    if (Array.isArray(errorData?.detail)) {
      // Pydantic validation error format: [{loc: [...], msg: "...", type: "..."}]
      return errorData.detail.map((e: any) => e.msg).join('. ');
    }
    if (typeof errorData?.detail === 'string') return errorData.detail;
    if (typeof errorData?.detail?.message === 'string') return errorData.detail.message;
    return fallback;
  };

  const completeLogin = async (data: { access_token: string; refresh_token: string }) => {
    const userResponse = await fetch(`${API_BASE_URL}/auth/me`, {
      headers: { 'Authorization': `Bearer ${data.access_token}` },
    });
    const user = userResponse.ok ? await userResponse.json() : { email: formData.email };

    setAuthTokens(data.access_token, data.refresh_token, user);
    window.location.href = redirectUrl;
  };

  const handleTwoFactorSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    try {
      const response = await fetch(`${API_BASE_URL}/auth/2fa/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ challenge_token: twoFactorChallenge, code: twoFactorCode.trim() }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const message = errorMessageFrom(errorData, 'Invalid code');
        if (response.status === 401 && message !== 'Invalid code') {
          // Challenge expired or already used: start over from the password step
          setTwoFactorChallenge(null);
          setTwoFactorCode('');
        }
        throw new Error(message);
      }

      await completeLogin(await response.json());
    } catch (err: any) {
      setError(err.message || 'Verification failed. Please try again.');
      setIsLoading(false);
    }
  };

  const setAuthTokens = (accessToken: string, refreshToken: string, user: any) => {
    // Store tokens in localStorage for API calls
    localStorage.setItem('access_token', accessToken);
    localStorage.setItem('refresh_token', refreshToken);
    localStorage.setItem('user', JSON.stringify(user));
    localStorage.setItem('isAuthenticated', 'true');

    // Set cookies for middleware (extract exp from token)
    try {
      const payload = JSON.parse(atob(accessToken.split('.')[1]));
      const maxAge = payload.exp ? payload.exp - Math.floor(Date.now() / 1000) : 86400;
      document.cookie = `tensor_access_token=${accessToken}; path=/; max-age=${maxAge}; SameSite=Lax`;
      document.cookie = `tensor_refresh_token=${refreshToken}; path=/; max-age=604800; SameSite=Lax`;
    } catch {
      document.cookie = `tensor_access_token=${accessToken}; path=/; max-age=86400; SameSite=Lax`;
      document.cookie = `tensor_refresh_token=${refreshToken}; path=/; max-age=604800; SameSite=Lax`;
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    try {
      if (isSignUp) {
        // Register new user
        const registerResponse = await fetch(`${API_BASE_URL}/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: formData.email,
            password: formData.password,
            full_name: formData.name,
          }),
        });

        if (!registerResponse.ok) {
          const errorData = await registerResponse.json();
          // Handle validation errors (array format) and simple errors (string format)
          let errorMessage = 'Registration failed';
          if (Array.isArray(errorData.detail)) {
            // Pydantic validation error format: [{loc: [...], msg: "...", type: "..."}]
            errorMessage = errorData.detail.map((e: any) => e.msg).join('. ');
          } else if (typeof errorData.detail === 'string') {
            errorMessage = errorData.detail;
          }
          throw new Error(errorMessage);
        }

        const data = await registerResponse.json();
        setAuthTokens(data.access_token, data.refresh_token, data.user);
        window.location.href = redirectUrl;
      } else {
        // Login existing user
        console.log('Attempting login to:', `${API_BASE_URL}/auth/login`);
        const loginResponse = await fetch(`${API_BASE_URL}/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: new URLSearchParams({
            username: formData.email,
            password: formData.password,
          }),
        });

        if (!loginResponse.ok) {
          const errorData = await loginResponse.json();
          if (errorData?.detail?.code === 'two_factor_required') {
            setTwoFactorChallenge(errorData.detail.challenge_token);
            setIsLoading(false);
            return;
          }
          throw new Error(errorMessageFrom(errorData, 'Invalid credentials'));
        }

        await completeLogin(await loginResponse.json());
      }
    } catch (err: any) {
      console.error('Login error:', err);
      setError(err.message || 'Authentication failed. Please try again.');
      setIsLoading(false);
    }
  };

  const handleGoogleLogin = async () => {
    setIsLoading(true);
    setError('');

    try {
      // Get Google OAuth URL from backend
      const response = await fetch(`${API_BASE_URL}/auth/google/login?redirect_uri=${encodeURIComponent(window.location.origin + '/auth/callback')}`);

      if (!response.ok) {
        const errorData = await response.json();
        let errorMessage = 'Failed to initiate Google login';
        if (Array.isArray(errorData.detail)) {
          errorMessage = errorData.detail.map((e: any) => e.msg).join('. ');
        } else if (typeof errorData.detail === 'string') {
          errorMessage = errorData.detail;
        }
        throw new Error(errorMessage);
      }

      const data = await response.json();

      // Redirect to Google OAuth
      window.location.href = data.auth_url;
    } catch (err: any) {
      console.error('Google login error:', err);
      setError(err.message || 'Failed to initiate Google login');
      setIsLoading(false);
    }
  };

  // The demo button used to hardcode test@example.com / TestPass123, an
  // account that exists in no environment, so it always failed with "Demo
  // account not available". It now only appears when one is configured.
  const handleDemoLogin = async () => {
    setIsLoading(true);
    setError('');

    try {
      // Login with test account
      const loginResponse = await fetch(`${API_BASE_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
          username: DEMO_EMAIL,
          password: DEMO_PASSWORD,
        }),
      });

      if (!loginResponse.ok) {
        throw new Error('Demo account not available');
      }

      const data = await loginResponse.json();
      const user = { email: 'test@example.com', full_name: 'Test User' };

      setAuthTokens(data.access_token, data.refresh_token, user);
      window.location.href = redirectUrl;
    } catch (err: any) {
      setError(err.message || 'Demo login failed');
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-background to-muted p-4 safe-area-top safe-area-bottom">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center pb-2 sm:pb-6">
          <div className="mx-auto mb-3 sm:mb-4 h-10 w-10 sm:h-12 sm:w-12 rounded-xl bg-primary flex items-center justify-center">
            <TrendingUp className="h-6 w-6 sm:h-7 sm:w-7 text-primary-foreground" />
          </div>
          <CardTitle className="text-xl sm:text-2xl">
            {isSignUp ? 'Create Account' : 'Welcome Back'}
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            {twoFactorChallenge
              ? 'Two-factor verification'
              : isSignUp
              ? 'Sign up to start optimizing your portfolio'
              : 'Sign in to your Vriddhi account'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {twoFactorChallenge ? (
          <form onSubmit={handleTwoFactorSubmit} className="space-y-3 sm:space-y-4">
            <div className="space-y-1.5 sm:space-y-2">
              <label className="text-xs sm:text-sm font-medium" htmlFor="two-factor-code">
                Authentication code
              </label>
              <input
                id="two-factor-code"
                type="text"
                inputMode="text"
                autoComplete="one-time-code"
                autoFocus
                value={twoFactorCode}
                onChange={(e) => setTwoFactorCode(e.target.value.slice(0, 16))}
                className="h-10 sm:h-11 w-full rounded-md border bg-background px-3 text-sm text-center tracking-widest focus:outline-none focus:ring-2 focus:ring-primary"
                placeholder="000000"
                required
              />
              <p className="text-xs text-muted-foreground">
                Enter the 6-digit code from your authenticator app, or one of your backup codes.
              </p>
            </div>

            {error && (
              <div className="text-sm text-red-500 text-center">{error}</div>
            )}

            <Button type="submit" className="w-full" disabled={isLoading || twoFactorCode.trim().length < 6}>
              {isLoading ? 'Verifying...' : 'Verify'}
            </Button>
            <Button
              type="button"
              variant="ghost"
              className="w-full text-muted-foreground"
              onClick={() => {
                setTwoFactorChallenge(null);
                setTwoFactorCode('');
                setError('');
              }}
            >
              Back to sign in
            </Button>
          </form>
          ) : (
          <>
          <form onSubmit={handleSubmit} className="space-y-3 sm:space-y-4">
            {isSignUp && (
              <div className="space-y-1.5 sm:space-y-2">
                <label className="text-xs sm:text-sm font-medium" htmlFor="name">
                  Full Name
                </label>
                <input
                  id="name"
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="h-10 sm:h-11 w-full rounded-md border bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                  placeholder="John Doe"
                  required={isSignUp}
                />
              </div>
            )}

            <div className="space-y-1.5 sm:space-y-2">
              <label className="text-xs sm:text-sm font-medium" htmlFor="email">
                Email
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  id="email"
                  type="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  className="h-10 sm:h-11 w-full rounded-md border bg-background pl-9 pr-3 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                  placeholder="you@example.com"
                  required
                />
              </div>
            </div>

            <div className="space-y-1.5 sm:space-y-2">
              <label className="text-xs sm:text-sm font-medium" htmlFor="password">
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  className="h-10 sm:h-11 w-full rounded-md border bg-background pl-9 pr-10 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                  placeholder="Enter your password"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground p-1"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>

            {error && (
              <div className="text-sm text-red-500 text-center">{error}</div>
            )}

            <Button type="submit" className="w-full" disabled={isLoading}>
              {isLoading ? 'Please wait...' : isSignUp ? 'Create Account' : 'Sign In'}
            </Button>
          </form>

          <div className="mt-4">
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-card px-2 text-muted-foreground">Or continue with</span>
              </div>
            </div>

            <Button
              type="button"
              variant="outline"
              className="w-full mt-4 flex items-center justify-center gap-2"
              onClick={handleGoogleLogin}
              disabled={isLoading}
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24">
                <path
                  fill="currentColor"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="currentColor"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="currentColor"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                />
                <path
                  fill="currentColor"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                />
              </svg>
              {isLoading ? 'Please wait...' : 'Sign in with Google'}
            </Button>

            {DEMO_AVAILABLE && (
              <Button
                type="button"
                variant="ghost"
                className="w-full mt-2 text-muted-foreground"
                onClick={handleDemoLogin}
                disabled={isLoading}
              >
                {isLoading ? 'Please wait...' : 'Try Demo Account'}
              </Button>
            )}
          </div>

          <p className="mt-6 text-center text-sm text-muted-foreground">
            {isSignUp ? 'Already have an account?' : "Don't have an account?"}{' '}
            <button
              type="button"
              onClick={() => setIsSignUp(!isSignUp)}
              className="text-primary hover:underline font-medium"
            >
              {isSignUp ? 'Sign In' : 'Sign Up'}
            </button>
          </p>
          </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
