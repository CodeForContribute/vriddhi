'use client';

import { useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';
import { TopNav } from './ui/top-nav';

interface AuthGuardProps {
  children: React.ReactNode;
}

// Routes that render without the app shell
const publicRoutes = ['/login', '/signup', '/forgot-password', '/auth/callback'];

export function AuthGuard({ children }: AuthGuardProps) {
  const pathname = usePathname();
  const [isAuthenticated, setIsAuthenticated] = useState<boolean | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      setIsAuthenticated(localStorage.getItem('isAuthenticated') === 'true');
      setIsLoading(false);
    }
  }, [pathname]);

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="h-8 w-8 animate-spin rounded-full border-b-2 border-primary" />
      </div>
    );
  }

  const isPublicRoute = publicRoutes.some((route) => pathname?.startsWith(route));
  if (isPublicRoute) {
    return <>{children}</>;
  }

  if (!isAuthenticated) {
    if (typeof window !== 'undefined') {
      window.location.href = '/login';
    }
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="h-8 w-8 animate-spin rounded-full border-b-2 border-primary" />
      </div>
    );
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <TopNav />
      <main className="flex-1 overflow-y-auto bg-muted/30 p-4 md:p-6">{children}</main>
    </div>
  );
}
