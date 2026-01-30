'use client';

import { useState, useRef, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Bell, Search, User, Moon, Sun, Monitor, LogOut, Settings, ChevronRight, AlertTriangle, TrendingUp, CheckCircle, RefreshCw, Clock, Activity, Zap, HelpCircle } from 'lucide-react';
import { Button } from './button';
import { useUIStore } from '@/lib/store';
import { SyncPanel } from '@/components/portfolio/sync-panel';
import { useTour } from '@/components/ui/product-tour';
import { DASHBOARD_TOUR_ID } from '@/lib/tour-config';
import { api } from '@/lib/api';
import { getMarketStatus, getISTTimeString, type MarketStatus } from '@/lib/market-status';

interface Notification {
  id: string;
  type: 'alert' | 'success' | 'info' | 'risk';
  title: string;
  message: string;
  time: string;
  read: boolean;
}

export function Header() {
  const { theme, setTheme } = useUIStore();
  const [showNotifications, setShowNotifications] = useState(false);
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [notificationsLoading, setNotificationsLoading] = useState(false);
  const router = useRouter();
  const { resetTour } = useTour(DASHBOARD_TOUR_ID);

  const notificationRef = useRef<HTMLDivElement>(null);
  const userMenuRef = useRef<HTMLDivElement>(null);

  // Get user from localStorage
  const [user, setUser] = useState<{ name: string; email: string } | null>(null);

  // Market status
  const [marketStatus, setMarketStatus] = useState<MarketStatus>(() => getMarketStatus());
  const [istTime, setIstTime] = useState<string>('');

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const storedUser = localStorage.getItem('user');
      if (storedUser) {
        setUser(JSON.parse(storedUser));
      }
    }
  }, []);

  // Update market status every minute
  useEffect(() => {
    const updateMarketStatus = () => {
      setMarketStatus(getMarketStatus());
      setIstTime(getISTTimeString());
    };

    // Initial update
    updateMarketStatus();

    // Update every minute
    const interval = setInterval(updateMarketStatus, 60000);
    return () => clearInterval(interval);
  }, []);

  // Fetch notifications from API
  useEffect(() => {
    const fetchNotifications = async () => {
      setNotificationsLoading(true);
      try {
        const data = await api.getNotifications(1, 10);
        const mapped = (data.notifications || []).map((n: any) => ({
          id: n.id,
          type: n.notification_type || 'info',
          title: n.title,
          message: n.message,
          time: n.created_at ? new Date(n.created_at).toLocaleDateString() : '',
          read: n.is_read || false,
        }));
        setNotifications(mapped);
      } catch {
        // API failed - show empty state, don't use mock data
        setNotifications([]);
      } finally {
        setNotificationsLoading(false);
      }
    };

    fetchNotifications();
  }, []);

  // Close dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (notificationRef.current && !notificationRef.current.contains(event.target as Node)) {
        setShowNotifications(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) {
        setShowUserMenu(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const toggleTheme = () => {
    // Cycle through: light -> dark -> system -> light
    const nextTheme = theme === 'light' ? 'dark' : theme === 'dark' ? 'system' : 'light';
    setTheme(nextTheme);

    // Apply theme to document
    if (typeof document !== 'undefined') {
      const root = document.documentElement;
      if (nextTheme === 'system') {
        const systemDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        root.classList.toggle('dark', systemDark);
      } else {
        root.classList.toggle('dark', nextTheme === 'dark');
      }
    }
  };

  const handleLogout = () => {
    // Clear localStorage
    localStorage.removeItem('user');
    localStorage.removeItem('isAuthenticated');

    // Clear auth cookies
    document.cookie = 'tensor_access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT';
    document.cookie = 'tensor_refresh_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT';

    window.location.href = '/login';
  };

  const markAllRead = () => {
    setNotifications(notifications.map(n => ({ ...n, read: true })));
  };

  const unreadCount = notifications.filter(n => !n.read).length;

  const getNotificationIcon = (type: string) => {
    switch (type) {
      case 'alert':
        return <AlertTriangle className="h-4 w-4 text-yellow-500" />;
      case 'success':
        return <TrendingUp className="h-4 w-4 text-green-500" />;
      case 'risk':
        return <Zap className="h-4 w-4 text-red-500" />;
      default:
        return <CheckCircle className="h-4 w-4 text-blue-500" />;
    }
  };

  const handleViewAllNotifications = () => {
    setShowNotifications(false);
    router.push('/notifications');
  };

  const handleMarkNotificationRead = (notificationId: string) => {
    setNotifications(notifications.map(n =>
      n.id === notificationId ? { ...n, read: true } : n
    ));
  };

  return (
    <header className="flex h-16 items-center justify-between border-b bg-card px-6">
      {/* Search */}
      <div className="flex items-center gap-4 flex-1 max-w-md">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search stocks, funds..."
            className="h-9 w-full rounded-md border bg-background pl-9 pr-4 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-2">
        {/* Market Status */}
        <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-full bg-muted text-xs" title={marketStatus.nextEvent}>
          <span className={`h-2 w-2 rounded-full ${marketStatus.isOpen ? 'bg-green-500 animate-pulse' : 'bg-red-500'}`} />
          <span>{marketStatus.isOpen ? 'Market Open' : 'Market Closed'}</span>
        </div>

        {/* IST Time */}
        {istTime && (
          <div className="hidden lg:flex items-center gap-1.5 px-2 py-1 text-xs text-muted-foreground">
            <Clock className="h-3.5 w-3.5" />
            <span>{istTime}</span>
          </div>
        )}

        {/* Sync Status (Compact) */}
        <div className="hidden lg:block">
          <SyncPanel portfolioId="primary" compact />
        </div>

        {/* Theme Toggle */}
        <Button variant="ghost" size="icon" onClick={toggleTheme} title={`Theme: ${theme}`}>
          {theme === 'dark' ? (
            <Sun className="h-5 w-5" />
          ) : theme === 'system' ? (
            <Monitor className="h-5 w-5" />
          ) : (
            <Moon className="h-5 w-5" />
          )}
        </Button>

        {/* Notifications */}
        <div className="relative" ref={notificationRef}>
          <Button
            variant="ghost"
            size="icon"
            className="relative"
            onClick={() => {
              setShowNotifications(!showNotifications);
              setShowUserMenu(false);
            }}
          >
            <Bell className="h-5 w-5" />
            {unreadCount > 0 && (
              <span className="absolute -right-0.5 -top-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-red-500 text-[10px] font-medium text-white">
                {unreadCount > 9 ? '9+' : unreadCount}
              </span>
            )}
          </Button>

          {/* Notifications Dropdown */}
          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 rounded-lg border bg-card shadow-lg z-50">
              <div className="flex items-center justify-between p-3 border-b">
                <h3 className="font-semibold">Notifications</h3>
                {unreadCount > 0 && (
                  <button
                    className="text-xs text-primary hover:underline"
                    onClick={markAllRead}
                  >
                    Mark all read
                  </button>
                )}
              </div>
              <div className="max-h-80 overflow-y-auto">
                {notifications.length === 0 ? (
                  <div className="p-4 text-center text-muted-foreground text-sm">
                    No notifications
                  </div>
                ) : (
                  notifications.slice(0, 3).map((notification) => (
                    <div
                      key={notification.id}
                      className={`p-3 border-b last:border-0 hover:bg-muted/50 cursor-pointer ${
                        !notification.read ? 'bg-primary/5' : ''
                      }`}
                      onClick={() => handleMarkNotificationRead(notification.id)}
                    >
                      <div className="flex gap-3">
                        <div className="mt-0.5">
                          {getNotificationIcon(notification.type)}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <p className="text-sm font-medium">{notification.title}</p>
                            {!notification.read && (
                              <span className="h-2 w-2 rounded-full bg-primary flex-shrink-0" />
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground mt-0.5">
                            {notification.message}
                          </p>
                          <p className="text-xs text-muted-foreground mt-1">
                            {notification.time}
                          </p>
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
              <div className="p-2 border-t">
                <button
                  onClick={handleViewAllNotifications}
                  className="w-full flex items-center justify-center gap-2 text-sm text-primary hover:bg-primary/5 py-2 rounded-md transition-colors"
                >
                  View all notifications
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* User Menu */}
        <div className="relative" ref={userMenuRef}>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => {
              setShowUserMenu(!showUserMenu);
              setShowNotifications(false);
            }}
          >
            <User className="h-5 w-5" />
          </Button>

          {/* User Menu Dropdown */}
          {showUserMenu && (
            <div className="absolute right-0 mt-2 w-56 rounded-lg border bg-card shadow-lg z-50">
              <div className="p-3 border-b">
                <p className="font-medium">{user?.name || 'User'}</p>
                <p className="text-xs text-muted-foreground">{user?.email || 'user@example.com'}</p>
              </div>
              <div className="py-1">
                <button
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted"
                  onClick={() => {
                    setShowUserMenu(false);
                    resetTour();
                  }}
                >
                  <HelpCircle className="h-4 w-4" />
                  Take a Tour
                </button>
                <button
                  className="w-full flex items-center justify-between px-3 py-2 text-sm hover:bg-muted"
                  onClick={() => window.location.href = '/settings'}
                >
                  <span className="flex items-center gap-2">
                    <Settings className="h-4 w-4" />
                    Settings
                  </span>
                  <ChevronRight className="h-4 w-4 text-muted-foreground" />
                </button>
                <button
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-muted"
                  onClick={handleLogout}
                >
                  <LogOut className="h-4 w-4" />
                  Sign out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
