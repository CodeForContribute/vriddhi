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
import { ProductTour } from '@/components/ui/product-tour';
import { RISK_TOUR_ID, riskTourSteps } from '@/lib/tour-config';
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

  // Use API data or default to zeros
  const metrics = riskMetrics || {
    volatility_annual: 0,
    beta: 0,
    var_95: 0,
    cvar_95: 0,
    max_drawdown: 0,
    sharpe_ratio: 0,
    sortino_ratio: 0,
    downside_deviation: 0,
    skewness: 0,
    kurtosis: 0,
  };

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in">
      {/* Product Tour */}
      <ProductTour tourId={RISK_TOUR_ID} steps={riskTourSteps} />

      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold">Risk Analytics</h1>
          <p className="text-sm text-muted-foreground">
            Comprehensive risk analysis of your portfolio
          </p>
        </div>
        <RegimeIndicator regime={regime} isLoading={regimeLoading} />
      </div>

      {/* Risk Metrics Summary */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4" data-tour="risk-metrics">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <Activity className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              <span className="truncate">Volatility</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums">
              {formatPercent(metrics.volatility_annual * 100)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              Daily: {formatPercent(metrics.volatility_annual / Math.sqrt(252) * 100)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <BarChart3 className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              Beta
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums">
              {metrics.beta.toFixed(2)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              vs Nifty 50
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <TrendingDown className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              VaR (95%)
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums text-negative">
              -{formatPercent(metrics.var_95 * 100)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              CVaR: -{formatPercent(metrics.cvar_95 * 100)}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <AlertTriangle className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              Max Drawdown
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums text-negative">
              -{formatPercent(metrics.max_drawdown * 100)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              Historical worst
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-2">
        {/* Factor Exposures */}
        <Card data-tour="factor-exposures">
          <CardHeader className="pb-2 sm:pb-6">
            <CardTitle className="text-base sm:text-lg">Factor Exposures</CardTitle>
            <CardDescription className="text-xs sm:text-sm">
              Portfolio sensitivity to Indian market factors
            </CardDescription>
          </CardHeader>
          <CardContent className="h-[250px] sm:h-[350px]">
            <FactorExposureChart data={factors?.exposures} />
          </CardContent>
        </Card>

        {/* Correlation Heatmap */}
        <Card data-tour="correlation-matrix">
          <CardHeader className="pb-2 sm:pb-6">
            <CardTitle className="text-base sm:text-lg">Correlation Matrix</CardTitle>
            <CardDescription className="text-xs sm:text-sm">
              Cross-asset correlations (top 10 holdings)
            </CardDescription>
          </CardHeader>
          <CardContent className="h-[250px] sm:h-[350px]">
            <CorrelationHeatmap />
          </CardContent>
        </Card>
      </div>

      {/* Risk Statistics */}
      <Card data-tour="risk-statistics">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg">Risk Statistics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
            <div className="space-y-0.5 sm:space-y-1">
              <p className="text-xs sm:text-sm text-muted-foreground">Sharpe Ratio</p>
              <p className="text-lg sm:text-xl font-bold">{metrics.sharpe_ratio.toFixed(2)}</p>
            </div>
            <div className="space-y-0.5 sm:space-y-1">
              <p className="text-xs sm:text-sm text-muted-foreground">Sortino Ratio</p>
              <p className="text-lg sm:text-xl font-bold">{metrics.sortino_ratio.toFixed(2)}</p>
            </div>
            <div className="space-y-0.5 sm:space-y-1">
              <p className="text-xs sm:text-sm text-muted-foreground">Downside Dev.</p>
              <p className="text-lg sm:text-xl font-bold">{formatPercent(metrics.downside_deviation * 100)}</p>
            </div>
            <div className="space-y-0.5 sm:space-y-1">
              <p className="text-xs sm:text-sm text-muted-foreground">Skewness</p>
              <p className={cn('text-lg sm:text-xl font-bold', metrics.skewness < 0 ? 'text-negative' : '')}>
                {metrics.skewness.toFixed(2)}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Stress Tests */}
      <Card data-tour="stress-tests">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg">Stress Test Scenarios</CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Portfolio impact under historical crisis scenarios
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <StressTestTable scenarios={stressTests?.scenarios} />
        </CardContent>
      </Card>
    </div>
  );
}
