'use client';

import { useQuery } from '@tanstack/react-query';
import { 
  Activity, 
  TrendingDown, 
  AlertTriangle, 
  BarChart3,
  PieChart,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { RegimeIndicator } from '@/components/ui/regime-indicator';
import { FactorExposureChart } from '@/components/charts/factor-exposure';
import { CorrelationHeatmap } from '@/components/charts/correlation-heatmap';
import { StressTestTable } from '@/components/portfolio/stress-test-table';
import { api } from '@/lib/api';
import { formatPercent, cn } from '@/lib/utils';

export default function RiskPage() {
  const { data: regime, isLoading: regimeLoading } = useQuery({
    queryKey: ['regime'],
    queryFn: () => api.getCurrentRegime(),
  });

  const { data: riskMetrics } = useQuery({
    queryKey: ['risk-metrics', 'primary'],
    queryFn: () => api.getPortfolioRisk('primary'),
  });

  const { data: factors } = useQuery({
    queryKey: ['factor-exposures', 'primary'],
    queryFn: () => api.getFactorExposures('primary'),
  });

  const { data: stressTests } = useQuery({
    queryKey: ['stress-tests', 'primary'],
    queryFn: () => api.getStressTests('primary'),
  });

  // Mock data
  const metrics = riskMetrics || {
    volatility_annual: 0.18,
    beta: 1.05,
    var_95: 0.028,
    cvar_95: 0.042,
    max_drawdown: 0.15,
    sharpe_ratio: 1.2,
    sortino_ratio: 1.5,
    downside_deviation: 0.12,
    skewness: -0.3,
    kurtosis: 3.5,
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Risk Analytics</h1>
          <p className="text-muted-foreground">
            Comprehensive risk analysis of your portfolio
          </p>
        </div>
        <RegimeIndicator regime={regime} isLoading={regimeLoading} />
      </div>

      {/* Risk Metrics Summary */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <Activity className="h-4 w-4" />
              Volatility (Annual)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums">
              {formatPercent(metrics.volatility_annual * 100)}
            </p>
            <p className="text-xs text-muted-foreground">
              Daily: {formatPercent(metrics.volatility_annual / Math.sqrt(252) * 100)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <BarChart3 className="h-4 w-4" />
              Beta
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums">
              {metrics.beta.toFixed(2)}
            </p>
            <p className="text-xs text-muted-foreground">
              vs Nifty 50
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <TrendingDown className="h-4 w-4" />
              VaR (95%)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums text-negative">
              -{formatPercent(metrics.var_95 * 100)}
            </p>
            <p className="text-xs text-muted-foreground">
              CVaR: -{formatPercent(metrics.cvar_95 * 100)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <AlertTriangle className="h-4 w-4" />
              Max Drawdown
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums text-negative">
              -{formatPercent(metrics.max_drawdown * 100)}
            </p>
            <p className="text-xs text-muted-foreground">
              Historical worst
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Factor Exposures */}
        <Card>
          <CardHeader>
            <CardTitle>Factor Exposures</CardTitle>
            <CardDescription>
              Portfolio sensitivity to Indian market factors
            </CardDescription>
          </CardHeader>
          <CardContent className="h-[350px]">
            <FactorExposureChart data={factors?.exposures} />
          </CardContent>
        </Card>

        {/* Correlation Heatmap */}
        <Card>
          <CardHeader>
            <CardTitle>Correlation Matrix</CardTitle>
            <CardDescription>
              Cross-asset correlations (top 10 holdings)
            </CardDescription>
          </CardHeader>
          <CardContent className="h-[350px]">
            <CorrelationHeatmap />
          </CardContent>
        </Card>
      </div>

      {/* Risk Statistics */}
      <Card>
        <CardHeader>
          <CardTitle>Risk Statistics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">Sharpe Ratio</p>
              <p className="text-xl font-bold">{metrics.sharpe_ratio.toFixed(2)}</p>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">Sortino Ratio</p>
              <p className="text-xl font-bold">{metrics.sortino_ratio.toFixed(2)}</p>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">Downside Deviation</p>
              <p className="text-xl font-bold">{formatPercent(metrics.downside_deviation * 100)}</p>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">Skewness</p>
              <p className={cn('text-xl font-bold', metrics.skewness < 0 ? 'text-negative' : '')}>
                {metrics.skewness.toFixed(2)}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Stress Tests */}
      <Card>
        <CardHeader>
          <CardTitle>Stress Test Scenarios</CardTitle>
          <CardDescription>
            Portfolio impact under historical crisis scenarios
          </CardDescription>
        </CardHeader>
        <CardContent>
          <StressTestTable scenarios={stressTests?.scenarios} />
        </CardContent>
      </Card>
    </div>
  );
}
