'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

/**
 * Dashboard page - redirects to portfolio as the main view
 */
export default function DashboardPage() {
  const router = useRouter();

  useEffect(() => {
    // Redirect to portfolio page which serves as the main dashboard
    router.replace('/portfolio');
  }, [router]);

  return (
    <div className="flex items-center justify-center min-h-screen">
      <div className="text-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto"></div>
        <p className="mt-4 text-muted-foreground">Loading dashboard...</p>
      </div>
    </div>
  );
}
