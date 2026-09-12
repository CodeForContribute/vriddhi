'use client';

import { useState } from 'react';
import { ArrowRight, TrendingUp, TrendingDown, ArrowUpRight, ArrowDownRight, X, Download, AlertTriangle } from 'lucide-react';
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
    method?: string;
    job_id?: string;
  };
}

// Modal Component
function Modal({ isOpen, onClose, title, children }: { isOpen: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/50" onClick={onClose} />
      <div className="relative bg-card rounded-lg shadow-lg border w-full max-w-md mx-4 p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function OptimizationResults({ result }: OptimizationResultsProps) {
  const [showExecuteModal, setShowExecuteModal] = useState(false);

  const metricLabels: Record<string, string> = {
    expected_return: 'Expected Return',
    volatility: 'Volatility',
    sharpe_ratio: 'Sharpe Ratio',
    var_95: 'VaR (95%)',
    cvar_95: 'CVaR (95%)',
    effective_n: 'Effective Positions',
  };

  // Export Report handler
  const handleExportReport = () => {
    const report = {
      title: 'Portfolio Optimization Report',
      generated: new Date().toISOString(),
      method: result.method || 'Tensor Network (MPS)',
      summary: {
        total_buy_value: result.total_buy_value,
        total_sell_value: result.total_sell_value,
        estimated_fees: result.estimated_fees,
        estimated_tax: result.estimated_tax,
        net_investment: result.total_buy_value - result.total_sell_value,
      },
      metrics: {
        current: result.current_metrics,
        optimized: result.optimized_metrics,
        improvements: result.comparison,
      },
      trades: result.weights.filter(w => w.trade_direction !== 'hold').map(w => ({
        symbol: w.symbol,
        name: w.name,
        action: w.trade_direction.toUpperCase(),
        current_weight: (w.current_weight * 100).toFixed(2) + '%',
        target_weight: (w.target_weight * 100).toFixed(2) + '%',
        change: (w.weight_change * 100).toFixed(2) + '%',
        trade_value: w.trade_value,
      })),
    };

    // Generate CSV for trades
    const csvHeaders = ['Symbol', 'Name', 'Action', 'Current Weight', 'Target Weight', 'Change', 'Trade Value'];
    const csvRows = report.trades.map(t => [
      t.symbol,
      t.name || '',
      t.action,
      t.current_weight,
      t.target_weight,
      t.change,
      t.trade_value,
    ]);

    const csvContent = [
      '# Portfolio Optimization Report',
      `# Generated: ${new Date().toLocaleString()}`,
      `# Method: ${report.method}`,
      '',
      '# Summary',
      `Total Buy Value,${report.summary.total_buy_value}`,
      `Total Sell Value,${report.summary.total_sell_value}`,
      `Estimated Fees,${report.summary.estimated_fees}`,
      `Estimated Tax,${report.summary.estimated_tax}`,
      `Net Investment,${report.summary.net_investment}`,
      '',
      '# Recommended Trades',
      csvHeaders.join(','),
      ...csvRows.map(row => row.map(cell =>
        typeof cell === 'string' && cell.includes(',') ? `"${cell}"` : cell
      ).join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `optimization_report_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
  };

  // Vriddhi does not place orders. This used to fake three "Connecting to
  // broker..." steps and then write invented holdings to localStorage, so the
  // user was told their orders had gone through and shown a profit that never
  // existed. Until real order placement exists, the honest thing we can offer
  // is the order list itself, in a form they can hand to their broker.
  const orders = (result.weights ?? []).filter((w) => w.trade_direction !== 'hold');

  const handleDownloadOrders = () => {
    const rows = [
      ['Symbol', 'Action', 'Current Weight %', 'Target Weight %', 'Approx Value (INR)'],
      ...orders.map((w) => [
        w.symbol,
        w.trade_direction.toUpperCase(),
        (w.current_weight * 100).toFixed(2),
        (w.target_weight * 100).toFixed(2),
        Math.round(w.trade_value).toString(),
      ]),
    ];
    const csv = rows.map((r) => r.join(',')).join('\n');
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
    link.download = `orders_${new Date().toISOString().split('T')[0]}.csv`;
    link.click();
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
                  <th className="pb-2 text-center"></th>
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
        <Button variant="outline" onClick={handleExportReport}>
          <Download className="h-4 w-4 mr-2" />
          Export Report
        </Button>
        <Button onClick={() => setShowExecuteModal(true)}>
          Review Orders
        </Button>
      </div>


      {/* Order list. Vriddhi cannot place orders - see handleDownloadOrders. */}
      <Modal isOpen={showExecuteModal} onClose={() => setShowExecuteModal(false)} title="Review Orders">
        <div className="space-y-4">
          <div className="p-4 bg-yellow-500/10 border border-yellow-500/20 rounded-lg flex gap-3">
            <AlertTriangle className="h-5 w-5 text-yellow-600 flex-shrink-0" />
            <div>
              <p className="text-sm font-medium">Vriddhi does not place orders</p>
              <p className="text-xs text-muted-foreground mt-1">
                Place these {orders.length} orders with your broker yourself. Download the
                list below, and check each price before you trade - these values are from
                the close on the day this optimization ran.
              </p>
            </div>
          </div>

          {orders.length === 0 ? (
            <p className="text-sm text-muted-foreground py-2">
              No trades needed. Your portfolio already matches the target within half a percent.
            </p>
          ) : (
            <div className="max-h-64 overflow-y-auto -mx-1 px-1">
              <table className="w-full text-sm">
                <thead className="text-xs text-muted-foreground">
                  <tr className="border-b">
                    <th className="text-left font-medium py-2">Symbol</th>
                    <th className="text-left font-medium py-2">Action</th>
                    <th className="text-right font-medium py-2">Weight</th>
                    <th className="text-right font-medium py-2">Approx value</th>
                  </tr>
                </thead>
                <tbody>
                  {orders.map((w) => (
                    <tr key={w.symbol} className="border-b last:border-0">
                      <td className="py-2 font-medium">{w.symbol}</td>
                      <td className={cn(
                        'py-2 font-medium',
                        w.trade_direction === 'buy' ? 'text-green-600' : 'text-red-600'
                      )}>
                        {w.trade_direction === 'buy' ? 'Buy' : 'Sell'}
                      </td>
                      <td className="py-2 text-right text-muted-foreground">
                        {(w.current_weight * 100).toFixed(1)}% &rarr; {(w.target_weight * 100).toFixed(1)}%
                      </td>
                      <td className="py-2 text-right">{formatCurrency(w.trade_value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setShowExecuteModal(false)}>
              Close
            </Button>
            <Button onClick={handleDownloadOrders} disabled={orders.length === 0}>
              <Download className="h-4 w-4 mr-2" />
              Download order list
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
