'use client';

import { useState, useEffect } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import {
  Play,
  Settings2,
  TrendingUp,
  Shield,
  Zap,
  ChevronRight,
  Loader2,
  Check,
  AlertCircle,
  PlusCircle,
  FolderOpen,
} from 'lucide-react';
import Link from 'next/link';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { EfficientFrontierChart } from '@/components/charts/efficient-frontier';
import { OptimizationResults } from '@/components/portfolio/optimization-results';
import { ProductTour } from '@/components/ui/product-tour';
import { OPTIMIZE_TOUR_ID, optimizeTourSteps } from '@/lib/tour-config';
import { api } from '@/lib/api';
import { cn, formatPercent } from '@/lib/utils';

const optimizationMethods = [
  {
    id: 'mps',
    name: 'Tensor Network (MPS)',
    description: 'Advanced optimization using Matrix Product States for capturing complex correlations',
    icon: Zap,
    recommended: true,
  },
  {
    id: 'mean_variance',
    name: 'Mean-Variance',
    description: 'Classic Markowitz optimization based on expected returns and covariance',
    icon: TrendingUp,
  },
  {
    id: 'risk_parity',
    name: 'Risk Parity',
    description: 'Equal risk contribution from all assets',
    icon: Shield,
  },
  {
    id: 'min_variance',
    name: 'Minimum Variance',
    description: 'Minimize portfolio volatility regardless of returns',
    icon: Shield,
  },
];

const riskProfiles = [
  { id: 'conservative', name: 'Conservative', riskAversion: 4, color: 'bg-green-500' },
  { id: 'moderate', name: 'Moderate', riskAversion: 2, color: 'bg-yellow-500' },
  { id: 'aggressive', name: 'Aggressive', riskAversion: 1, color: 'bg-red-500' },
];

// A run in progress is remembered here so leaving the page does not lose it.
const ACTIVE_JOB_KEY = 'vriddhi_active_optimization';
// The API allows 10 requests a minute; 3s leaves room for the other calls.
const POLL_INTERVAL_MS = 3000;

