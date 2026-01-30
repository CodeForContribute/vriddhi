'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  LineChart,
  Briefcase,
  TrendingUp,
  Activity,
  Receipt,
  Settings,
  Link2,
  ChevronLeft,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useUIStore } from '@/lib/store';
import { Button } from './button';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard, tourId: 'sidebar-dashboard' },
  { name: 'Markets', href: '/markets', icon: LineChart, tourId: 'sidebar-markets' },
  { name: 'Portfolio', href: '/portfolio', icon: Briefcase, tourId: 'sidebar-portfolio' },
  { name: 'Optimize', href: '/optimize', icon: TrendingUp, tourId: 'sidebar-optimize' },
  { name: 'Risk Analytics', href: '/risk', icon: Activity, tourId: 'sidebar-risk' },
  { name: 'Tax Center', href: '/tax', icon: Receipt, tourId: 'sidebar-tax' },
  { name: 'Brokers', href: '/settings/brokers', icon: Link2, tourId: 'sidebar-brokers' },
  { name: 'Settings', href: '/settings', icon: Settings, tourId: 'sidebar-settings' },
];

export function Sidebar() {
  const pathname = usePathname();
  const { sidebarOpen, toggleSidebar } = useUIStore();

  return (
    <div
      className={cn(
        'flex flex-col border-r bg-card transition-all duration-300',
        sidebarOpen ? 'w-64' : 'w-16'
      )}
    >
      {/* Logo */}
      <div className="flex h-16 items-center justify-between border-b px-4">
        {sidebarOpen && (
          <Link href="/" className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center">
              <TrendingUp className="h-5 w-5 text-primary-foreground" />
            </div>
            <span className="font-bold">Vriddhi</span>
          </Link>
        )}
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleSidebar}
          className={cn(!sidebarOpen && 'mx-auto')}
        >
          <ChevronLeft
            className={cn(
              'h-4 w-4 transition-transform',
              !sidebarOpen && 'rotate-180'
            )}
          />
        </Button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 p-2">
        {navigation.map((item) => {
          // Check if this is an exact match, or a child route
          // For /settings, only match exact path (not /settings/brokers)
          const isActive = pathname === item.href ||
            (item.href !== '/' && item.href !== '/settings' && pathname.startsWith(item.href + '/'));
          
          return (
            <Link
              key={item.name}
              href={item.href}
              data-tour={item.tourId}
              className={cn(
                'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-primary text-primary-foreground'
                  : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                !sidebarOpen && 'justify-center px-2'
              )}
            >
              <item.icon className="h-5 w-5 flex-shrink-0" />
              {sidebarOpen && <span>{item.name}</span>}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      {sidebarOpen && (
        <div className="border-t p-4">
          <p className="text-xs text-muted-foreground">
            Vriddhi v1.0.0
          </p>
        </div>
      )}
    </div>
  );
}
