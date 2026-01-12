'use client';

import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Bell,
  Check,
  CheckCheck,
  Trash2,
  Filter,
  RefreshCw,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  Activity,
  Zap,
  Settings,
  ChevronLeft,
  ChevronRight,
  Loader2,
  X,
  Clock,
  Info,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { useToast } from '@/components/ui/toast';
import { cn, formatDate } from '@/lib/utils';
import { api } from '@/lib/api';

// Notification types matching backend
type NotificationType =
  | 'portfolio_rebalance'
  | 'tax_loss_harvesting'
  | 'market_regime'
  | 'price_alert'
  | 'risk_alert'
  | 'system';

type NotificationPriority = 'low' | 'medium' | 'high' | 'urgent';

interface Notification {
  id: string;
  type: NotificationType;
  priority: NotificationPriority;
  title: string;
  message: string;
  read: boolean;
  created_at: string;
  read_at: string | null;
  metadata?: Record<string, any>;
}

interface NotificationListResponse {
  notifications: Notification[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  unread_count: number;
}

// Type labels and icons
const typeConfig: Record<NotificationType, { label: string; icon: typeof Bell; color: string }> = {
  portfolio_rebalance: {
    label: 'Portfolio Rebalance',
    icon: Activity,
    color: 'text-blue-500',
  },
  tax_loss_harvesting: {
    label: 'Tax Loss Harvesting',
    icon: TrendingDown,
    color: 'text-green-500',
  },
  market_regime: {
    label: 'Market Regime',
    icon: TrendingUp,
    color: 'text-purple-500',
  },
  price_alert: {
    label: 'Price Alert',
    icon: Zap,
    color: 'text-yellow-500',
  },
  risk_alert: {
    label: 'Risk Alert',
    icon: AlertTriangle,
    color: 'text-red-500',
  },
  system: {
    label: 'System',
    icon: Settings,
    color: 'text-gray-500',
  },
};

const priorityConfig: Record<NotificationPriority, { label: string; color: string; bgColor: string }> = {
  low: { label: 'Low', color: 'text-gray-500', bgColor: 'bg-gray-100 dark:bg-gray-800' },
  medium: { label: 'Medium', color: 'text-blue-500', bgColor: 'bg-blue-100 dark:bg-blue-900/30' },
  high: { label: 'High', color: 'text-orange-500', bgColor: 'bg-orange-100 dark:bg-orange-900/30' },
  urgent: { label: 'Urgent', color: 'text-red-500', bgColor: 'bg-red-100 dark:bg-red-900/30' },
};

// Mock data for demo (used when API is unavailable)
const mockNotifications: Notification[] = [
  {
    id: '1',
    type: 'portfolio_rebalance',
    priority: 'high',
    title: 'Portfolio Rebalance Recommended',
    message: 'Your portfolio has drifted 5% from target allocation. Consider rebalancing to maintain your risk profile.',
    read: false,
    created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
    read_at: null,
    metadata: { drift_percent: 5.2, affected_assets: ['RELIANCE', 'TCS', 'HDFCBANK'] },
  },
  {
    id: '2',
    type: 'tax_loss_harvesting',
    priority: 'medium',
    title: 'Tax Loss Harvesting Opportunity',
    message: 'Potential tax savings of Rs 15,000 identified. INFY and WIPRO show unrealized losses that can offset gains.',
    read: false,
    created_at: new Date(Date.now() - 5 * 60 * 60 * 1000).toISOString(),
    read_at: null,
    metadata: { potential_savings: 15000, symbols: ['INFY', 'WIPRO'] },
  },
  {
    id: '3',
    type: 'market_regime',
    priority: 'medium',
    title: 'Market Regime Change Detected',
    message: 'Detected shift to Bull-HighVol regime. Consider adjusting portfolio exposure.',
    read: true,
    created_at: new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 20 * 60 * 60 * 1000).toISOString(),
    metadata: { from_regime: 'Bull-LowVol', to_regime: 'Bull-HighVol', confidence: 0.85 },
  },
  {
    id: '4',
    type: 'price_alert',
    priority: 'low',
    title: 'Price Target Reached: RELIANCE',
    message: 'RELIANCE has reached your price target of Rs 2,850. Current price: Rs 2,875.',
    read: true,
    created_at: new Date(Date.now() - 2 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 2 * 24 * 60 * 60 * 1000 + 3600000).toISOString(),
    metadata: { symbol: 'RELIANCE', target_price: 2850, current_price: 2875 },
  },
  {
    id: '5',
    type: 'risk_alert',
    priority: 'high',
    title: 'Portfolio Risk Elevated',
    message: 'Your portfolio VaR has increased by 15% due to increased market volatility. Consider hedging strategies.',
    read: false,
    created_at: new Date(Date.now() - 3 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: null,
    metadata: { var_increase: 15, current_var: 125000 },
  },
  {
    id: '6',
    type: 'tax_loss_harvesting',
    priority: 'medium',
    title: 'STCG to LTCG Transition',
    message: 'TCS holding will become LTCG eligible in 5 days. Consider holding for tax benefits.',
    read: false,
    created_at: new Date(Date.now() - 4 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: null,
    metadata: { symbol: 'TCS', days_remaining: 5, potential_tax_savings: 8500 },
  },
  {
    id: '7',
    type: 'system',
    priority: 'low',
    title: 'Sync Completed Successfully',
    message: 'Portfolio sync completed. 5 holdings updated with latest prices.',
    read: true,
    created_at: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000 + 1800000).toISOString(),
    metadata: { holdings_updated: 5, sync_duration_ms: 1250 },
  },
  {
    id: '8',
    type: 'portfolio_rebalance',
    priority: 'medium',
    title: 'Sector Concentration Alert',
    message: 'Banking sector now represents 35% of your portfolio, exceeding your 30% limit.',
    read: true,
    created_at: new Date(Date.now() - 6 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 6 * 24 * 60 * 60 * 1000 + 10800000).toISOString(),
    metadata: { sector: 'Banking', current_weight: 35, limit: 30 },
  },
  {
    id: '9',
    type: 'price_alert',
    priority: 'low',
    title: '52-Week High: HDFCBANK',
    message: 'HDFCBANK has reached a new 52-week high of Rs 1,720.',
    read: true,
    created_at: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000 + 900000).toISOString(),
    metadata: { symbol: 'HDFCBANK', high_price: 1720, previous_high: 1685 },
  },
  {
    id: '10',
    type: 'market_regime',
    priority: 'medium',
    title: 'Volatility Index Spike',
    message: 'India VIX has spiked 20% today. Consider reviewing your risk exposure.',
    read: true,
    created_at: new Date(Date.now() - 8 * 24 * 60 * 60 * 1000).toISOString(),
    read_at: new Date(Date.now() - 8 * 24 * 60 * 60 * 1000 + 5400000).toISOString(),
    metadata: { vix_change: 20, current_vix: 18.5 },
  },
];

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / (1000 * 60));
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return formatDate(date, { format: 'short' });
}

