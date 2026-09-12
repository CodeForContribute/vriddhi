'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useQuery } from '@tanstack/react-query';
import {
  LayoutDashboard,
  Briefcase,
  LineChart,
  TrendingUp,
  Activity,
  Receipt,
  Bell,
  Search,
  User,
  Moon,
  Sun,
  Monitor,
  LogOut,
  Settings,
  Link2,
  ChevronRight,
  AlertTriangle,
  CheckCircle,
  Zap,
  HelpCircle,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from './button';
import { useUIStore } from '@/lib/store';
import { SyncPanel } from '@/components/portfolio/sync-panel';
import { useTour } from '@/components/ui/product-tour';
import { DASHBOARD_TOUR_ID } from '@/lib/tour-config';
import { api } from '@/lib/api';
import { getMarketStatus, getISTTimeString, type MarketStatus } from '@/lib/market-status';

/**
 * The six working areas of the product, in the order a user moves through
 * them: what you hold, what the market is doing, what to change, what it
 * risks, what it costs in tax. Account configuration (brokers, settings)
 * lives in the account menu instead - it is setup, not navigation.
 */
const primaryNav = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard, tourId: 'sidebar-dashboard' },
  { name: 'Portfolio', href: '/portfolio', icon: Briefcase, tourId: 'sidebar-portfolio' },
  { name: 'Markets', href: '/markets', icon: LineChart, tourId: 'sidebar-markets' },
  { name: 'Optimize', href: '/optimize', icon: TrendingUp, tourId: 'sidebar-optimize' },
  { name: 'Risk', href: '/risk', icon: Activity, tourId: 'sidebar-risk' },
  { name: 'Tax', href: '/tax', icon: Receipt, tourId: 'sidebar-tax' },
];

interface Notification {
  id: string;
  type: 'alert' | 'success' | 'info' | 'risk';
  title: string;
  message: string;
  time: string;
  read: boolean;
}

function isRouteActive(pathname: string | null, href: string) {
  if (!pathname) return false;
  return href === '/' ? pathname === '/' : pathname === href || pathname.startsWith(href + '/');
}

