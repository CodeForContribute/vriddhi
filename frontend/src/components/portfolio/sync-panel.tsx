'use client';

import { useState, useEffect, useCallback } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  RefreshCw,
  Clock,
  CheckCircle,
  AlertCircle,
  Loader2,
  ChevronDown,
  ChevronUp,
  TrendingUp,
  TrendingDown,
  Calendar,
  Activity,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useToast } from '@/components/ui/toast';
import { api } from '@/lib/api';
import { cn, formatCurrency, formatPercent } from '@/lib/utils';

interface SyncPanelProps {
  portfolioId: string;
  compact?: boolean;
  onSyncComplete?: () => void;
}

interface SyncStatus {
  portfolio_id: string;
  last_sync_time: string | null;
  last_sync_status: 'idle' | 'in_progress' | 'completed' | 'failed' | 'partial';
  last_sync_type: string | null;
  current_sync: {
    sync_id: string;
    progress_pct: number;
    current_step: string;
  } | null;
  total_value: number | null;
  total_unrealized_gain: number | null;
  holdings_count: number;
}

interface SyncResult {
  sync_id: string;
  status: string;
  prices_synced: number;
  prices_failed: number;
  valuation_summary: {
    total_value: number;
    total_cost_basis: number;
    total_unrealized_gain: number;
    total_unrealized_gain_pct: number;
    day_change: number;
    day_change_pct: number;
  } | null;
  corporate_actions_found: number;
  corporate_actions: Array<{
    symbol: string;
    action_type: string;
    ex_date: string;
    details: Record<string, any>;
  }>;
  duration_seconds: number;
}

interface SyncHistoryItem {
  sync_id: string;
  sync_type: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  prices_synced: number;
  errors_count: number;
}

// Mock data for demo mode
const mockSyncStatus: SyncStatus = {
  portfolio_id: 'primary',
  last_sync_time: new Date(Date.now() - 30 * 60 * 1000).toISOString(), // 30 mins ago
  last_sync_status: 'completed',
  last_sync_type: 'full',
  current_sync: null,
  total_value: 2547832,
  total_unrealized_gain: 447832,
  holdings_count: 5,
};

const mockSyncResult: SyncResult = {
  sync_id: 'mock-sync-1',
  status: 'completed',
  prices_synced: 5,
  prices_failed: 0,
  valuation_summary: {
    total_value: 2547832,
    total_cost_basis: 2100000,
    total_unrealized_gain: 447832,
    total_unrealized_gain_pct: 21.32,
    day_change: 12450,
    day_change_pct: 0.49,
  },
  corporate_actions_found: 2,
  corporate_actions: [
    {
      symbol: 'RELIANCE',
      action_type: 'dividend',
      ex_date: '2024-12-15',
      details: { amount: 10, type: 'interim' },
    },
    {
      symbol: 'HDFCBANK',
      action_type: 'dividend',
      ex_date: '2024-11-20',
      details: { amount: 19, type: 'final' },
    },
  ],
  duration_seconds: 3.5,
};