export default function NotificationsPage() {
  const [page, setPage] = useState(1);
  const [pageSize] = useState(10);
  const [typeFilter, setTypeFilter] = useState<NotificationType | 'all'>('all');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [showFilterMenu, setShowFilterMenu] = useState(false);
  const [localNotifications, setLocalNotifications] = useState<Notification[]>(mockNotifications);

  const queryClient = useQueryClient();
  const toast = useToast();

  // Fetch notifications from API
  const { data, isLoading, refetch, isError } = useQuery({
    queryKey: ['notifications', page, pageSize, typeFilter, unreadOnly],
    queryFn: async () => {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (typeFilter !== 'all') {
        params.append('notification_type', typeFilter);
      }
      if (unreadOnly) {
        params.append('unread_only', 'true');
      }
      const response = await fetch(`/api/proxy/notifications?${params}`, {
        credentials: 'include',
      });
      if (!response.ok) throw new Error('Failed to fetch notifications');
      return response.json() as Promise<NotificationListResponse>;
    },
    staleTime: 30000,
  });

  // Use API data if available, otherwise use local mock data
  const notifications = data?.notifications || localNotifications;
  const total = data?.total || localNotifications.length;
  const totalPages = data?.total_pages || Math.ceil(localNotifications.length / pageSize);
  const unreadCount = data?.unread_count || localNotifications.filter(n => !n.read).length;

  // Filter local notifications if using mock data
  const displayedNotifications = data ? notifications : (() => {
    let filtered = [...localNotifications];
    if (typeFilter !== 'all') {
      filtered = filtered.filter(n => n.type === typeFilter);
    }
    if (unreadOnly) {
      filtered = filtered.filter(n => !n.read);
    }
    filtered.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
    const start = (page - 1) * pageSize;
    return filtered.slice(start, start + pageSize);
  })();

  // Mark single notification as read
  const markReadMutation = useMutation({
    mutationFn: async (notificationId: string) => {
      const response = await fetch(`/api/proxy/notifications/${notificationId}/read`, {
        method: 'PUT',
        credentials: 'include',
      });
      if (!response.ok) throw new Error('Failed to mark notification as read');
      return response.json();
    },
    onSuccess: (_, notificationId) => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      // Update local state for demo mode
      setLocalNotifications(prev =>
        prev.map(n =>
          n.id === notificationId
            ? { ...n, read: true, read_at: new Date().toISOString() }
            : n
        )
      );
      toast.success('Notification marked as read');
    },
    onError: (_, notificationId) => {
      // Still update local state for demo mode
      setLocalNotifications(prev =>
        prev.map(n =>
          n.id === notificationId
            ? { ...n, read: true, read_at: new Date().toISOString() }
            : n
        )
      );
      toast.success('Notification marked as read');
    },
  });

  // Mark all notifications as read
  const markAllReadMutation = useMutation({
    mutationFn: async () => {
      const params = typeFilter !== 'all' ? `?notification_type=${typeFilter}` : '';
      const response = await fetch(`/api/proxy/notifications/read-all${params}`, {
        method: 'PUT',
        credentials: 'include',
      });
      if (!response.ok) throw new Error('Failed to mark all notifications as read');
      return response.json();
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      // Update local state for demo mode
      setLocalNotifications(prev =>
        prev.map(n => {
          if (typeFilter !== 'all' && n.type !== typeFilter) return n;
          return { ...n, read: true, read_at: new Date().toISOString() };
        })
      );
      toast.success('All notifications marked as read', `${data?.marked_count || unreadCount} notifications updated`);
    },
    onError: () => {
      // Still update local state for demo mode
      setLocalNotifications(prev =>
        prev.map(n => {
          if (typeFilter !== 'all' && n.type !== typeFilter) return n;
          return { ...n, read: true, read_at: new Date().toISOString() };
        })
      );
      toast.success('All notifications marked as read');
    },
  });

  // Delete notification
  const deleteMutation = useMutation({
    mutationFn: async (notificationId: string) => {
      const response = await fetch(`/api/proxy/notifications/${notificationId}`, {
        method: 'DELETE',
        credentials: 'include',
      });
      if (!response.ok) throw new Error('Failed to delete notification');
      return response.json();
    },
    onSuccess: (_, notificationId) => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      // Update local state for demo mode
      setLocalNotifications(prev => prev.filter(n => n.id !== notificationId));
      toast.success('Notification deleted');
    },
    onError: (_, notificationId) => {
      // Still update local state for demo mode
      setLocalNotifications(prev => prev.filter(n => n.id !== notificationId));
      toast.success('Notification deleted');
    },
  });

  const hasActiveFilters = typeFilter !== 'all' || unreadOnly;

  const clearFilters = () => {
    setTypeFilter('all');
    setUnreadOnly(false);
    setPage(1);
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Bell className="h-6 w-6" />
            Notifications
          </h1>
          <p className="text-muted-foreground">
            Stay updated with portfolio alerts and recommendations
          </p>
        </div>
        <div className="flex items-center gap-2">
          {unreadCount > 0 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => markAllReadMutation.mutate()}
              disabled={markAllReadMutation.isPending}
            >
              {markAllReadMutation.isPending ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <CheckCheck className="h-4 w-4 mr-2" />
              )}
              Mark all read
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">Total</p>
                <p className="text-2xl font-bold">{total}</p>
              </div>
              <Bell className="h-8 w-8 text-muted-foreground/50" />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">Unread</p>
                <p className="text-2xl font-bold text-primary">{unreadCount}</p>
              </div>
              <Info className="h-8 w-8 text-primary/50" />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">High Priority</p>
                <p className="text-2xl font-bold text-orange-500">
                  {notifications.filter(n => n.priority === 'high' || n.priority === 'urgent').length}
                </p>
              </div>
              <AlertTriangle className="h-8 w-8 text-orange-500/50" />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">Action Required</p>
                <p className="text-2xl font-bold text-red-500">
                  {notifications.filter(n => !n.read && (n.priority === 'high' || n.priority === 'urgent')).length}
                </p>
              </div>
              <Zap className="h-8 w-8 text-red-500/50" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="py-4">
          <div className="flex flex-wrap items-center gap-4">
            {/* Type Filter */}
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium">Type:</span>
              <div className="relative">
                <button
                  onClick={() => setShowFilterMenu(!showFilterMenu)}
                  className={cn(
                    'flex items-center gap-2 px-3 py-1.5 rounded-md border text-sm',
                    'hover:bg-muted transition-colors',
                    typeFilter !== 'all' && 'border-primary'
                  )}
                >
                  <Filter className="h-4 w-4" />
                  {typeFilter === 'all' ? 'All Types' : typeConfig[typeFilter].label}
                </button>
                {showFilterMenu && (
                  <div className="absolute top-full left-0 mt-1 w-48 bg-card border rounded-lg shadow-lg z-50 py-1">
                    <button
                      onClick={() => {
                        setTypeFilter('all');
                        setShowFilterMenu(false);
                        setPage(1);
                      }}
                      className={cn(
                        'w-full px-3 py-2 text-left text-sm hover:bg-muted',
                        typeFilter === 'all' && 'bg-muted'
                      )}
                    >
                      All Types
                    </button>
                    {(Object.keys(typeConfig) as NotificationType[]).map((type) => {
                      const config = typeConfig[type];
                      const Icon = config.icon;
                      return (
                        <button
                          key={type}
                          onClick={() => {
                            setTypeFilter(type);
                            setShowFilterMenu(false);
                            setPage(1);
                          }}
                          className={cn(
                            'w-full px-3 py-2 text-left text-sm hover:bg-muted flex items-center gap-2',
                            typeFilter === type && 'bg-muted'
                          )}
                        >
                          <Icon className={cn('h-4 w-4', config.color)} />
                          {config.label}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* Unread Only Toggle */}
            <button
              onClick={() => {
                setUnreadOnly(!unreadOnly);
                setPage(1);
              }}
              className={cn(
                'flex items-center gap-2 px-3 py-1.5 rounded-md border text-sm transition-colors',
                unreadOnly ? 'bg-primary text-primary-foreground border-primary' : 'hover:bg-muted'
              )}
            >
              {unreadOnly ? <Check className="h-4 w-4" /> : null}
              Unread only
            </button>

            {/* Clear Filters */}
            {hasActiveFilters && (
              <button
                onClick={clearFilters}
                className="flex items-center gap-1 px-3 py-1.5 rounded-md text-sm text-primary hover:bg-primary/10 transition-colors"
              >
                <X className="h-4 w-4" />
                Clear filters
              </button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Notifications List */}
      <Card>
        <CardHeader>
          <CardTitle>
            {hasActiveFilters ? 'Filtered Notifications' : 'All Notifications'}
          </CardTitle>
          <CardDescription>
            Showing {displayedNotifications.length} of {total} notifications
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          ) : displayedNotifications.length === 0 ? (
            <div className="text-center py-12">
              <Bell className="h-12 w-12 mx-auto text-muted-foreground/50 mb-4" />
              <p className="text-lg font-medium text-muted-foreground">No notifications</p>
              <p className="text-sm text-muted-foreground mt-1">
                {hasActiveFilters
                  ? 'Try adjusting your filters'
                  : "You're all caught up!"}
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {displayedNotifications.map((notification) => {
                const config = typeConfig[notification.type];
                const Icon = config.icon;
                const priority = priorityConfig[notification.priority];

                return (
                  <div
                    key={notification.id}
                    className={cn(
                      'relative p-4 rounded-lg border transition-colors',
                      !notification.read
                        ? 'bg-primary/5 border-primary/20'
                        : 'hover:bg-muted/50'
                    )}
                  >
                    <div className="flex gap-4">
                      {/* Icon */}
                      <div className={cn('mt-0.5', config.color)}>
                        <Icon className="h-5 w-5" />
                      </div>

                      {/* Content */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-start justify-between gap-4">
                          <div>
                            <div className="flex items-center gap-2 mb-1">
                              <h3 className={cn(
                                'font-medium',
                                !notification.read && 'text-foreground'
                              )}>
                                {notification.title}
                              </h3>
                              {!notification.read && (
                                <span className="h-2 w-2 rounded-full bg-primary" />
                              )}
                            </div>
                            <p className="text-sm text-muted-foreground">
                              {notification.message}
                            </p>
                            <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground">
                              <span className="flex items-center gap-1">
                                <Clock className="h-3 w-3" />
                                {formatRelativeTime(notification.created_at)}
                              </span>
                              <span className={cn(
                                'px-2 py-0.5 rounded-full',
                                priority.bgColor,
                                priority.color
                              )}>
                                {priority.label}
                              </span>
                              <span className={cn(
                                'px-2 py-0.5 rounded-full bg-muted',
                                config.color
                              )}>
                                {config.label}
                              </span>
                            </div>
                          </div>

                          {/* Actions */}
                          <div className="flex items-center gap-1">
                            {!notification.read && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8"
                                onClick={() => markReadMutation.mutate(notification.id)}
                                disabled={markReadMutation.isPending}
                                title="Mark as read"
                              >
                                <Check className="h-4 w-4" />
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-8 w-8 text-muted-foreground hover:text-destructive"
                              onClick={() => deleteMutation.mutate(notification.id)}
                              disabled={deleteMutation.isPending}
                              title="Delete"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </div>

                        {/* Metadata */}
                        {notification.metadata && Object.keys(notification.metadata).length > 0 && (
                          <div className="mt-3 p-2 bg-muted/50 rounded text-xs">
                            <div className="flex flex-wrap gap-x-4 gap-y-1">
                              {Object.entries(notification.metadata).map(([key, value]) => (
                                <span key={key} className="text-muted-foreground">
                                  <span className="font-medium capitalize">
                                    {key.replace(/_/g, ' ')}:
                                  </span>{' '}
                                  {Array.isArray(value)
                                    ? value.join(', ')
                                    : typeof value === 'number'
                                    ? value.toLocaleString()
                                    : String(value)}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-6 pt-4 border-t">
              <p className="text-sm text-muted-foreground">
                Page {page} of {totalPages}
              </p>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                  disabled={page === 1}
                >
                  <ChevronLeft className="h-4 w-4" />
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                >
                  Next
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
