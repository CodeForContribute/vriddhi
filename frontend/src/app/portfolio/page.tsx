'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Plus, Upload, RefreshCw, Download, Filter } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { HoldingsTable } from '@/components/portfolio/holdings-table';
import { AllocationPieChart } from '@/components/charts/allocation-pie';
import { PerformanceChart } from '@/components/charts/performance-chart';
import { api } from '@/lib/api';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

export default function PortfolioPage() {
  const [selectedPeriod, setSelectedPeriod] = useState('1Y');
  const periods = ['1M', '3M', '6M', '1Y', '3Y', '5Y', 'ALL'];

  const { data: portfolio, isLoading } = useQuery({
    queryKey: ['portfolio', 'primary'],
    queryFn: () => api.getPortfolio('primary'),
  });

  const { data: performance } = useQuery({
    queryKey: ['portfolio-performance', 'primary', selectedPeriod],
    queryFn: () => api.getPortfolioPerformance('primary', selectedPeriod),
  });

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
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Portfolio</h1>
          <p className="text-muted-foreground">
            Manage and track your investments
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm">
            <Upload className="h-4 w-4 mr-2" />
            Import
          </Button>
          <Button variant="outline" size="sm">
            <RefreshCw className="h-4 w-4 mr-2" />
            Sync
          </Button>
          <Button size="sm">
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
          <CardTitle>Holdings ({portfolio?.holdings?.length || 0})</CardTitle>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm">
              <Filter className="h-4 w-4 mr-2" />
              Filter
            </Button>
            <Button variant="outline" size="sm">
              <Download className="h-4 w-4 mr-2" />
              Export
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <HoldingsTable holdings={portfolio?.holdings || []} isLoading={isLoading} />
        </CardContent>
      </Card>
    </div>
  );
}
