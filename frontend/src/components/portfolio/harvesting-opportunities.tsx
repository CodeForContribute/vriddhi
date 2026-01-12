'use client';

import { useState } from 'react';
import { TrendingDown, ArrowRight, Loader2, Check, AlertCircle, PartyPopper } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';
import { useToast } from '@/components/ui/toast';
import { useQueryClient } from '@tanstack/react-query';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';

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

interface HarvestResult {
  lot_id: string;
  symbol: string;
  quantity: number;
  sell_price: number;
  realized_loss: number;
  tax_savings: number;
  replacement_symbol?: string;
  replacement_quantity?: number;
  status: string;
}

interface HarvestAllResult {
  harvested_count: number;
  total_realized_loss: number;
  total_tax_savings: number;
  results: HarvestResult[];
  status: string;
}

interface HarvestingOpportunitiesProps {
  opportunities?: HarvestingOpportunity[];
  portfolioId?: string;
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

export function HarvestingOpportunities({ opportunities, portfolioId = 'default' }: HarvestingOpportunitiesProps) {
  const [data, setData] = useState(opportunities || defaultOpportunities);
  const [harvestingSymbol, setHarvestingSymbol] = useState<string | null>(null);
  const [harvestingAll, setHarvestingAll] = useState(false);
  const [showConfirmDialog, setShowConfirmDialog] = useState(false);
  const [confirmAction, setConfirmAction] = useState<'single' | 'all'>('single');
  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const [harvestedSymbols, setHarvestedSymbols] = useState<Set<string>>(new Set());
  const [totalRealizedSavings, setTotalRealizedSavings] = useState(0);
  const [showResultsDialog, setShowResultsDialog] = useState(false);
  const [harvestResults, setHarvestResults] = useState<HarvestAllResult | null>(null);

  const { success, error } = useToast();
  const queryClient = useQueryClient();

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
  const remainingOpportunities = data.filter(op => !harvestedSymbols.has(op.symbol));
  const remainingSavings = remainingOpportunities.reduce((sum, op) => sum + op.tax_savings, 0);

  const handleHarvestSingle = async (symbol: string, replacement?: string) => {
    setHarvestingSymbol(symbol);
    try {
      const response = await fetch(`/api/proxy/tax/portfolio/${portfolioId}/harvest/${symbol}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ replacement_symbol: replacement }),
      });

      if (!response.ok) {
        throw new Error('Failed to execute harvest');
      }

      const result: HarvestResult = await response.json();

      // Mark as harvested and accumulate savings
      setHarvestedSymbols(prev => new Set([...prev, symbol]));
      setTotalRealizedSavings(prev => prev + result.tax_savings);

      // Invalidate queries to refresh portfolio data
      queryClient.invalidateQueries({ queryKey: ['portfolio'] });
      queryClient.invalidateQueries({ queryKey: ['tax-harvest'] });

      success(
        'Harvest Executed',
        `Sold ${result.quantity} ${result.symbol}. Tax savings: ${formatCurrency(result.tax_savings)}`
      );

    } catch (err) {
      console.error('Harvest error:', err);
      error(
        'Harvest Failed',
        'Could not execute the harvest. Please try again.'
      );
    } finally {
      setHarvestingSymbol(null);
    }
  };

  const handleHarvestAll = async () => {
    setHarvestingAll(true);
    try {
      const response = await fetch(`/api/proxy/tax/portfolio/${portfolioId}/harvest-all`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ include_replacements: true }),
      });

      if (!response.ok) {
        throw new Error('Failed to execute harvest all');
      }

      const result: HarvestAllResult = await response.json();

      // Mark all as harvested and accumulate savings
      const allSymbols = result.results.map(r => r.symbol);
      setHarvestedSymbols(prev => new Set([...prev, ...allSymbols]));
      setTotalRealizedSavings(prev => prev + result.total_tax_savings);

      // Invalidate queries to refresh portfolio data
      queryClient.invalidateQueries({ queryKey: ['portfolio'] });
      queryClient.invalidateQueries({ queryKey: ['tax-harvest'] });

      // Store results and show summary dialog
      setHarvestResults(result);
      setShowResultsDialog(true);

      success(
        'All Harvests Executed',
        `Harvested ${result.harvested_count} positions. Total tax savings: ${formatCurrency(result.total_tax_savings)}`
      );

    } catch (err) {
      console.error('Harvest all error:', err);
      error(
        'Harvest All Failed',
        'Could not execute all harvests. Please try again.'
      );
    } finally {
      setHarvestingAll(false);
      setShowConfirmDialog(false);
    }
  };

  const openConfirmDialog = (action: 'single' | 'all', symbol?: string) => {
    setConfirmAction(action);
    setSelectedSymbol(symbol || null);
    setShowConfirmDialog(true);
  };

  const executeConfirmedAction = () => {
    if (confirmAction === 'all') {
      handleHarvestAll();
    } else if (selectedSymbol) {
      const op = data.find(o => o.symbol === selectedSymbol);
      handleHarvestSingle(selectedSymbol, op?.replacement_suggestion);
      setShowConfirmDialog(false);
    }
  };

  const selectedOpportunity = selectedSymbol ? data.find(o => o.symbol === selectedSymbol) : null;

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="flex items-center justify-between p-4 rounded-lg bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800">
        <div className="flex gap-6">
          <div>
            <p className="text-sm text-muted-foreground">Potential Tax Savings</p>
            <p className="text-2xl font-bold text-green-600">
              {formatCurrency(remainingSavings)}
            </p>
            {harvestedSymbols.size > 0 && (
              <p className="text-xs text-muted-foreground mt-1">
                {harvestedSymbols.size} of {data.length} positions harvested
              </p>
            )}
          </div>
          {totalRealizedSavings > 0 && (
            <div className="pl-6 border-l border-green-200 dark:border-green-700">
              <p className="text-sm text-muted-foreground">Total Realized Savings</p>
              <p className="text-2xl font-bold text-green-600">
                {formatCurrency(totalRealizedSavings)}
              </p>
              <p className="text-xs text-green-600 mt-1 flex items-center gap-1">
                <Check className="h-3 w-3" /> Harvested this session
              </p>
            </div>
          )}
        </div>
        <Button
          variant="outline"
          className="border-green-500 text-green-600 hover:bg-green-50"
          onClick={() => openConfirmDialog('all')}
          disabled={harvestingAll || remainingOpportunities.length === 0}
        >
          {harvestingAll ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Harvesting...
            </>
          ) : remainingOpportunities.length === 0 ? (
            <>
              <Check className="h-4 w-4 mr-2" />
              All Harvested
            </>
          ) : (
            'Harvest All'
          )}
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
            {data.map((op) => {
              const isHarvested = harvestedSymbols.has(op.symbol);
              const isHarvesting = harvestingSymbol === op.symbol;

              return (
                <tr
                  key={op.symbol}
                  className={cn(
                    "border-b last:border-0 hover:bg-muted/50",
                    isHarvested && "opacity-50 bg-green-50 dark:bg-green-900/10"
                  )}
                >
                  <td className="py-3">
                    <div className="flex items-center gap-2">
                      {isHarvested && <Check className="h-4 w-4 text-green-600" />}
                      <div>
                        <p className="font-medium">{op.symbol}</p>
                        {op.name && (
                          <p className="text-xs text-muted-foreground">{op.name}</p>
                        )}
                      </div>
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
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => openConfirmDialog('single', op.symbol)}
                      disabled={isHarvested || isHarvesting || harvestingAll}
                    >
                      {isHarvesting ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : isHarvested ? (
                        'Harvested'
                      ) : (
                        'Harvest'
                      )}
                    </Button>
                  </td>
                </tr>
              );
            })}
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

      {/* Confirmation Dialog */}
      <Dialog open={showConfirmDialog} onOpenChange={setShowConfirmDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <AlertCircle className="h-5 w-5 text-amber-500" />
              Confirm Tax Loss Harvest
            </DialogTitle>
            <DialogDescription>
              {confirmAction === 'all' ? (
                <>
                  You are about to harvest <strong>{remainingOpportunities.length} positions</strong> with
                  a total unrealized loss of <strong className="text-negative">
                    {formatCurrency(remainingOpportunities.reduce((sum, op) => sum + op.unrealized_loss, 0))}
                  </strong>.
                  <br /><br />
                  This will realize the losses and generate estimated tax savings of{' '}
                  <strong className="text-green-600">{formatCurrency(remainingSavings)}</strong>.
                </>
              ) : selectedOpportunity && (
                <>
                  You are about to sell <strong>{selectedOpportunity.quantity} shares of {selectedOpportunity.symbol}</strong> to
                  realize a loss of <strong className="text-negative">{formatCurrency(selectedOpportunity.unrealized_loss)}</strong>.
                  <br /><br />
                  Estimated tax savings: <strong className="text-green-600">{formatCurrency(selectedOpportunity.tax_savings)}</strong>
                  {selectedOpportunity.replacement_suggestion && (
                    <>
                      <br /><br />
                      A replacement position in <strong>{selectedOpportunity.replacement_suggestion}</strong> will be purchased
                      to maintain your sector exposure.
                    </>
                  )}
                </>
              )}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowConfirmDialog(false)}>
              Cancel
            </Button>
            <Button
              onClick={executeConfirmedAction}
              disabled={harvestingAll || harvestingSymbol !== null}
              className="bg-green-600 hover:bg-green-700"
            >
              {(harvestingAll || harvestingSymbol) ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Processing...
                </>
              ) : (
                'Confirm Harvest'
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Harvest Results Summary Dialog */}
      <Dialog open={showResultsDialog} onOpenChange={setShowResultsDialog}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <PartyPopper className="h-5 w-5 text-green-500" />
              Harvest Complete!
            </DialogTitle>
            <DialogDescription asChild>
              <div className="space-y-4 pt-2">
                {harvestResults && (
                  <>
                    {/* Summary Stats */}
                    <div className="grid grid-cols-2 gap-4">
                      <div className="p-3 rounded-lg bg-muted">
                        <p className="text-xs text-muted-foreground">Positions Harvested</p>
                        <p className="text-xl font-bold">{harvestResults.harvested_count}</p>
                      </div>
                      <div className="p-3 rounded-lg bg-green-50 dark:bg-green-900/20">
                        <p className="text-xs text-muted-foreground">Total Tax Savings</p>
                        <p className="text-xl font-bold text-green-600">
                          {formatCurrency(harvestResults.total_tax_savings)}
                        </p>
                      </div>
                    </div>

                    {/* Total Realized Loss */}
                    <div className="p-3 rounded-lg bg-muted">
                      <p className="text-xs text-muted-foreground">Total Realized Loss</p>
                      <p className="text-lg font-semibold text-negative">
                        {formatCurrency(harvestResults.total_realized_loss)}
                      </p>
                      <p className="text-xs text-muted-foreground mt-1">
                        These losses can offset capital gains and reduce your tax liability
                      </p>
                    </div>

                    {/* Harvested Positions List */}
                    <div>
                      <p className="text-sm font-medium mb-2">Harvested Positions</p>
                      <div className="max-h-40 overflow-y-auto space-y-2">
                        {harvestResults.results.map((result) => (
                          <div
                            key={result.lot_id}
                            className="flex items-center justify-between p-2 rounded bg-muted/50 text-sm"
                          >
                            <div className="flex items-center gap-2">
                              <Check className="h-4 w-4 text-green-500" />
                              <span className="font-medium">{result.symbol}</span>
                              <span className="text-muted-foreground">
                                x{result.quantity}
                              </span>
                              {result.replacement_symbol && (
                                <span className="flex items-center gap-1 text-xs text-muted-foreground">
                                  <ArrowRight className="h-3 w-3" />
                                  {result.replacement_symbol}
                                </span>
                              )}
                            </div>
                            <span className="text-green-600 font-medium">
                              +{formatCurrency(result.tax_savings)}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </div>
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button onClick={() => setShowResultsDialog(false)} className="w-full">
              Done
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
