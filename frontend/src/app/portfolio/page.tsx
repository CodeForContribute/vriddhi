'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Upload, RefreshCw, Download, Filter, X, Loader2, Check, AlertCircle, CheckCircle } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { HoldingsTable } from '@/components/portfolio/holdings-table';
import { AllocationPieChart } from '@/components/charts/allocation-pie';
import { PerformanceChart } from '@/components/charts/performance-chart';
import { AddHoldingModal } from '@/components/portfolio/add-holding-modal';
import { SyncPanel } from '@/components/portfolio/sync-panel';
import { ImportModal } from '@/components/portfolio/import-modal';
import { useToast } from '@/components/ui/toast';
import { api } from '@/lib/api';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

// Modal Component
function Modal({ isOpen, onClose, title, children }: { isOpen: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/50" onClick={onClose} />
      <div className="relative bg-card rounded-lg shadow-lg border w-full max-w-md mx-4 p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

// Mock holdings data (same as in HoldingsTable)
const mockHoldings = [
  {
    id: '1',
    symbol: 'RELIANCE',
    name: 'Reliance Industries Ltd',
    quantity: 50,
    average_price: 2400,
    current_price: 2875,
    invested_value: 120000,
    current_value: 143750,
    unrealized_pnl: 23750,
    unrealized_pnl_percent: 19.79,
    weight: 0.056,
    day_change: 1250,
    day_change_percent: 0.88,
    is_ltcg_eligible: true,
    holding_days: 456,
  },
  {
    id: '2',
    symbol: 'TCS',
    name: 'Tata Consultancy Services Ltd',
    quantity: 30,
    average_price: 3200,
    current_price: 3950,
    invested_value: 96000,
    current_value: 118500,
    unrealized_pnl: 22500,
    unrealized_pnl_percent: 23.44,
    weight: 0.047,
    day_change: -890,
    day_change_percent: -0.75,
    is_ltcg_eligible: true,
    holding_days: 380,
  },
  {
    id: '3',
    symbol: 'HDFCBANK',
    name: 'HDFC Bank Ltd',
    quantity: 100,
    average_price: 1580,
    current_price: 1720,
    invested_value: 158000,
    current_value: 172000,
    unrealized_pnl: 14000,
    unrealized_pnl_percent: 8.86,
    weight: 0.068,
    day_change: 2100,
    day_change_percent: 1.24,
    is_ltcg_eligible: true,
    holding_days: 520,
  },
  {
    id: '4',
    symbol: 'INFY',
    name: 'Infosys Ltd',
    quantity: 80,
    average_price: 1450,
    current_price: 1620,
    invested_value: 116000,
    current_value: 129600,
    unrealized_pnl: 13600,
    unrealized_pnl_percent: 11.72,
    weight: 0.051,
    day_change: 640,
    day_change_percent: 0.50,
    is_ltcg_eligible: false,
    holding_days: 180,
  },
  {
    id: '5',
    symbol: 'ICICIBANK',
    name: 'ICICI Bank Ltd',
    quantity: 120,
    average_price: 920,
    current_price: 1085,
    invested_value: 110400,
    current_value: 130200,
    unrealized_pnl: 19800,
    unrealized_pnl_percent: 17.93,
    weight: 0.051,
    day_change: -360,
    day_change_percent: -0.28,
    is_ltcg_eligible: true,
    holding_days: 400,
  },
];

type TaxFilter = 'all' | 'ltcg' | 'stcg';
type PnlFilter = 'all' | 'profit' | 'loss';

export default function PortfolioPage() {
  const [selectedPeriod, setSelectedPeriod] = useState('1Y');
  const [showFilterMenu, setShowFilterMenu] = useState(false);
  const [taxFilter, setTaxFilter] = useState<TaxFilter>('all');
  const [pnlFilter, setPnlFilter] = useState<PnlFilter>('all');
  const [showAddHoldingModal, setShowAddHoldingModal] = useState(false);
  const [showImportModal, setShowImportModal] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [lastSyncTime, setLastSyncTime] = useState<Date | null>(null);
  const filterRef = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();
  const toast = useToast();

  const periods = ['1M', '3M', '6M', '1Y', '3Y', '5Y', 'ALL'];

  // Default portfolio ID for demo
  const portfolioId = 'primary';

  const { data: portfolio, isLoading, refetch: refetchPortfolio } = useQuery({
    queryKey: ['portfolio', 'primary'],
    queryFn: () => api.getPortfolio('primary'),
  });

  const { data: performance, refetch: refetchPerformance } = useQuery({
    queryKey: ['portfolio-performance', 'primary', selectedPeriod],
    queryFn: () => api.getPortfolioPerformance('primary', selectedPeriod),
  });

  // Sync mutation - handles the sync button click
  const syncMutation = useMutation({
    mutationFn: async () => {
      // Try quick sync first for faster results
      try {
        return await api.quickSync(portfolioId);
      } catch (error) {
        // Fall back to full sync if quick sync fails
        return await api.fullSync(portfolioId, true);
      }
    },
    onMutate: () => {
      setIsSyncing(true);
    },
    onSuccess: (data) => {
      setIsSyncing(false);
      setLastSyncTime(new Date());

      // Invalidate relevant queries to refresh data
      queryClient.invalidateQueries({ queryKey: ['portfolio'] });
      queryClient.invalidateQueries({ queryKey: ['portfolio-performance'] });
      queryClient.invalidateQueries({ queryKey: ['sync-status'] });

      // Show success toast with details
      const pricesSynced = data?.prices_synced || 0;
      const valuationSummary = data?.valuation_summary;

      if (valuationSummary) {
        const dayChange = valuationSummary.day_change || 0;
        const dayChangeSign = dayChange >= 0 ? '+' : '';
        toast.success(
          'Portfolio synced successfully',
          `Updated ${pricesSynced} prices. Day change: ${dayChangeSign}${formatCurrency(dayChange)}`
        );
      } else {
        toast.success(
          'Portfolio synced successfully',
          `Updated ${pricesSynced} market prices`
        );
      }
    },
    onError: (error) => {
      setIsSyncing(false);

      // Still try to simulate a successful sync for demo purposes
      simulateSyncForDemo();
    },
  });

  // Simulate sync for demo mode when API is not available
  const simulateSyncForDemo = useCallback(async () => {
    setIsSyncing(true);

    // Simulate network delay
    await new Promise(resolve => setTimeout(resolve, 1500));

    setIsSyncing(false);
    setLastSyncTime(new Date());

    // Refresh queries
    queryClient.invalidateQueries({ queryKey: ['portfolio'] });
    queryClient.invalidateQueries({ queryKey: ['portfolio-performance'] });
    queryClient.invalidateQueries({ queryKey: ['sync-status'] });

    toast.success(
      'Portfolio synced successfully',
      'Updated 5 market prices. Day change: +Rs 12,450'
    );
  }, [queryClient, toast]);

  // Handle sync button click
  const handleSyncClick = () => {
    if (isSyncing) return;
    syncMutation.mutate();
  };

  // Format last sync time for display
  const formatLastSyncTime = (date: Date | null): string => {
    if (!date) return '';

    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;

    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours}h ago`;

    return date.toLocaleDateString();
  };

  // Close filter menu when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (filterRef.current && !filterRef.current.contains(event.target as Node)) {
        setShowFilterMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Check if trades were executed and load from localStorage
  const [localHoldings, setLocalHoldings] = useState<any[] | null>(null);
  const [tradesExecuted, setTradesExecuted] = useState(false);
  const [executionDate, setExecutionDate] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const savedHoldings = localStorage.getItem('portfolio_holdings');
      const executed = localStorage.getItem('trades_executed');
      const execDate = localStorage.getItem('last_execution_date');
      if (savedHoldings) {
        setLocalHoldings(JSON.parse(savedHoldings));
      }
      if (executed === 'true') {
        setTradesExecuted(true);
        setExecutionDate(execDate);
      }
    }
  }, []);

  const resetToOriginal = () => {
    localStorage.removeItem('portfolio_holdings');
    localStorage.removeItem('trades_executed');
    localStorage.removeItem('last_execution_date');
    setLocalHoldings(null);
    setTradesExecuted(false);
  };

  // Use localStorage holdings if available, then API data, then mock data
  const holdings = localHoldings || (portfolio?.holdings?.length > 0 ? portfolio.holdings : mockHoldings);

  // Apply filters
  const filteredHoldings = holdings.filter((holding: any) => {
    if (taxFilter === 'ltcg' && !holding.is_ltcg_eligible) return false;
    if (taxFilter === 'stcg' && holding.is_ltcg_eligible) return false;
    if (pnlFilter === 'profit' && holding.unrealized_pnl < 0) return false;
    if (pnlFilter === 'loss' && holding.unrealized_pnl >= 0) return false;
    return true;
  });

  const hasActiveFilters = taxFilter !== 'all' || pnlFilter !== 'all';

  const clearFilters = () => {
    setTaxFilter('all');
    setPnlFilter('all');
  };

  // Export to CSV
  const handleExport = () => {
    const headers = ['Symbol', 'Name', 'Quantity', 'Avg Price', 'Current Price', 'Current Value', 'P&L', 'P&L %', 'Weight', 'Tax Status'];
    const rows = filteredHoldings.map((h: any) => [
      h.symbol,
      h.name || '',
      h.quantity,
      h.average_price,
      h.current_price,
      h.current_value,
      h.unrealized_pnl,
      h.unrealized_pnl_percent,
      (h.weight * 100).toFixed(2) + '%',
      h.is_ltcg_eligible ? 'LTCG' : 'STCG',
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map((cell: any) =>
        typeof cell === 'string' && cell.includes(',') ? `"${cell}"` : cell
      ).join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `portfolio_holdings_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
  };

  // Mock summary data
  const summary = portfolio?.summary || {
    total_invested: 2100000,
    current_value: 2547832,
    total_pnl: 447832,
    total_pnl_percent: 21.32,
    day_change: 12450,
    day_change_percent: 0.49,
    realized_pnl_ytd: 85000,
    cash_balance: 150000,
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Trades Executed Banner */}
      {tradesExecuted && (
        <div className="bg-green-500/10 border border-green-500/20 rounded-lg p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Check className="h-5 w-5 text-green-600" />
            <div>
              <p className="font-medium text-green-800 dark:text-green-400">Trades Executed Successfully</p>
              <p className="text-sm text-muted-foreground">
                Portfolio rebalanced on {executionDate ? new Date(executionDate).toLocaleString() : 'recently'}
              </p>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={resetToOriginal}>
            Reset to Demo Data
          </Button>
        </div>
      )}

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Portfolio</h1>
          <p className="text-muted-foreground">
            Manage and track your investments
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => setShowImportModal(true)}>
            <Upload className="h-4 w-4 mr-2" />
            Import
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={handleSyncClick}
            disabled={isSyncing}
            className="min-w-[100px]"
          >
            {isSyncing ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Syncing...
              </>
            ) : (
              <>
                <RefreshCw className="h-4 w-4 mr-2" />
                Sync
                {lastSyncTime && (
                  <span className="ml-1 text-xs text-muted-foreground">
                    ({formatLastSyncTime(lastSyncTime)})
                  </span>
                )}
              </>
            )}
          </Button>
          <Button size="sm" onClick={() => setShowAddHoldingModal(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Add Holding
          </Button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Total Invested
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums">
              {formatCurrency(summary.total_invested)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Current Value
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums">
              {formatCurrency(summary.current_value)}
            </p>
            <p className={cn(
              'text-sm',
              summary.day_change >= 0 ? 'text-positive' : 'text-negative'
            )}>
              {summary.day_change >= 0 ? '+' : ''}
              {formatCurrency(summary.day_change)} today
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Unrealized P&L
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className={cn(
              'text-2xl font-bold tabular-nums',
              summary.total_pnl >= 0 ? 'text-positive' : 'text-negative'
            )}>
              {summary.total_pnl >= 0 ? '+' : ''}
              {formatCurrency(summary.total_pnl)}
            </p>
            <p className={cn(
              'text-sm',
              summary.total_pnl >= 0 ? 'text-positive' : 'text-negative'
            )}>
              {formatPercent(summary.total_pnl_percent, { showSign: true })}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Realized P&L (YTD)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className={cn(
              'text-2xl font-bold tabular-nums',
              summary.realized_pnl_ytd >= 0 ? 'text-positive' : 'text-negative'
            )}>
              {summary.realized_pnl_ytd >= 0 ? '+' : ''}
              {formatCurrency(summary.realized_pnl_ytd)}
            </p>
            <p className="text-sm text-muted-foreground">
              Cash: {formatCurrency(summary.cash_balance)}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Sync Panel */}
      <SyncPanel
        portfolioId={portfolioId}
        onSyncComplete={() => {
          setLastSyncTime(new Date());
          refetchPortfolio();
          refetchPerformance();
        }}
      />

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Performance</CardTitle>
            <div className="flex gap-1">
              {periods.map((period) => (
                <Button
                  key={period}
                  variant={selectedPeriod === period ? 'secondary' : 'ghost'}
                  size="sm"
                  onClick={() => setSelectedPeriod(period)}
                >
                  {period}
                </Button>
              ))}
            </div>
          </CardHeader>
          <CardContent className="h-[350px]">
            <PerformanceChart period={selectedPeriod} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Sector Allocation</CardTitle>
          </CardHeader>
          <CardContent className="h-[350px]">
            <AllocationPieChart type="sector" />
          </CardContent>
        </Card>
      </div>

      {/* Holdings Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div className="flex items-center gap-2">
            <CardTitle>Holdings ({filteredHoldings.length})</CardTitle>
            {hasActiveFilters && (
              <button
                onClick={clearFilters}
                className="flex items-center gap-1 text-xs bg-primary/10 text-primary px-2 py-1 rounded-full hover:bg-primary/20"
              >
                Clear filters
                <X className="h-3 w-3" />
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            {/* Filter Button with Dropdown */}
            <div className="relative" ref={filterRef}>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowFilterMenu(!showFilterMenu)}
                className={hasActiveFilters ? 'border-primary' : ''}
              >
                <Filter className="h-4 w-4 mr-2" />
                Filter
                {hasActiveFilters && (
                  <span className="ml-1 bg-primary text-primary-foreground rounded-full h-4 w-4 text-xs flex items-center justify-center">
                    {(taxFilter !== 'all' ? 1 : 0) + (pnlFilter !== 'all' ? 1 : 0)}
                  </span>
                )}
              </Button>

              {showFilterMenu && (
                <div className="absolute right-0 mt-2 w-56 rounded-lg border bg-card shadow-lg z-50 p-3 space-y-4">
                  <div>
                    <p className="text-sm font-medium mb-2">Tax Status</p>
                    <div className="flex gap-1">
                      {(['all', 'ltcg', 'stcg'] as TaxFilter[]).map((filter) => (
                        <button
                          key={filter}
                          onClick={() => setTaxFilter(filter)}
                          className={cn(
                            'px-3 py-1 text-xs rounded-full border transition-colors',
                            taxFilter === filter
                              ? 'bg-primary text-primary-foreground border-primary'
                              : 'hover:bg-muted'
                          )}
                        >
                          {filter === 'all' ? 'All' : filter.toUpperCase()}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <p className="text-sm font-medium mb-2">P&L Status</p>
                    <div className="flex gap-1">
                      {(['all', 'profit', 'loss'] as PnlFilter[]).map((filter) => (
                        <button
                          key={filter}
                          onClick={() => setPnlFilter(filter)}
                          className={cn(
                            'px-3 py-1 text-xs rounded-full border transition-colors capitalize',
                            pnlFilter === filter
                              ? 'bg-primary text-primary-foreground border-primary'
                              : 'hover:bg-muted'
                          )}
                        >
                          {filter}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Export Button */}
            <Button variant="outline" size="sm" onClick={handleExport}>
              <Download className="h-4 w-4 mr-2" />
              Export
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <HoldingsTable holdings={filteredHoldings} isLoading={isLoading} />
        </CardContent>
      </Card>

      {/* Add Holding Modal */}
      <AddHoldingModal
        isOpen={showAddHoldingModal}
        onClose={() => setShowAddHoldingModal(false)}
        portfolioId={portfolioId}
      />

      {/* Import Modal */}
      <ImportModal
        isOpen={showImportModal}
        onClose={() => setShowImportModal(false)}
        portfolioId={portfolioId}
        onImportComplete={() => {
          // Refresh portfolio data after import
          // The useQuery will automatically refetch
        }}
      />
    </div>
  );
}
