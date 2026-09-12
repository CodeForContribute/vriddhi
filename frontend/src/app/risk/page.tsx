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
  // Every query below used to pass the literal string 'primary' where a
  // portfolio UUID belongs, so metrics and factors 400'd and stress tests
  // 404'd - and the page rendered 0.00 for everything rather than saying so.
  const { data: portfolios } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => (await api.portfolios.list()).data,
  });
  const portfolioId: string | undefined = portfolios?.[0]?.id;

  const { data: regime, isLoading: regimeLoading } = useQuery({
    queryKey: ['regime'],
    queryFn: () => api.getCurrentRegime(),
  });

  const { data: riskMetrics, isError: metricsFailed } = useQuery({
    queryKey: ['risk-metrics', portfolioId],
    queryFn: () => api.getPortfolioRisk(portfolioId!),
    enabled: Boolean(portfolioId),
  });

  const { data: factors } = useQuery({
    queryKey: ['factor-exposures', portfolioId],
    queryFn: () => api.getFactorExposures(portfolioId!),
    enabled: Boolean(portfolioId),
  });

  const { data: stressTests } = useQuery({
    queryKey: ['stress-tests', portfolioId],
    queryFn: () => api.getStressTests(portfolioId!),
    enabled: Boolean(portfolioId),
  });

  // The API serialises Decimals as JSON strings and names the field
  // `volatility`, not `volatility_annual`. While these queries were sending
  // 'primary' and always 400ing, `metrics` was the all-zero literal below and
  // both mismatches stayed hidden; the first real response crashed the page
  // on `metrics.beta.toFixed is not a function`.
  const num = (value: unknown): number => {
    const parsed = typeof value === 'string' ? parseFloat(value) : Number(value);
    return Number.isFinite(parsed) ? parsed : 0;
  };

  // /risk/factors/{id} returns `exposures` as an object keyed by factor name,
  // with the betas as strings; the chart wants an array of
  // {factor_name, exposure, t_statistic}. Passing the raw object through
  // crashed it on `chartData.map is not a function`.
  const factorData = Object.entries(
    (factors?.exposures ?? {}) as Record<string, unknown>
  ).map(([factor_name, value]) => ({
    factor: factor_name,
    factor_name,
    exposure: num(value),
    t_statistic: 0,
  }));

  const metrics = {
    volatility_annual: num(riskMetrics?.volatility),
    beta: num(riskMetrics?.beta),
    var_95: num(riskMetrics?.var_95),
    cvar_95: num(riskMetrics?.cvar_95),
    max_drawdown: num(riskMetrics?.max_drawdown),
    sharpe_ratio: num(riskMetrics?.sharpe_ratio),
    sortino_ratio: num(riskMetrics?.sortino_ratio),
    downside_deviation: num(riskMetrics?.downside_deviation),
    skewness: num(riskMetrics?.skewness),
    kurtosis: num(riskMetrics?.kurtosis),
  };

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in">
      {/* Product Tour */}
      <ProductTour tourId={RISK_TOUR_ID} steps={riskTourSteps} />

      {/* A page of 0.00s is indistinguishable from a flat portfolio, which is
          how these queries failing for months went unnoticed. */}
      {metricsFailed && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm">
          Risk metrics could not be loaded, so the figures below are not your
          portfolio&apos;s. Try again shortly.
        </div>
      )}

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
            <FactorExposureChart data={factorData} portfolioId={portfolioId} />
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
            <CorrelationHeatmap portfolioId={portfolioId} />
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