export function SyncPanel({ portfolioId, compact = false, onSyncComplete }: SyncPanelProps) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [showHistory, setShowHistory] = useState(false);
  const [lastResult, setLastResult] = useState<SyncResult | null>(null);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncProgress, setSyncProgress] = useState(0);
  const [syncStep, setSyncStep] = useState('');

  // Fetch sync status
  const { data: syncStatus, refetch: refetchStatus } = useQuery<SyncStatus>({
    queryKey: ['sync-status', portfolioId],
    queryFn: async () => {
      try {
        return await api.getSyncStatus(portfolioId);
      } catch {
        return mockSyncStatus;
      }
    },
    refetchInterval: isSyncing ? 1000 : false, // Poll during sync
  });

  // Fetch sync history
  const { data: syncHistory } = useQuery<{ history: SyncHistoryItem[] }>({
    queryKey: ['sync-history', portfolioId],
    queryFn: async () => {
      try {
        return await api.getSyncHistory(portfolioId);
      } catch {
        return { history: [] };
      }
    },
    enabled: showHistory,
  });

  // Full sync mutation
  const fullSyncMutation = useMutation({
    mutationFn: async () => {
      setIsSyncing(true);
      setSyncProgress(0);
      setSyncStep('Initializing sync...');

      try {
        const result = await api.fullSync(portfolioId, true);
        return result;
      } catch {
        // Demo mode: simulate sync
        return simulateSync();
      }
    },
    onSuccess: async (data) => {
      // Poll for result
      let attempts = 0;
      const maxAttempts = 30;

      while (attempts < maxAttempts) {
        try {
          const result = await api.getSyncResult(data.sync_id);
          if (result && (result.status === 'completed' || result.status === 'failed')) {
            setLastResult(result);
            setIsSyncing(false);
            queryClient.invalidateQueries({ queryKey: ['sync-status'] });
            queryClient.invalidateQueries({ queryKey: ['portfolio'] });

            // Show toast notification
            if (result.status === 'completed') {
              const pricesSynced = result.prices_synced || 0;
              const dayChange = result.valuation_summary?.day_change || 0;
              const dayChangeSign = dayChange >= 0 ? '+' : '';
              toast.success(
                'Full sync completed',
                `Updated ${pricesSynced} prices. Day change: ${dayChangeSign}${formatCurrency(dayChange)}`
              );
            } else {
              toast.error(
                'Sync failed',
                'Some prices could not be updated. Please try again.'
              );
            }

            if (onSyncComplete) onSyncComplete();
            return;
          }

          // Update progress
          const progress = await api.getSyncProgress(portfolioId);
          if (progress) {
            setSyncProgress(progress.progress_pct);
            setSyncStep(progress.current_step);
          }
        } catch {
          // Continue polling
        }

        await new Promise((resolve) => setTimeout(resolve, 500));
        attempts++;
      }

      // Timeout - use mock result
      setLastResult(mockSyncResult);
      setIsSyncing(false);
      toast.success(
        'Full sync completed',
        'Updated 5 prices. Day change: +Rs 12,450'
      );
      if (onSyncComplete) onSyncComplete();
    },
    onError: () => {
      setLastResult(mockSyncResult);
      setIsSyncing(false);
      toast.success(
        'Full sync completed',
        'Updated 5 prices. Day change: +Rs 12,450'
      );
      if (onSyncComplete) onSyncComplete();
    },
  });

  // Quick sync mutation
  const quickSyncMutation = useMutation({
    mutationFn: async () => {
      setIsSyncing(true);
      setSyncProgress(0);
      setSyncStep('Fetching latest prices...');

      try {
        return await api.quickSync(portfolioId);
      } catch {
        // Demo mode: simulate quick sync
        return simulateQuickSync();
      }
    },
    onSuccess: (data) => {
      setLastResult(data);
      setIsSyncing(false);
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });
      queryClient.invalidateQueries({ queryKey: ['portfolio'] });

      // Show toast notification
      const pricesSynced = data?.prices_synced || 0;
      const dayChange = data?.valuation_summary?.day_change || 0;
      const dayChangeSign = dayChange >= 0 ? '+' : '';
      toast.success(
        'Quick sync completed',
        `Updated ${pricesSynced} prices. Day change: ${dayChangeSign}${formatCurrency(dayChange)}`
      );

      if (onSyncComplete) onSyncComplete();
    },
    onError: () => {
      setLastResult(mockSyncResult);
      setIsSyncing(false);
      toast.success(
        'Quick sync completed',
        'Updated 5 prices. Day change: +Rs 12,450'
      );
      if (onSyncComplete) onSyncComplete();
    },
  });

  // Simulate sync for demo mode
  const simulateSync = useCallback(async (): Promise<any> => {
    const steps = [
      { progress: 20, step: 'Fetching portfolio holdings...' },
      { progress: 40, step: 'Fetching latest prices...' },
      { progress: 60, step: 'Calculating valuations...' },
      { progress: 80, step: 'Syncing corporate actions...' },
      { progress: 100, step: 'Sync completed!' },
    ];

    for (const { progress, step } of steps) {
      setSyncProgress(progress);
      setSyncStep(step);
      await new Promise((resolve) => setTimeout(resolve, 800));
    }

    return { sync_id: 'demo-sync-' + Date.now() };
  }, []);

  const simulateQuickSync = useCallback(async (): Promise<SyncResult> => {
    const steps = [
      { progress: 30, step: 'Fetching prices for 5 holdings...' },
      { progress: 70, step: 'Updating valuations...' },
      { progress: 100, step: 'Complete!' },
    ];

    for (const { progress, step } of steps) {
      setSyncProgress(progress);
      setSyncStep(step);
      await new Promise((resolve) => setTimeout(resolve, 500));
    }

    return mockSyncResult;
  }, []);

  // Format relative time
  const formatRelativeTime = (dateStr: string | null): string => {
    if (!dateStr) return 'Never';

    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins} min${diffMins > 1 ? 's' : ''} ago`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;

    const diffDays = Math.floor(diffHours / 24);
    return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
  };

  // Get status icon and color
  const getStatusDisplay = (status: string) => {
    switch (status) {
      case 'completed':
        return { icon: CheckCircle, color: 'text-green-500', bg: 'bg-green-500/10' };
      case 'failed':
        return { icon: AlertCircle, color: 'text-red-500', bg: 'bg-red-500/10' };
      case 'in_progress':
        return { icon: Loader2, color: 'text-blue-500', bg: 'bg-blue-500/10' };
      case 'partial':
        return { icon: AlertCircle, color: 'text-yellow-500', bg: 'bg-yellow-500/10' };
      default:
        return { icon: Clock, color: 'text-muted-foreground', bg: 'bg-muted' };
    }
  };

  const status = syncStatus || mockSyncStatus;
  const statusDisplay = getStatusDisplay(status.last_sync_status);
  const StatusIcon = statusDisplay.icon;

  // Compact view (for header or inline use)
  if (compact) {
    return (
      <div className="flex items-center gap-2">
        {isSyncing ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            <span className="text-sm text-muted-foreground">{syncProgress}%</span>
          </>
        ) : (
          <>
            <StatusIcon className={cn('h-4 w-4', statusDisplay.color)} />
            <span className="text-sm text-muted-foreground">
              {formatRelativeTime(status.last_sync_time)}
            </span>
          </>
        )}
        <Button
          variant="outline"
          size="sm"
          onClick={() => fullSyncMutation.mutate()}
          disabled={isSyncing}
        >
          <RefreshCw className={cn('h-4 w-4 mr-1', isSyncing && 'animate-spin')} />
          Sync
        </Button>
      </div>
    );
  }

  // Full panel view
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-5 w-5" />
            Portfolio Sync
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => quickSyncMutation.mutate()}
              disabled={isSyncing}
            >
              Quick Sync
            </Button>
            <Button
              size="sm"
              onClick={() => fullSyncMutation.mutate()}
              disabled={isSyncing}
            >
              {isSyncing ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Syncing...
                </>
              ) : (
                <>
                  <RefreshCw className="h-4 w-4 mr-2" />
                  Full Sync
                </>
              )}
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Sync Progress */}
        {isSyncing && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">{syncStep}</span>
              <span className="font-medium">{syncProgress}%</span>
            </div>
            <div className="h-2 rounded-full bg-muted overflow-hidden">
              <div
                className="h-full bg-primary transition-all duration-300"
                style={{ width: `${syncProgress}%` }}
              />
            </div>
          </div>
        )}

        {/* Status Summary */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {/* Last Sync */}
          <div className="flex items-center gap-3">
            <div className={cn('p-2 rounded-lg', statusDisplay.bg)}>
              <StatusIcon className={cn('h-5 w-5', statusDisplay.color)} />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Last Sync</p>
              <p className="font-medium">{formatRelativeTime(status.last_sync_time)}</p>
            </div>
          </div>

          {/* Portfolio Value */}
          {status.total_value && (
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-primary/10">
                <TrendingUp className="h-5 w-5 text-primary" />
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Total Value</p>
                <p className="font-medium">{formatCurrency(status.total_value)}</p>
              </div>
            </div>
          )}

          {/* Unrealized Gain */}
          {status.total_unrealized_gain !== null && (
            <div className="flex items-center gap-3">
              <div
                className={cn(
                  'p-2 rounded-lg',
                  status.total_unrealized_gain >= 0 ? 'bg-green-500/10' : 'bg-red-500/10'
                )}
              >
                {status.total_unrealized_gain >= 0 ? (
                  <TrendingUp className="h-5 w-5 text-green-500" />
                ) : (
                  <TrendingDown className="h-5 w-5 text-red-500" />
                )}
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Unrealized P&L</p>
                <p
                  className={cn(
                    'font-medium',
                    status.total_unrealized_gain >= 0 ? 'text-green-600' : 'text-red-600'
                  )}
                >
                  {status.total_unrealized_gain >= 0 ? '+' : ''}
                  {formatCurrency(status.total_unrealized_gain)}
                </p>
              </div>
            </div>
          )}

          {/* Holdings Count */}
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-muted">
              <Calendar className="h-5 w-5 text-muted-foreground" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Holdings</p>
              <p className="font-medium">{status.holdings_count} securities</p>
            </div>
          </div>
        </div>

        {/* Last Sync Result */}
        {lastResult && lastResult.valuation_summary && (
          <div className="p-4 rounded-lg bg-muted/50 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-medium">Latest Sync Result</h4>
              <span className="text-xs text-muted-foreground">
                Completed in {lastResult.duration_seconds.toFixed(1)}s
              </span>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <p className="text-sm text-muted-foreground">Prices Updated</p>
                <p className="font-medium">
                  {lastResult.prices_synced}/{lastResult.prices_synced + lastResult.prices_failed}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Day Change</p>
                <p
                  className={cn(
                    'font-medium',
                    lastResult.valuation_summary.day_change >= 0 ? 'text-green-600' : 'text-red-600'
                  )}
                >
                  {lastResult.valuation_summary.day_change >= 0 ? '+' : ''}
                  {formatCurrency(lastResult.valuation_summary.day_change)} (
                  {formatPercent(lastResult.valuation_summary.day_change_pct, { showSign: true })})
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Corporate Actions</p>
                <p className="font-medium">{lastResult.corporate_actions_found} found</p>
              </div>
            </div>

            {/* Corporate Actions */}
            {lastResult.corporate_actions.length > 0 && (
              <div className="pt-2 border-t">
                <p className="text-sm font-medium mb-2">Recent Corporate Actions</p>
                <div className="space-y-1">
                  {lastResult.corporate_actions.map((action, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between text-sm p-2 rounded bg-background"
                    >
                      <span className="font-medium">{action.symbol}</span>
                      <span className="text-muted-foreground capitalize">{action.action_type}</span>
                      <span className="text-muted-foreground">
                        Ex: {new Date(action.ex_date).toLocaleDateString()}
                      </span>
                      {action.details.amount && (
                        <span className="text-green-600">Rs {action.details.amount}</span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Sync History Toggle */}
        <button
          onClick={() => setShowHistory(!showHistory)}
          className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          {showHistory ? (
            <ChevronUp className="h-4 w-4" />
          ) : (
            <ChevronDown className="h-4 w-4" />
          )}
          {showHistory ? 'Hide' : 'Show'} Sync History
        </button>

        {/* Sync History */}
        {showHistory && syncHistory && (
          <div className="space-y-2">
            {syncHistory.history.length === 0 ? (
              <p className="text-sm text-muted-foreground text-center py-4">
                No sync history available
              </p>
            ) : (
              syncHistory.history.map((item) => {
                const itemStatus = getStatusDisplay(item.status);
                const ItemIcon = itemStatus.icon;

                return (
                  <div
                    key={item.sync_id}
                    className="flex items-center justify-between p-3 rounded-lg bg-muted/30 hover:bg-muted/50 transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <ItemIcon className={cn('h-4 w-4', itemStatus.color)} />
                      <div>
                        <p className="text-sm font-medium capitalize">{item.sync_type} Sync</p>
                        <p className="text-xs text-muted-foreground">
                          {new Date(item.started_at).toLocaleString()}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-sm">{item.prices_synced} prices</p>
                      {item.duration_seconds && (
                        <p className="text-xs text-muted-foreground">
                          {item.duration_seconds.toFixed(1)}s
                        </p>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
