'use client';

import { useQuery } from '@tanstack/react-query';
import {
  TrendingUp,
  TrendingDown,
  Wallet,
  PieChart,
  Activity,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownRight,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { PortfolioSummaryChart } from '@/components/charts/portfolio-summary';
import { AllocationPieChart } from '@/components/charts/allocation-pie';
import { RegimeIndicator } from '@/components/ui/regime-indicator';
import { HoldingsTable } from '@/components/portfolio/holdings-table';
import { ProductTour } from '@/components/ui/product-tour';
import { dashboardTourSteps, DASHBOARD_TOUR_ID } from '@/lib/tour-config';
import { api } from '@/lib/api';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

export default function Dashboard() {
  // First, fetch the list of portfolios to get the user's portfolio ID
  const { data: portfolios, isLoading: portfoliosLoading } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => {
      const response = await api.portfolios.list();
      return response.data;
    },
  });

  // Get the first portfolio (or null if none)
  const portfolioId = portfolios?.[0]?.id;

  // Fetch portfolio summary (only if we have a portfolio ID)
  const { data: summary, isLoading: summaryLoading } = useQuery({
    queryKey: ['portfolio-summary', portfolioId],
    queryFn: async () => {
      const response = await api.portfolios.getSummary(portfolioId!);
      return response.data;
    },
    enabled: !!portfolioId,
  });

  // Fetch holdings
  const { data: holdings, isLoading: holdingsLoading } = useQuery({
    queryKey: ['portfolio-holdings', portfolioId],
    queryFn: async () => {
      const response = await api.portfolios.getHoldings(portfolioId!);
      return response.data;
    },
    enabled: !!portfolioId,
  });

  // Fetch tax data for STCG/LTCG breakdown
  const { data: taxData } = useQuery({
    queryKey: ['unrealized-gains', portfolioId],
    queryFn: () => api.getUnrealizedGains(portfolioId!),
    enabled: !!portfolioId,
  });

  const { data: regime, isLoading: regimeLoading } = useQuery({
    queryKey: ['regime'],
    queryFn: () => api.getCurrentRegime(),
  });

  const { data: alerts } = useQuery({
    queryKey: ['alerts'],
    queryFn: () => api.getAlerts(),
  });

  const portfolioLoading = portfoliosLoading || summaryLoading || holdingsLoading;

  // Map backend response to frontend expected format
  const summaryData = summary ? {
    current_value: Number(summary.total_value) || 0,
    total_invested: Number(summary.total_cost) || 0,
    total_pnl: Number(summary.total_gain) || 0,
    total_pnl_percent: Number(summary.total_gain_pct) || 0,
    day_change: Number(summary.day_change) || 0,
    day_change_percent: Number(summary.day_change_pct) || 0,
    unrealized_stcg: Number(taxData?.unrealized_stcg) || 0,
    unrealized_ltcg: Number(taxData?.unrealized_ltcg) || 0,
  } : null;

  // Map holdings to expected frontend format
  const mappedHoldings = (holdings || []).map((h: any) => ({
    id: h.security_id || h.id,
    symbol: h.symbol,
    name: h.name,
    quantity: parseFloat(h.quantity) || 0,
    average_price: parseFloat(h.average_cost) || 0,
    current_price: parseFloat(h.current_price) || 0,
    invested_value: (parseFloat(h.average_cost) || 0) * (parseFloat(h.quantity) || 0),
    current_value: parseFloat(h.current_value) || 0,
    unrealized_pnl: parseFloat(h.unrealized_gain) || 0,
    unrealized_pnl_percent: parseFloat(h.unrealized_gain_pct) || 0,
    weight: parseFloat(h.current_weight) || 0,
    day_change: parseFloat(h.day_change) || 0,
    day_change_percent: parseFloat(h.day_change_pct) || 0,
    is_ltcg_eligible: h.is_ltcg ?? (h.holding_days ? h.holding_days > 365 : false),
    holding_days: h.holding_days || 0,
  }));

  const isPositive = (summaryData?.total_pnl ?? 0) >= 0;
  const isDayPositive = (summaryData?.day_change ?? 0) >= 0;

  // Show message if no portfolio exists
  if (!portfolioLoading && !portfolioId) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold">Dashboard</h1>
            <p className="text-muted-foreground">
              Welcome! Get started by creating a portfolio.
            </p>
          </div>
          <RegimeIndicator regime={regime} isLoading={regimeLoading} />
        </div>
        <Card className="p-6">
          <div className="text-center">
            <h2 className="text-lg font-semibold mb-2">No Portfolio Found</h2>
            <p className="text-muted-foreground mb-4">
              Create a portfolio to start tracking your investments.
            </p>
            <a href="/portfolio" className="inline-flex items-center justify-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90">
              Go to Portfolio
            </a>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold">Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Welcome back! Here&apos;s your portfolio overview.
          </p>
        </div>
        <div data-tour="regime-indicator">
          <RegimeIndicator regime={regime} isLoading={regimeLoading} />
        </div>
      </div>

      {/* Product Tour for new users */}
      <ProductTour
        tourId={DASHBOARD_TOUR_ID}
        steps={dashboardTourSteps}
        onComplete={() => console.log('Tour completed!')}
      />

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <Card className="card-hover" data-tour="portfolio-value">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Portfolio Value</CardTitle>
            <Wallet className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <div className="text-lg sm:text-2xl font-bold tabular-nums">
              {summaryLoading ? '...' : formatCurrency(summaryData?.current_value ?? 0)}
            </div>
            <div className={cn(
              "flex items-center text-[10px] sm:text-xs",
              isDayPositive ? "text-positive" : "text-negative"
            )}>
              {isDayPositive ? (
                <ArrowUpRight className="h-3 w-3 mr-1" />
              ) : (
                <ArrowDownRight className="h-3 w-3 mr-1" />
              )}
              {formatCurrency(Math.abs(summaryData?.day_change ?? 0))} today
            </div>
          </CardContent>
        </Card>

        <Card className="card-hover" data-tour="total-pnl">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total P&L</CardTitle>
            {isPositive ? (
              <TrendingUp className="h-4 w-4 text-green-500" />
            ) : (
              <TrendingDown className="h-4 w-4 text-red-500" />
            )}
          </CardHeader>
          <CardContent>
            <div className={cn(
              "text-2xl font-bold tabular-nums",
              isPositive ? "text-positive" : "text-negative"
            )}>
              {summaryLoading ? '...' : (isPositive ? '+' : '') + formatCurrency(summaryData?.total_pnl ?? 0)}
            </div>
            <p className={cn(
              "text-xs",
              isPositive ? "text-positive" : "text-negative"
            )}>
              {isPositive ? '+' : ''}{formatPercent(summaryData?.total_pnl_percent ?? 0)} return
            </p>
          </CardContent>
        </Card>

        <Card className="card-hover" data-tour="stcg-ltcg">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">STCG Unrealized</CardTitle>
            <Activity className="h-4 w-4 text-orange-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold tabular-nums">
              {summaryLoading ? '...' : formatCurrency(summaryData?.unrealized_stcg ?? 0)}
            </div>
            <p className="text-xs text-muted-foreground">
              15% tax if realized
            </p>
          </CardContent>
        </Card>

        <Card className="card-hover">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">LTCG Unrealized</CardTitle>
            <PieChart className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold tabular-nums">
              {summaryLoading ? '...' : formatCurrency(summaryData?.unrealized_ltcg ?? 0)}
            </div>
            <p className="text-xs text-muted-foreground">
              10% tax above Rs 1.25L
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Alerts */}
      {alerts && alerts.length > 0 && (
        <Card className="border-warning/50 bg-warning/5">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-warning" />
              Alerts & Recommendations
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-1 text-sm">
              {alerts.map((alert: any, i: number) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="text-warning">•</span>
                  {alert.message}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {/* Charts Row */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2" data-tour="performance-chart">
          <CardHeader className="pb-2 sm:pb-6">
            <CardTitle className="text-base sm:text-lg">Portfolio Performance</CardTitle>
          </CardHeader>
          <CardContent className="h-[250px] sm:h-[350px]">
            <PortfolioSummaryChart />
          </CardContent>
        </Card>

        <Card data-tour="allocation-chart">
          <CardHeader className="pb-2 sm:pb-6">
            <CardTitle className="text-base sm:text-lg">Asset Allocation</CardTitle>
          </CardHeader>
          <CardContent className="h-[250px] sm:h-[350px]">
            <AllocationPieChart data={mappedHoldings} />
          </CardContent>
        </Card>
      </div>

      {/* Holdings Table */}
      <Card data-tour="holdings-table">
        <CardHeader>
          <CardTitle>Holdings</CardTitle>
        </CardHeader>
        <CardContent>
          <HoldingsTable holdings={mappedHoldings} isLoading={portfolioLoading} />
        </CardContent>
      </Card>
    </div>
  );
}