export function TopNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, setTheme } = useUIStore();
  const { resetTour } = useTour(DASHBOARD_TOUR_ID);

  const [searchTerm, setSearchTerm] = useState('');
  const [openMenu, setOpenMenu] = useState<'notifications' | 'account' | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [unreadTotal, setUnreadTotal] = useState<number | null>(null);
  const [user, setUser] = useState<{ name?: string; email?: string } | null>(null);
  const [marketStatus, setMarketStatus] = useState<MarketStatus>(() => getMarketStatus());
  const [istTime, setIstTime] = useState('');

  const menuRef = useRef<HTMLDivElement>(null);
  const navRef = useRef<HTMLElement>(null);

  // Sync acts on the user's portfolio; without one there is nothing to sync.
  const { data: portfolios } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => (await api.portfolios.list()).data,
  });
  const portfolioId = portfolios?.[0]?.id;

  useEffect(() => {
    const stored = typeof window !== 'undefined' ? localStorage.getItem('user') : null;
    if (stored) {
      try {
        setUser(JSON.parse(stored));
      } catch {
        setUser(null);
      }
    }
  }, []);

  useEffect(() => {
    const tick = () => {
      setMarketStatus(getMarketStatus());
      setIstTime(getISTTimeString());
    };
    tick();
    const interval = setInterval(tick, 60000);
    return () => clearInterval(interval);
  }, []);

  const loadNotifications = useCallback(async () => {
    try {
      const data: any = await api.getNotifications(1, 10);
      setNotifications(
        (data.notifications || []).map((n: any) => ({
          id: n.id,
          type: n.notification_type || 'info',
          title: n.title,
          message: n.message,
          time: n.created_at ? new Date(n.created_at).toLocaleDateString() : '',
          // The API serialises this as `read`. Reading `is_read` gave
          // undefined for every row, so every notification counted as unread
          // and the badge sat on 9+ forever, even with none unread.
          read: Boolean(n.read),
        }))
      );
      // The server knows the real count across all pages; this list is only
      // the first ten.
      setUnreadTotal(typeof data.unread_count === 'number' ? data.unread_count : null);
    } catch {
      setNotifications([]);
      setUnreadTotal(null);
    }
  }, []);

  // Poll so results that finish while the user is elsewhere - an optimization
  // can take minutes - still surface without a page reload.
  useEffect(() => {
    loadNotifications();
    const interval = setInterval(loadNotifications, 30000);
    return () => clearInterval(interval);
  }, [loadNotifications]);

  // Close menus on outside click, on Escape, and whenever the route changes.
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setOpenMenu(null);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpenMenu(null);
    };
    document.addEventListener('mousedown', onClick);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onClick);
      document.removeEventListener('keydown', onKey);
    };
  }, []);

  useEffect(() => setOpenMenu(null), [pathname]);

  // Keep the current section visible when the tab rail is scrolled (narrow screens).
  useEffect(() => {
    navRef.current
      ?.querySelector('[aria-current="page"]')
      ?.scrollIntoView({ inline: 'center', block: 'nearest' });
  }, [pathname]);

  const unreadCount = unreadTotal ?? notifications.filter((n) => !n.read).length;

  const cycleTheme = () => {
    const next = theme === 'light' ? 'dark' : theme === 'dark' ? 'system' : 'light';
    setTheme(next);
    if (typeof document !== 'undefined') {
      const root = document.documentElement;
      root.classList.toggle(
        'dark',
        next === 'dark' ||
          (next === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
      );
    }
  };

  const signOut = async () => {
    // Revoke the session server-side first. Without this the refresh token
    // kept minting access tokens for a week after "signing out", so this
    // button cleared the browser and nothing else.
    try {
      await api.auth.logout();
    } catch {
      // An expired or already-revoked session still has to sign out locally.
    }
    localStorage.removeItem('user');
    localStorage.removeItem('isAuthenticated');
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    document.cookie = 'tensor_access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT';
    document.cookie = 'tensor_refresh_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT';
    window.location.href = '/login';
  };

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchTerm.trim();
    if (q) router.push(`/markets?q=${encodeURIComponent(q)}`);
  };

  const notificationIcon = (type: string) =>
    type === 'alert' ? (
      <AlertTriangle className="h-4 w-4 text-amber-500" />
    ) : type === 'success' ? (
      <TrendingUp className="h-4 w-4 text-emerald-500" />
    ) : type === 'risk' ? (
      <Zap className="h-4 w-4 text-red-500" />
    ) : (
      <CheckCircle className="h-4 w-4 text-primary" />
    );

  return (
    <header className="sticky top-0 z-40 border-b bg-card">
      {/* Row 1: identity and global tools */}
      <div className="flex h-14 items-center gap-3 px-4 md:px-6">
        <Link
          href="/"
          className="flex shrink-0 items-center gap-2 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary">
            <TrendingUp className="h-5 w-5 text-primary-foreground" />
          </span>
          <span className="hidden text-base font-bold sm:inline">Vriddhi</span>
        </Link>

        <form onSubmit={submitSearch} className="ml-1 min-w-0 flex-1 md:max-w-sm">
          <label htmlFor="global-search" className="sr-only">
            Search stocks and funds
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              id="global-search"
              type="search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search stocks, funds..."
              className="h-9 w-full rounded-md border bg-background pl-9 pr-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>
        </form>

        <div ref={menuRef} className="flex items-center gap-1">
          {/* Market clock: open/closed plus IST time, the first thing that
              decides whether acting now is even possible. */}
          <div
            className="flex shrink-0 items-center gap-2 rounded-full bg-muted px-3 py-1.5 text-xs"
            title={marketStatus.nextEvent}
          >
            <span
              className={cn(
                'h-2 w-2 rounded-full',
                marketStatus.isOpen ? 'bg-emerald-500 motion-safe:animate-pulse' : 'bg-muted-foreground'
              )}
            />
            <span className="font-medium">{marketStatus.isOpen ? 'Open' : 'Closed'}</span>
            {istTime && (
              <span className="hidden tabular-nums text-muted-foreground sm:inline">{istTime}</span>
            )}
          </div>

          {portfolioId && (
            <div className="hidden lg:block">
              <SyncPanel portfolioId={portfolioId} compact />
            </div>
          )}

          <Button variant="ghost" size="icon" onClick={cycleTheme} title={`Theme: ${theme}`}>
            {theme === 'light' ? (
              <Sun className="h-5 w-5" />
            ) : theme === 'dark' ? (
              <Moon className="h-5 w-5" />
            ) : (
              <Monitor className="h-5 w-5" />
            )}
            <span className="sr-only">Change theme</span>
          </Button>

          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              className="relative"
              aria-haspopup="menu"
              aria-expanded={openMenu === 'notifications'}
              onClick={() => setOpenMenu(openMenu === 'notifications' ? null : 'notifications')}
            >
              <Bell className="h-5 w-5" />
              {unreadCount > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-red-500 text-[10px] font-medium text-white">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
              <span className="sr-only">Notifications</span>
            </Button>

            {openMenu === 'notifications' && (
              <div className="absolute right-0 mt-2 w-80 rounded-lg border bg-card shadow-lg">
                <div className="flex items-center justify-between border-b p-3">
                  <h2 className="font-semibold">Notifications</h2>
                  {unreadCount > 0 && (
                    <button
                      className="text-xs text-primary hover:underline"
                      onClick={async () => {
                        setNotifications(notifications.map((n) => ({ ...n, read: true })));
                        try {
                          await api.notifications.markAllRead();
                        } finally {
                          loadNotifications();
                        }
                      }}
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-80 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="p-4 text-center text-sm text-muted-foreground">
                      Nothing yet. Alerts about your holdings will show up here.
                    </p>
                  ) : (
                    notifications.slice(0, 4).map((n) => (
                      <button
                        key={n.id}
                        onClick={async () => {
                          setNotifications(
                            notifications.map((x) => (x.id === n.id ? { ...x, read: true } : x))
                          );
                          if (!n.read) {
                            await api.notifications.markRead([n.id]).catch(() => {});
                          }
                        }}
                        className={cn(
                          'flex w-full gap-3 border-b p-3 text-left last:border-0 hover:bg-muted/50',
                          !n.read && 'bg-primary/5'
                        )}
                      >
                        <span className="mt-0.5">{notificationIcon(n.type)}</span>
                        <span className="min-w-0 flex-1">
                          <span className="block text-sm font-medium">{n.title}</span>
                          <span className="mt-0.5 block text-xs text-muted-foreground">{n.message}</span>
                          <span className="mt-1 block text-xs text-muted-foreground">{n.time}</span>
                        </span>
                      </button>
                    ))
                  )}
                </div>
                <div className="border-t p-2">
                  <Link
                    href="/notifications"
                    className="flex items-center justify-center gap-2 rounded-md py-2 text-sm text-primary hover:bg-primary/5"
                  >
                    View all notifications
                    <ChevronRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            )}
          </div>

          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              data-tour="sidebar-settings"
              aria-haspopup="menu"
              aria-expanded={openMenu === 'account'}
              onClick={() => setOpenMenu(openMenu === 'account' ? null : 'account')}
            >
              <User className="h-5 w-5" />
              <span className="sr-only">Account menu</span>
            </Button>

            {openMenu === 'account' && (
              <div className="absolute right-0 mt-2 w-60 rounded-lg border bg-card shadow-lg">
                <div className="border-b p-3">
                  <p className="truncate font-medium">{user?.name || 'Your account'}</p>
                  <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
                </div>
                <div className="py-1">
                  <Link
                    href="/settings/brokers"
                    className="flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted"
                  >
                    <Link2 className="h-4 w-4" />
                    Brokers
                  </Link>
                  <Link
                    href="/settings"
                    className="flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted"
                  >
                    <Settings className="h-4 w-4" />
                    Settings
                  </Link>
                  <button
                    className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-muted"
                    onClick={() => {
                      setOpenMenu(null);
                      resetTour();
                    }}
                  >
                    <HelpCircle className="h-4 w-4" />
                    Take a tour
                  </button>
                  <button
                    className="flex w-full items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-muted"
                    onClick={signOut}
                  >
                    <LogOut className="h-4 w-4" />
                    Sign out
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Row 2: the work areas. Scrolls horizontally rather than turning into
          a different navigation on small screens. */}
      <nav
        ref={navRef}
        aria-label="Primary"
        className="overflow-x-auto px-4 md:px-6 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {/* Equal-width slots: labels differ in length, so a fixed gap leaves
            the tabs at an uneven pitch (112px between the first pair, 74px
            between the last). One slot width gives a steady rhythm. */}
        <ul className="flex min-w-max items-stretch">
          {primaryNav.map((item) => {
            const active = isRouteActive(pathname, item.href);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  data-tour={item.tourId}
                  aria-current={active ? 'page' : undefined}
                  className={cn(
                    'flex min-w-[8.5rem] items-center justify-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                    active
                      ? 'border-primary text-foreground'
                      : 'border-transparent text-muted-foreground hover:text-foreground'
                  )}
                >
                  <item.icon className="h-4 w-4 shrink-0" />
                  {item.name}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