export default function OptimizePage() {
  const [selectedMethod, setSelectedMethod] = useState('mps');
  const [selectedRisk, setSelectedRisk] = useState('moderate');
  const [jobId, setJobId] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  // These four had no onChange and no ref, so whatever the user set here
  // never left the browser and every run went out with constraints = {}.
  const [maxPosition, setMaxPosition] = useState(10);
  const [minPositions, setMinPositions] = useState(5);
  const [taxAware, setTaxAware] = useState(true);
  const [regimeAware, setRegimeAware] = useState(true);

  // Fetch user's portfolios to get the actual portfolio ID
  const { data: portfolios } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => {
      const response = await api.portfolios.list();
      return response.data;
    },
  });

  const portfolioId = portfolios?.[0]?.id;

  const [optimizationResult, setOptimizationResult] = useState<any>(null);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);

  const startOptimization = useMutation({
    mutationFn: async () => {
      setIsOptimizing(true);
      setProgress(0);
      setOptimizationResult(null);
      setError(null);
      setErrorCode(null);

      if (!portfolioId) {
        throw { message: 'No portfolio found. Please create a portfolio first.', code: 'NO_PORTFOLIO' };
      }
      const job = await api.startOptimization(portfolioId, {
        method: selectedMethod,
        risk_profile: selectedRisk,
        tax_aware: taxAware,
        regime_aware: regimeAware,
        constraints: {
          max_single_stock: maxPosition / 100,
          min_stocks: minPositions,
        },
      });

      // Remembered so a refresh, or coming back later, picks the run up again.
      setJobId(job.job_id);
      localStorage.setItem(ACTIVE_JOB_KEY, job.job_id);
      return job;
    },
    onError: (err: any) => {
      const detail = err?.response?.data?.detail;

      if (err?.response?.status === 409 && detail?.job_id) {
        // A run is already going for this portfolio - started in another tab,
        // or still finishing. Watch that one instead of reporting a failure.
        setJobId(detail.job_id);
        localStorage.setItem(ACTIVE_JOB_KEY, detail.job_id);
        setIsOptimizing(true);
        setError(detail.message || 'An optimization is already running for this portfolio.');
        setErrorCode('optimization_already_running');
        return;
      }

      setIsOptimizing(false);
      setError(detail?.message || err.message || 'Optimization failed. Please try again.');
      setErrorCode(err.code || detail?.code || null);
    },
  });

  // Resume a run that was still going when the page was last closed.
  useEffect(() => {
    const saved = typeof window !== 'undefined' ? localStorage.getItem(ACTIVE_JOB_KEY) : null;
    if (saved) {
      setJobId(saved);
      setIsOptimizing(true);
    }
  }, []);

  // Watch the active job. An optimization is allowed half an hour server-side,
  // so there is no client-side attempt limit; the interval stays under the
  // API's 10 requests/minute cap.
  useEffect(() => {
    if (!jobId || !isOptimizing) return;

    let cancelled = false;

    const finish = () => {
      setIsOptimizing(false);
      localStorage.removeItem(ACTIVE_JOB_KEY);
    };

    const poll = async () => {
      try {
        const status = await api.getOptimizationStatus(jobId);
        if (cancelled) return;

        if (typeof status.progress === 'number') {
          setProgress(status.progress);
        }

        if (status.status === 'completed') {
          const result = await api.getOptimizationResult(jobId);
          if (cancelled) return;
          setOptimizationResult(result);
          finish();
        } else if (status.status === 'failed' || status.status === 'cancelled') {
          setError(status.error || 'Optimization failed');
          setErrorCode(status.error_code || null);
          finish();
        }
      } catch {
        // Network blips and rate limits are transient: keep watching.
      }
    };

    poll();
    const interval = setInterval(poll, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [jobId, isOptimizing]);

  const isRunning = isOptimizing || startOptimization.isPending;
  const isComplete = optimizationResult?.status === 'completed';

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in">
      {/* Product Tour */}
      <ProductTour tourId={OPTIMIZE_TOUR_ID} steps={optimizeTourSteps} />

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold">Portfolio Optimization</h1>
          <p className="text-sm text-muted-foreground">
            Optimize your portfolio using advanced algorithms
          </p>
        </div>
      </div>

      {/* Error Display */}
      {error && (
        <Card className={cn(
          "border-2",
          errorCode === 'NO_HOLDINGS' || errorCode === 'NO_PORTFOLIO'
            ? "border-amber-200 dark:border-amber-800 bg-amber-50/50 dark:bg-amber-950/20"
            : "border-red-200 dark:border-red-800 bg-red-50/50 dark:bg-red-950/20"
        )}>
          <CardContent className="py-5">
            {errorCode === 'NO_HOLDINGS' ? (
              <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4">
                <div className="p-3 rounded-full bg-amber-100 dark:bg-amber-900/30 shrink-0">
                  <FolderOpen className="h-6 w-6 text-amber-600 dark:text-amber-400" />
                </div>
                <div className="flex-1">
                  <p className="font-semibold text-amber-800 dark:text-amber-200">No Holdings Found</p>
                  <p className="text-sm text-amber-700/80 dark:text-amber-300/80 mt-1">
                    Your portfolio doesn't have any holdings yet. Add stocks or mutual funds to run optimization.
                  </p>
                </div>
                <Link href="/portfolio">
                  <Button variant="default" size="sm" className="bg-amber-600 hover:bg-amber-700 shrink-0">
                    <PlusCircle className="h-4 w-4 mr-2" />
                    Add Holdings
                  </Button>
                </Link>
              </div>
            ) : errorCode === 'NO_PORTFOLIO' ? (
              <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4">
                <div className="p-3 rounded-full bg-amber-100 dark:bg-amber-900/30 shrink-0">
                  <FolderOpen className="h-6 w-6 text-amber-600 dark:text-amber-400" />
                </div>
                <div className="flex-1">
                  <p className="font-semibold text-amber-800 dark:text-amber-200">No Portfolio Found</p>
                  <p className="text-sm text-amber-700/80 dark:text-amber-300/80 mt-1">
                    Create a portfolio first to start optimizing your investments.
                  </p>
                </div>
                <Link href="/portfolio">
                  <Button variant="default" size="sm" className="bg-amber-600 hover:bg-amber-700 shrink-0">
                    <PlusCircle className="h-4 w-4 mr-2" />
                    Create Portfolio
                  </Button>
                </Link>
              </div>
            ) : errorCode === 'INSUFFICIENT_DATA' ? (
              <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4">
                <div className="p-3 rounded-full bg-amber-100 dark:bg-amber-900/30 shrink-0">
                  <AlertCircle className="h-6 w-6 text-amber-600 dark:text-amber-400" />
                </div>
                <div className="flex-1">
                  <p className="font-semibold text-amber-800 dark:text-amber-200">Insufficient Market Data</p>
                  <p className="text-sm text-amber-700/80 dark:text-amber-300/80 mt-1">
                    Some holdings don't have enough price history for optimization. Try syncing your portfolio or check if all symbols are valid.
                  </p>
                </div>
                <Button variant="outline" size="sm" onClick={() => window.location.reload()} className="shrink-0">
                  Retry
                </Button>
              </div>
            ) : (
              <div className="flex items-center gap-3 text-red-600 dark:text-red-400">
                <div className="p-2 rounded-full bg-red-100 dark:bg-red-900/30">
                  <Zap className="h-5 w-5" />
                </div>
                <div>
                  <p className="font-medium">Optimization Failed</p>
                  <p className="text-sm text-red-600/80 dark:text-red-400/80">{error}</p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Main Content */}
      <div className="grid gap-4 sm:gap-6 lg:grid-cols-3">
        {/* Configuration Panel */}
        <div className="lg:col-span-1 space-y-4 sm:space-y-6">
          {/* Method Selection */}
          <Card data-tour="optimization-method">
            <CardHeader className="pb-2 sm:pb-6">
              <CardTitle className="text-base sm:text-lg">Optimization Method</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 sm:space-y-3">
              {optimizationMethods.map((method) => (
                // Only one optimization runs at a time per portfolio, so the
                // other techniques are not choices until this one finishes.
                <button
                  key={method.id}
                  onClick={() => setSelectedMethod(method.id)}
                  disabled={isRunning}
                  aria-disabled={isRunning}
                  className={cn(
                    'w-full p-2.5 sm:p-3 rounded-lg border text-left transition-all',
                    selectedMethod === method.id
                      ? 'border-primary bg-primary/5'
                      : 'border-border hover:border-primary/50',
                    isRunning && selectedMethod !== method.id && 'opacity-50 cursor-not-allowed'
                  )}
                >
                  <div className="flex items-start gap-2 sm:gap-3">
                    <method.icon className={cn(
                      'h-4 w-4 sm:h-5 sm:w-5 mt-0.5 shrink-0',
                      selectedMethod === method.id ? 'text-primary' : 'text-muted-foreground'
                    )} />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-1.5 sm:gap-2 flex-wrap">
                        <span className="text-sm sm:text-base font-medium">{method.name}</span>
                        {method.recommended && (
                          <span className="text-[10px] sm:text-xs bg-primary/10 text-primary px-1.5 sm:px-2 py-0.5 rounded">
                            Recommended
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] sm:text-xs text-muted-foreground mt-0.5 sm:mt-1 line-clamp-2">
                        {method.description}
                      </p>
                    </div>
                    {selectedMethod === method.id && (
                      <Check className="h-4 w-4 text-primary shrink-0" />
                    )}
                  </div>
                </button>
              ))}
            </CardContent>
          </Card>

          {/* Risk Profile */}
          <Card data-tour="risk-profile">
            <CardHeader className="pb-2 sm:pb-6">
              <CardTitle className="text-base sm:text-lg">Risk Profile</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex gap-1.5 sm:gap-2">
                {riskProfiles.map((profile) => (
                  <button
                    key={profile.id}
                    onClick={() => setSelectedRisk(profile.id)}
                    className={cn(
                      'flex-1 p-2 sm:p-3 rounded-lg border text-center transition-all',
                      selectedRisk === profile.id
                        ? 'border-primary bg-primary/5'
                        : 'border-border hover:border-primary/50'
                    )}
                  >
                    <div className={cn('h-2 w-2 rounded-full mx-auto mb-1.5 sm:mb-2', profile.color)} />
                    <span className="text-xs sm:text-sm font-medium">{profile.name}</span>
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Advanced Settings */}
          <Card data-tour="advanced-settings">
            <CardHeader>
              <button
                onClick={() => setShowAdvanced(!showAdvanced)}
                className="flex items-center justify-between w-full"
              >
                <CardTitle className="text-lg">Advanced Settings</CardTitle>
                <ChevronRight className={cn(
                  'h-4 w-4 transition-transform',
                  showAdvanced && 'rotate-90'
                )} />
              </button>
            </CardHeader>
            {showAdvanced && (
              <CardContent className="space-y-4">
                <div>
                  <div className="flex items-baseline justify-between">
                    <label htmlFor="max-position" className="text-sm font-medium">
                      Max Position Size
                    </label>
                    <span className="text-sm tabular-nums">{maxPosition}%</span>
                  </div>
                  <input
                    id="max-position"
                    type="range"
                    min="5"
                    max="25"
                    value={maxPosition}
                    onChange={(e) => setMaxPosition(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full mt-2"
                  />
                  <div className="flex justify-between text-xs text-muted-foreground">
                    <span>5%</span>
                    <span>25%</span>
                  </div>
                </div>
                <div>
                  <div className="flex items-baseline justify-between">
                    <label htmlFor="min-positions" className="text-sm font-medium">
                      Min Positions
                    </label>
                    <span className="text-sm tabular-nums">{minPositions}</span>
                  </div>
                  <input
                    id="min-positions"
                    type="range"
                    min="3"
                    max="20"
                    value={minPositions}
                    onChange={(e) => setMinPositions(Number(e.target.value))}
                    disabled={isRunning}
                    className="w-full mt-2"
                  />
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="tax-aware"
                    checked={taxAware}
                    onChange={(e) => setTaxAware(e.target.checked)}
                    disabled={isRunning}
                    className="rounded"
                  />
                  <label htmlFor="tax-aware" className="text-sm">Tax-aware optimization</label>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    id="regime-conditional"
                    checked={regimeAware}
                    onChange={(e) => setRegimeAware(e.target.checked)}
                    disabled={isRunning}
                    className="rounded"
                  />
                  <label htmlFor="regime-conditional" className="text-sm">Regime-conditional</label>
                </div>
              </CardContent>
            )}
          </Card>

          {/* Run Button */}
          <Button
            className="w-full"
            size="lg"
            onClick={() => startOptimization.mutate()}
            disabled={isRunning || startOptimization.isPending || !portfolioId}
            data-tour="run-optimization"
          >
            {isRunning || startOptimization.isPending ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Optimizing...
              </>
            ) : (
              <>
                <Play className="h-4 w-4 mr-2" />
                Run Optimization
              </>
            )}
          </Button>
        </div>

        {/* Results Panel */}
        <div className="lg:col-span-2 space-y-4 sm:space-y-6">
          {/* Progress */}
          {isRunning && (
            <Card>
              <CardContent className="py-6">
                <div className="flex items-center gap-4">
                  <Loader2 className="h-8 w-8 animate-spin text-primary" />
                  <div className="flex-1">
                    <p className="font-medium">Optimization in progress...</p>
                    <p className="text-sm text-muted-foreground">
                      Computing optimal weights using {selectedMethod === 'mps' ? 'Tensor Network' : selectedMethod}
                    </p>
                    <div className="mt-2 h-2 bg-muted rounded-full overflow-hidden">
                      <div
                        className="h-full bg-primary transition-all duration-300"
                        style={{ width: progress + '%' }}
                      />
                    </div>
                  </div>
                  <span className="text-2xl font-bold tabular-nums">
                    {progress}%
                  </span>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Efficient Frontier */}
          <Card data-tour="efficient-frontier">
            <CardHeader className="pb-2 sm:pb-6">
              <CardTitle className="text-base sm:text-lg">Efficient Frontier</CardTitle>
              <CardDescription className="text-xs sm:text-sm">
                Risk-return tradeoff visualization
              </CardDescription>
            </CardHeader>
            <CardContent className="h-[250px] sm:h-[350px]">
              <EfficientFrontierChart
                currentPortfolio={isComplete ? optimizationResult?.current_metrics : null}
                optimizedPortfolio={isComplete ? optimizationResult?.optimized_metrics : null}
              />
            </CardContent>
          </Card>

          {/* Results */}
          {isComplete && optimizationResult && (
            <OptimizationResults result={optimizationResult} />
          )}
        </div>
      </div>
    </div>
  );
}
