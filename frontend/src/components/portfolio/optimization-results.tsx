'use client';

import { ArrowRight, TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { cn, formatCurrency, formatPercent, getValueColor } from '@/lib/utils';

interface OptimizationResultsProps {
  result: {
    weights: Array<{
      symbol: string;
      name?: string;
      current_weight: number;
      target_weight: number;
      weight_change: number;
      trade_direction: 'buy' | 'sell' | 'hold';
      trade_value: number;
    }>;
    current_metrics: {
      expected_return: number;
      volatility: number;
      sharpe_ratio: number;
      var_95: number;
    };
    optimized_metrics: {
      expected_return: number;
      volatility: number;
      sharpe_ratio: number;
      var_95: number;
    };
    comparison: Array<{
      metric: string;
      current: number;
      optimized: number;
      change: number;
    }>;
    total_buy_value: number;
    total_sell_value: number;
    estimated_fees: number;
    estimated_tax: number;
  };
}

export function OptimizationResults({ result }: OptimizationResultsProps) {
  const metricLabels: Record<string, string> = {
    expected_return: 'Expected Return',
    volatility: 'Volatility',
    sharpe_ratio: 'Sharpe Ratio',
    var_95: 'VaR (95%)',
    cvar_95: 'CVaR (95%)',
    effective_n: 'Effective Positions',
  };

  return (
    <div className="space-y-6">
      {/* Metrics Comparison */}
      <Card>
        <CardHeader>
          <CardTitle>Performance Comparison</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {result.comparison?.slice(0, 4).map((item) => {
              const isImprovement = 
                item.metric === 'volatility' || item.metric === 'var_95'
                  ? item.change < 0
                  : item.change > 0;
              
              return (
                <div key={item.metric} className="p-4 rounded-lg bg-muted/50">
                  <p className="text-sm text-muted-foreground">
                    {metricLabels[item.metric] || item.metric}
                  </p>
                  <div className="flex items-end gap-2 mt-1">
                    <span className="text-2xl font-bold tabular-nums">
                      {item.metric.includes('ratio') || item.metric === 'effective_n'
                        ? item.optimized.toFixed(2)
                        : formatPercent(item.optimized * 100)}
                    </span>
                    <span className={cn(
                      'text-sm flex items-center',
                      isImprovement ? 'text-positive' : 'text-negative'
                    )}>
                      {isImprovement ? (
                        <ArrowUpRight className="h-3 w-3" />
                      ) : (
                        <ArrowDownRight className="h-3 w-3" />
                      )}
                      {Math.abs(item.change * 100).toFixed(1)}%
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    Current: {item.metric.includes('ratio') || item.metric === 'effective_n'
                      ? item.current.toFixed(2)
                      : formatPercent(item.current * 100)}
                  </p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Trades Summary */}
      <Card>
        <CardHeader>
          <CardTitle>Recommended Trades</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3 mb-6">
            <div className="p-4 rounded-lg bg-green-500/10 border border-green-500/20">
              <p className="text-sm text-muted-foreground">Total Buy</p>
              <p className="text-xl font-bold text-green-600">
                {formatCurrency(result.total_buy_value)}
              </p>
            </div>
            <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/20">
              <p className="text-sm text-muted-foreground">Total Sell</p>
              <p className="text-xl font-bold text-red-600">
                {formatCurrency(result.total_sell_value)}
              </p>
            </div>
            <div className="p-4 rounded-lg bg-muted">
              <p className="text-sm text-muted-foreground">Est. Costs</p>
              <p className="text-xl font-bold">
                {formatCurrency(result.estimated_fees + result.estimated_tax)}
              </p>
              <p className="text-xs text-muted-foreground">
                Fees: {formatCurrency(result.estimated_fees)} · Tax: {formatCurrency(result.estimated_tax)}
              </p>
            </div>
          </div>

          {/* Trades Table */}
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b text-left text-sm text-muted-foreground">
                  <th className="pb-2">Symbol</th>
                  <th className="pb-2 text-right">Current</th>
                  <th className="pb-2 text-center">→</th>
                  <th className="pb-2 text-right">Target</th>
                  <th className="pb-2 text-right">Change</th>
                  <th className="pb-2 text-right">Trade Value</th>
                  <th className="pb-2 text-center">Action</th>
                </tr>
              </thead>
              <tbody>
                {result.weights?.filter(w => w.trade_direction !== 'hold').map((weight) => (
                  <tr key={weight.symbol} className="border-b last:border-0">
                    <td className="py-3">
                      <div>
                        <p className="font-medium">{weight.symbol}</p>
                        {weight.name && (
                          <p className="text-xs text-muted-foreground">{weight.name}</p>
                        )}
                      </div>
                    </td>
                    <td className="py-3 text-right tabular-nums">
                      {formatPercent(weight.current_weight * 100)}
                    </td>
                    <td className="py-3 text-center">
                      <ArrowRight className="h-4 w-4 mx-auto text-muted-foreground" />
                    </td>
                    <td className="py-3 text-right tabular-nums font-medium">
                      {formatPercent(weight.target_weight * 100)}
                    </td>
                    <td className={cn(
                      'py-3 text-right tabular-nums',
                      getValueColor(weight.weight_change)
                    )}>
                      {weight.weight_change >= 0 ? '+' : ''}
                      {formatPercent(weight.weight_change * 100)}
                    </td>
                    <td className="py-3 text-right tabular-nums">
                      {formatCurrency(Math.abs(weight.trade_value))}
                    </td>
                    <td className="py-3 text-center">
                      <span className={cn(
                        'inline-flex items-center px-2 py-0.5 rounded text-xs font-medium',
                        weight.trade_direction === 'buy'
                          ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                          : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                      )}>
                        {weight.trade_direction === 'buy' ? (
                          <TrendingUp className="h-3 w-3 mr-1" />
                        ) : (
                          <TrendingDown className="h-3 w-3 mr-1" />
                        )}
                        {weight.trade_direction.toUpperCase()}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Action Buttons */}
      <div className="flex justify-end gap-3">
        <Button variant="outline">Save as Draft</Button>
        <Button variant="outline">Export Report</Button>
        <Button>Execute Trades</Button>
      </div>
    </div>
  );
}
