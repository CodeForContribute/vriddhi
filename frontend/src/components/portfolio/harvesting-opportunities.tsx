'use client';

import { TrendingDown, ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

interface HarvestingOpportunity {
  symbol: string;
  name?: string;
  quantity: number;
  cost_basis: number;
  current_value: number;
  unrealized_loss: number;
  tax_savings: number;
  replacement_suggestion?: string;
}

interface HarvestingOpportunitiesProps {
  opportunities?: HarvestingOpportunity[];
}

const defaultOpportunities: HarvestingOpportunity[] = [
  {
    symbol: 'TATAMOTORS',
    name: 'Tata Motors Ltd',
    quantity: 50,
    cost_basis: 95000,
    current_value: 78500,
    unrealized_loss: -16500,
    tax_savings: 2475,
    replacement_suggestion: 'M&M',
  },
  {
    symbol: 'ADANIPORTS',
    name: 'Adani Ports and SEZ',
    quantity: 40,
    cost_basis: 52000,
    current_value: 44800,
    unrealized_loss: -7200,
    tax_savings: 1080,
    replacement_suggestion: 'JSWSTEEL',
  },
  {
    symbol: 'WIPRO',
    name: 'Wipro Ltd',
    quantity: 100,
    cost_basis: 48000,
    current_value: 42500,
    unrealized_loss: -5500,
    tax_savings: 825,
    replacement_suggestion: 'TECHM',
  },
];

export function HarvestingOpportunities({ opportunities }: HarvestingOpportunitiesProps) {
  const data = opportunities || defaultOpportunities;

  if (data.length === 0) {
    return (
      <div className="py-8 text-center">
        <TrendingDown className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
        <p className="text-muted-foreground">
          No tax loss harvesting opportunities found
        </p>
        <p className="text-sm text-muted-foreground mt-1">
          All your positions are currently in profit
        </p>
      </div>
    );
  }

  const totalSavings = data.reduce((sum, op) => sum + op.tax_savings, 0);

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="flex items-center justify-between p-4 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800">
        <div>
          <p className="text-sm text-muted-foreground">Potential Tax Savings</p>
          <p className="text-2xl font-bold text-green-600">
            {formatCurrency(totalSavings)}
          </p>
        </div>
        <Button variant="outline" className="border-green-500 text-green-600 hover:bg-green-50">
          Harvest All
        </Button>
      </div>

      {/* Opportunities Table */}
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b text-left text-sm text-muted-foreground">
              <th className="pb-2">Position</th>
              <th className="pb-2 text-right">Qty</th>
              <th className="pb-2 text-right">Cost</th>
              <th className="pb-2 text-right">Current</th>
              <th className="pb-2 text-right">Loss</th>
              <th className="pb-2 text-right">Tax Saved</th>
              <th className="pb-2">Replacement</th>
              <th className="pb-2"></th>
            </tr>
          </thead>
          <tbody>
            {data.map((op) => (
              <tr key={op.symbol} className="border-b last:border-0 hover:bg-muted/50">
                <td className="py-3">
                  <div>
                    <p className="font-medium">{op.symbol}</p>
                    {op.name && (
                      <p className="text-xs text-muted-foreground">{op.name}</p>
                    )}
                  </div>
                </td>
                <td className="py-3 text-right tabular-nums">{op.quantity}</td>
                <td className="py-3 text-right tabular-nums">
                  {formatCurrency(op.cost_basis)}
                </td>
                <td className="py-3 text-right tabular-nums">
                  {formatCurrency(op.current_value)}
                </td>
                <td className="py-3 text-right tabular-nums text-negative">
                  {formatCurrency(op.unrealized_loss)}
                </td>
                <td className="py-3 text-right tabular-nums text-green-600 font-medium">
                  {formatCurrency(op.tax_savings)}
                </td>
                <td className="py-3">
                  {op.replacement_suggestion && (
                    <div className="flex items-center gap-1 text-sm text-muted-foreground">
                      <ArrowRight className="h-3 w-3" />
                      {op.replacement_suggestion}
                    </div>
                  )}
                </td>
                <td className="py-3">
                  <Button size="sm" variant="outline">
                    Harvest
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Info */}
      <div className="text-xs text-muted-foreground p-3 bg-muted rounded-lg">
        <p className="font-medium mb-1">How Tax Loss Harvesting Works:</p>
        <ul className="list-disc list-inside space-y-0.5">
          <li>Sell positions with unrealized losses to realize the loss</li>
          <li>Use realized losses to offset capital gains and reduce taxes</li>
          <li>Optionally buy similar (not identical) securities to maintain exposure</li>
          <li>Losses can be carried forward for up to 8 years if unused</li>
        </ul>
      </div>
    </div>
  );
}
