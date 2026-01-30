'use client';

import { useState } from 'react';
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
} from 'lucide-react';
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

export default function OptimizePage() {
  const [selectedMethod, setSelectedMethod] = useState('mps');
  const [selectedRisk, setSelectedRisk] = useState('moderate');
  const [jobId, setJobId] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);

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

  const startOptimization = useMutation({
    mutationFn: async () => {
      setIsOptimizing(true);
      setProgress(0);
      setOptimizationResult(null);
      setError(null);

      // Start optimization job
      if (!portfolioId) {
        throw new Error('No portfolio found. Please create a portfolio first.');
      }
      const job = await api.startOptimization(portfolioId, {
        method: selectedMethod,
        risk_profile: selectedRisk,
      });

      setJobId(job.job_id);

      // Poll for result
      let attempts = 0;
      const maxAttempts = 60;

      while (attempts < maxAttempts) {
        const status = await api.getOptimizationStatus(job.job_id);

        if (status.progress !== undefined && status.progress !== null) {
          setProgress(status.progress);
        }

        if (status.status === 'completed') {
          setOptimizationResult(status);
          setIsOptimizing(false);
          return status;
        }

        if (status.status === 'failed') {
          throw new Error(status.error || 'Optimization failed');
        }

        await new Promise(resolve => setTimeout(resolve, 1000));
        attempts++;
      }

      throw new Error('Optimization timeout');
    },
    onError: (err: any) => {
      setIsOptimizing(false);
      setError(err.message || 'Optimization failed. Please try again.');
    },
  });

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
        <Card className="border-red-200 dark:border-red-800">
          <CardContent className="py-4">
            <div className="flex items-center gap-3 text-red-600">
              <div className="p-2 rounded-full bg-red-100 dark:bg-red-900/30">
                <Zap className="h-5 w-5" />
              </div>
              <div>
                <p className="font-medium">Optimization Failed</p>
                <p className="text-sm text-muted-foreground">{error}</p>
              </div>
            </div>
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
                <button
                  key={method.id}
                  onClick={() => setSelectedMethod(method.id)}
                  className={cn(
                    'w-full p-2.5 sm:p-3 rounded-lg border text-left transition-all',
                    selectedMethod === method.id
                      ? 'border-primary bg-primary/5'
                      : 'border-border hover:border-primary/50'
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
                  <label className="text-sm font-medium">Max Position Size</label>
                  <input
                    type="range"
                    min="5"
                    max="25"
                    defaultValue="10"
                    className="w-full mt-2"
                  />
                  <div className="flex justify-between text-xs text-muted-foreground">
                    <span>5%</span>
                    <span>25%</span>
                  </div>
                </div>
                <div>
                  <label className="text-sm font-medium">Min Positions</label>
                  <input
                    type="range"
                    min="3"
                    max="20"
                    defaultValue="5"
                    className="w-full mt-2"
                  />
                </div>
                <div className="flex items-center gap-2">
                  <input type="checkbox" id="tax-aware" defaultChecked className="rounded" />
                  <label htmlFor="tax-aware" className="text-sm">Tax-aware optimization</label>
                </div>
                <div className="flex items-center gap-2">
                  <input type="checkbox" id="regime-conditional" defaultChecked className="rounded" />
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
