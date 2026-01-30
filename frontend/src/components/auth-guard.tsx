'use client';

import { useEffect, useState, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import { MobileNav } from './ui/mobile-nav';
import { MobileMenu } from './ui/mobile-menu';
import { getMarketStatus, type MarketStatus } from '@/lib/market-status';

interface AuthGuardProps {
  children: React.ReactNode;
  sidebar: React.ReactNode;
  header: React.ReactNode;
}

// Routes that don't require authentication
const publicRoutes = ['/login', '/signup', '/forgot-password'];

export function AuthGuard({ children, sidebar, header }: AuthGuardProps) {
  const pathname = usePathname();
  const [isAuthenticated, setIsAuthenticated] = useState<boolean | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    // Check authentication status from localStorage
    const checkAuth = () => {
      if (typeof window !== 'undefined') {
        const authStatus = localStorage.getItem('isAuthenticated');
        setIsAuthenticated(authStatus === 'true');
        setIsLoading(false);
      }
    };

    checkAuth();
  }, [pathname]);

  const handleMenuOpen = useCallback(() => {
    setMobileMenuOpen(true);
  }, []);

  const handleMenuClose = useCallback(() => {
    setMobileMenuOpen(false);
  }, []);

  // Still loading - show nothing to prevent flash
  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  // Public route (login, etc.) - render without sidebar/header
  const isPublicRoute = publicRoutes.some(route => pathname?.startsWith(route));

  if (isPublicRoute) {
    return <>{children}</>;
  }

  // Protected route but not authenticated - redirect to login
  if (!isAuthenticated) {
    if (typeof window !== 'undefined') {
      window.location.href = '/login';
    }
    return (
      <div className="flex h-screen items-center justify-center bg-background">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  // Authenticated - render with responsive layout
  return (
    <div className="flex h-screen overflow-hidden">
      {/* Desktop sidebar - hidden on mobile */}
      <div className="hidden md:block">
        {sidebar}
      </div>

      {/* Main content area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Desktop header - hidden on mobile */}
        <div className="hidden md:block">
          {header}
        </div>

        {/* Mobile header */}
        <MobileHeader />

        {/* Main content with bottom padding for mobile nav */}
        <main className="flex-1 overflow-y-auto bg-muted/30 p-4 md:p-6 pb-20 md:pb-6">
          {children}
        </main>
      </div>

      {/* Mobile bottom navigation */}
      <MobileNav onMenuClick={handleMenuOpen} />

      {/* Mobile slide-out menu */}
      <MobileMenu isOpen={mobileMenuOpen} onClose={handleMenuClose} />
    </div>
  );
}

// Simple mobile header with app name
function MobileHeader() {
  const [marketStatus, setMarketStatus] = useState<MarketStatus>(() => getMarketStatus());

  useEffect(() => {
    const updateMarketStatus = () => {
      setMarketStatus(getMarketStatus());
    };

    // Update every minute
    const interval = setInterval(updateMarketStatus, 60000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="flex md:hidden items-center justify-between h-14 px-4 border-b bg-card">
      <div className="flex items-center gap-2">
        <div className="h-7 w-7 rounded-lg bg-primary flex items-center justify-center">
          <svg
            className="h-4 w-4 text-primary-foreground"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"
            />
          </svg>
        </div>
        <span className="font-bold text-lg">Vriddhi</span>
      </div>

      {/* Market status indicator */}
      <div className="flex items-center gap-1.5 px-2 py-1 rounded-full bg-muted text-xs">
        <span className={`h-1.5 w-1.5 rounded-full ${marketStatus.isOpen ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
        <span>{marketStatus.isOpen ? 'Open' : 'Closed'}</span>
      </div>
    </header>
  );
}
