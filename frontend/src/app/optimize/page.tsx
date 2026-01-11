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

  const { data: portfolio } = useQuery({
    queryKey: ['portfolio', 'primary'],
    queryFn: () => api.getPortfolio('primary'),
  });

  const { data: optimizationResult, isLoading: resultLoading } = useQuery({
    queryKey: ['optimization', jobId],
    queryFn: () => api.getOptimizationStatus(jobId!),
    enabled: !!jobId,
    refetchInterval: (data) => 
      data?.status === 'running' ? 2000 : false,
  });

  const [mockResult, setMockResult] = useState<any>(null);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [progress, setProgress] = useState(0);

  const startOptimization = useMutation({
    mutationFn: async () => {
      // Simulate optimization with mock data
      setIsOptimizing(true);
      setProgress(0);
      setMockResult(null);

      // Simulate progress
      for (let i = 0; i <= 100; i += 10) {
        await new Promise(resolve => setTimeout(resolve, 200));
        setProgress(i);
      }

      // Generate mock optimization result
      const mockOptimizationResult = {
        status: 'completed',
        job_id: 'mock-' + Date.now(),
        method: selectedMethod,
        current_metrics: {
          expected_return: 12.5,
          volatility: 18.2,
          sharpe_ratio: 0.68,
        },
        optimized_metrics: {
          expected_return: 15.8,
          volatility: 16.5,
          sharpe_ratio: 0.96,
        },
        current_weights: [
          { symbol: 'RELIANCE', name: 'Reliance Industries', weight: 15.2 },
          { symbol: 'TCS', name: 'Tata Consultancy', weight: 12.8 },
          { symbol: 'HDFCBANK', name: 'HDFC Bank', weight: 11.5 },
          { symbol: 'INFY', name: 'Infosys', weight: 9.8 },
          { symbol: 'ICICIBANK', name: 'ICICI Bank', weight: 8.5 },
          { symbol: 'HINDUNILVR', name: 'Hindustan Unilever', weight: 7.2 },
          { symbol: 'ITC', name: 'ITC Ltd', weight: 6.5 },
          { symbol: 'BHARTIARTL', name: 'Bharti Airtel', weight: 5.8 },
          { symbol: 'KOTAKBANK', name: 'Kotak Bank', weight: 5.5 },
          { symbol: 'Others', name: 'Other Holdings', weight: 17.2 },
        ],
        optimized_weights: [
          { symbol: 'RELIANCE', name: 'Reliance Industries', weight: 10.0 },
          { symbol: 'TCS', name: 'Tata Consultancy', weight: 10.0 },
          { symbol: 'HDFCBANK', name: 'HDFC Bank', weight: 10.0 },
          { symbol: 'INFY', name: 'Infosys', weight: 10.0 },
          { symbol: 'ICICIBANK', name: 'ICICI Bank', weight: 10.0 },
          { symbol: 'HINDUNILVR', name: 'Hindustan Unilever', weight: 10.0 },
          { symbol: 'ITC', name: 'ITC Ltd', weight: 10.0 },
          { symbol: 'BHARTIARTL', name: 'Bharti Airtel', weight: 10.0 },
          { symbol: 'KOTAKBANK', name: 'Kotak Bank', weight: 10.0 },
          { symbol: 'BAJFINANCE', name: 'Bajaj Finance', weight: 10.0 },
        ],
        trades: [
          { symbol: 'RELIANCE', action: 'SELL', quantity: 5, value: 14375, tax_impact: 450 },
          { symbol: 'BAJFINANCE', action: 'BUY', quantity: 2, value: 15200, tax_impact: 0 },
          { symbol: 'HINDUNILVR', action: 'BUY', quantity: 3, value: 7500, tax_impact: 0 },
        ],
        summary: {
          expected_return_improvement: 3.3,
          volatility_reduction: 1.7,
          sharpe_improvement: 0.28,
          estimated_tax_impact: 450,
          turnover: 12.5,
        },
      };

      setMockResult(mockOptimizationResult);
      setIsOptimizing(false);
      return mockOptimizationResult;
    },
  });

  const isRunning = isOptimizing;
  const isComplete = mockResult?.status === 'completed';

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Portfolio Optimization</h1>
          <p className="text-muted-foreground">
            Optimize your portfolio allocation using advanced algorithms
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Configuration Panel */}
        <div className="lg:col-span-1 space-y-6">
          {/* Method Selection */}
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Optimization Method</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {optimizationMethods.map((method) => (
                <button
                  key={method.id}
                  onClick={() => setSelectedMethod(method.id)}
                  className={cn(
                    'w-full p-3 rounded-lg border text-left transition-all',
                    selectedMethod === method.id
                      ? 'border-primary bg-primary/5'
                      : 'border-border hover:border-primary/50'
                  )}
                >
                  <div className="flex items-start gap-3">
                    <method.icon className={cn(
                      'h-5 w-5 mt-0.5',
                      selectedMethod === method.id ? 'text-primary' : 'text-muted-foreground'
                    )} />
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-medium">{method.name}</span>
                        {method.recommended && (
                          <span className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded">
                            Recommended
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-muted-foreground mt-1">
                        {method.description}
                      </p>
                    </div>
                    {selectedMethod === method.id && (
                      <Check className="h-4 w-4 text-primary" />
                    )}
                  </div>
                </button>
              ))}
            </CardContent>
          </Card>

          {/* Risk Profile */}
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Risk Profile</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex gap-2">
                {riskProfiles.map((profile) => (
                  <button
                    key={profile.id}
                    onClick={() => setSelectedRisk(profile.id)}
                    className={cn(
                      'flex-1 p-3 rounded-lg border text-center transition-all',
                      selectedRisk === profile.id
                        ? 'border-primary bg-primary/5'
                        : 'border-border hover:border-primary/50'
                    )}
                  >
                    <div className={cn('h-2 w-2 rounded-full mx-auto mb-2', profile.color)} />
                    <span className="text-sm font-medium">{profile.name}</span>
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Advanced Settings */}
          <Card>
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
            disabled={isRunning || startOptimization.isPending}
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
        <div className="lg:col-span-2 space-y-6">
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
          <Card>
            <CardHeader>
              <CardTitle>Efficient Frontier</CardTitle>
              <CardDescription>
                Risk-return tradeoff visualization
              </CardDescription>
            </CardHeader>
            <CardContent className="h-[350px]">
              <EfficientFrontierChart
                currentPortfolio={isComplete ? mockResult?.current_metrics : null}
                optimizedPortfolio={isComplete ? mockResult?.optimized_metrics : null}
              />
            </CardContent>
          </Card>

          {/* Results */}
          {isComplete && mockResult && (
            <OptimizationResults result={mockResult} />
          )}
        </div>
      </div>
    </div>
  );
}
