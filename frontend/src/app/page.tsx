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
import { api } from '@/lib/api';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

export default function Dashboard() {
  const { data: portfolio, isLoading: portfolioLoading } = useQuery({
    queryKey: ['portfolio', 'primary'],
    queryFn: () => api.getPortfolio('primary'),
  });

  const { data: regime, isLoading: regimeLoading } = useQuery({
    queryKey: ['regime'],
    queryFn: () => api.getCurrentRegime(),
  });

  const { data: alerts } = useQuery({
    queryKey: ['alerts'],
    queryFn: () => api.getAlerts(),
  });

  // Mock data for demo
  const summaryData = portfolio?.summary || {
    current_value: 2547832,
    total_invested: 2100000,
    total_pnl: 447832,
    total_pnl_percent: 21.32,
    day_change: 12450,
    day_change_percent: 0.49,
    unrealized_stcg: 125000,
    unrealized_ltcg: 322832,
  };

  const isPositive = summaryData.total_pnl >= 0;
  const isDayPositive = summaryData.day_change >= 0;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Page Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Dashboard</h1>
          <p className="text-muted-foreground">
            Welcome back! Here&apos;s your portfolio overview.
          </p>
        </div>
        <RegimeIndicator regime={regime} isLoading={regimeLoading} />
      </div>

      {/* Summary Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card className="card-hover">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Portfolio Value</CardTitle>
            <Wallet className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold tabular-nums">
              {formatCurrency(summaryData.current_value)}
            </div>
            <div className={cn(
              "flex items-center text-xs",
              isDayPositive ? "text-positive" : "text-negative"
            )}>
              {isDayPositive ? (
                <ArrowUpRight className="h-3 w-3 mr-1" />
              ) : (
                <ArrowDownRight className="h-3 w-3 mr-1" />
              )}
              {formatCurrency(Math.abs(summaryData.day_change))} today
            </div>
          </CardContent>
        </Card>

        <Card className="card-hover">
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
              {isPositive ? '+' : ''}{formatCurrency(summaryData.total_pnl)}
            </div>
            <p className={cn(
              "text-xs",
              isPositive ? "text-positive" : "text-negative"
            )}>
              {isPositive ? '+' : ''}{formatPercent(summaryData.total_pnl_percent)} return
            </p>
          </CardContent>
        </Card>

        <Card className="card-hover">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">STCG Unrealized</CardTitle>
            <Activity className="h-4 w-4 text-orange-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold tabular-nums">
              {formatCurrency(summaryData.unrealized_stcg)}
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
              {formatCurrency(summaryData.unrealized_ltcg)}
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
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Portfolio Performance</CardTitle>
          </CardHeader>
          <CardContent className="h-[350px]">
            <PortfolioSummaryChart />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Asset Allocation</CardTitle>
          </CardHeader>
          <CardContent className="h-[350px]">
            <AllocationPieChart data={portfolio?.asset_allocation} />
          </CardContent>
        </Card>
      </div>

      {/* Holdings Table */}
      <Card>
        <CardHeader>
          <CardTitle>Holdings</CardTitle>
        </CardHeader>
        <CardContent>
          <HoldingsTable holdings={portfolio?.holdings || []} isLoading={portfolioLoading} />
        </CardContent>
      </Card>
    </div>
  );
}
