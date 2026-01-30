'use client';

import { useState } from 'react';
import { ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn, formatCurrency, formatPercent, getValueColor } from '@/lib/utils';

interface Holding {
  id: string;
  symbol: string;
  name?: string;
  quantity: number;
  average_price: number;
  current_price: number;
  invested_value: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_percent: number;
  weight: number;
  day_change: number;
  day_change_percent: number;
  is_ltcg_eligible: boolean;
  holding_days: number;
}

interface HoldingsTableProps {
  holdings: Holding[];
  isLoading?: boolean;
}


type SortKey = keyof Holding;
type SortOrder = 'asc' | 'desc';

export function HoldingsTable({ holdings, isLoading }: HoldingsTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>('current_value');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

  const data = holdings;

  const handleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortKey(key);
      setSortOrder('desc');
    }
  };

  const sortedData = [...data].sort((a, b) => {
    const aVal = a[sortKey];
    const bVal = b[sortKey];
    const modifier = sortOrder === 'asc' ? 1 : -1;
    
    if (typeof aVal === 'number' && typeof bVal === 'number') {
      return (aVal - bVal) * modifier;
    }
    return String(aVal).localeCompare(String(bVal)) * modifier;
  });

  const SortHeader = ({ label, sortKeyName }: { label: string; sortKeyName: SortKey }) => (
    <Button
      variant="ghost"
      size="sm"
      className="-ml-3 h-8 font-medium"
      onClick={() => handleSort(sortKeyName)}
    >
      {label}
      {sortKey === sortKeyName ? (
        sortOrder === 'asc' ? (
          <ArrowUp className="ml-1 h-3 w-3" />
        ) : (
          <ArrowDown className="ml-1 h-3 w-3" />
        )
      ) : (
        <ArrowUpDown className="ml-1 h-3 w-3 opacity-50" />
      )}
    </Button>
  );

  if (isLoading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="h-12 skeleton" />
        ))}
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-base sm:text-lg font-medium text-muted-foreground">No holdings</p>
        <p className="text-xs sm:text-sm text-muted-foreground mt-1">
          Add holdings manually or import from your broker
        </p>
      </div>
    );
  }

  // Mobile card view
  const MobileHoldingCard = ({ holding }: { holding: Holding }) => (
    <div className="border rounded-lg p-3 space-y-2">
      <div className="flex items-start justify-between">
        <div>
          <p className="font-medium">{holding.symbol}</p>
          {holding.name && (
            <p className="text-xs text-muted-foreground truncate max-w-[150px]">
              {holding.name}
            </p>
          )}
        </div>
        <span
          className={cn(
            'inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium',
            holding.is_ltcg_eligible
              ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
              : 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400'
          )}
        >
          {holding.is_ltcg_eligible ? 'LTCG' : 'STCG'}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-xs">
        <div>
          <span className="text-muted-foreground">Qty: </span>
          <span className="tabular-nums">{holding.quantity}</span>
        </div>
        <div className="text-right">
          <span className="text-muted-foreground">Avg: </span>
          <span className="tabular-nums">{formatCurrency(holding.average_price)}</span>
        </div>
        <div>
          <span className="text-muted-foreground">LTP: </span>
          <span className="tabular-nums">{formatCurrency(holding.current_price)}</span>
        </div>
        <div className="text-right">
          <span className="text-muted-foreground">Value: </span>
          <span className="tabular-nums font-medium">{formatCurrency(holding.current_value)}</span>
        </div>
      </div>
      <div className="flex justify-between items-center pt-2 border-t">
        <div className={cn('tabular-nums', getValueColor(holding.unrealized_pnl))}>
          <span className="text-xs">P&L: </span>
          {holding.unrealized_pnl >= 0 ? '+' : ''}
          {formatCurrency(holding.unrealized_pnl)}
          <span className="text-[10px] ml-1">
            ({formatPercent(holding.unrealized_pnl_percent, { showSign: true })})
          </span>
        </div>
        <div className="text-xs text-muted-foreground tabular-nums">
          {formatPercent(holding.weight * 100)} weight
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile card view */}
      <div className="space-y-3 md:hidden">
        {sortedData.map((holding) => (
          <MobileHoldingCard key={holding.id} holding={holding} />
        ))}
      </div>

      {/* Desktop table view */}
      <div className="hidden md:block overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b text-left">
              <th className="pb-3 pr-4">
                <SortHeader label="Symbol" sortKeyName="symbol" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="Qty" sortKeyName="quantity" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="Avg Price" sortKeyName="average_price" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="LTP" sortKeyName="current_price" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="Current Value" sortKeyName="current_value" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="P&L" sortKeyName="unrealized_pnl" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="Day Change" sortKeyName="day_change" />
              </th>
              <th className="pb-3 px-4 text-right">
                <SortHeader label="Weight" sortKeyName="weight" />
              </th>
              <th className="pb-3 pl-4 text-center">Tax Status</th>
            </tr>
          </thead>
          <tbody>
            {sortedData.map((holding) => (
              <tr
                key={holding.id}
                className="border-b last:border-0 hover:bg-muted/50 transition-colors"
              >
                <td className="py-3 pr-4">
                  <div>
                    <p className="font-medium">{holding.symbol}</p>
                    {holding.name && (
                      <p className="text-xs text-muted-foreground truncate max-w-[200px]">
                        {holding.name}
                      </p>
                    )}
                  </div>
                </td>
                <td className="py-3 px-4 text-right tabular-nums">
                  {holding.quantity}
                </td>
                <td className="py-3 px-4 text-right tabular-nums">
                  {formatCurrency(holding.average_price)}
                </td>
                <td className="py-3 px-4 text-right tabular-nums">
                  {formatCurrency(holding.current_price)}
                </td>
                <td className="py-3 px-4 text-right tabular-nums font-medium">
                  {formatCurrency(holding.current_value)}
                </td>
                <td className={cn('py-3 px-4 text-right tabular-nums', getValueColor(holding.unrealized_pnl))}>
                  <div>
                    {holding.unrealized_pnl >= 0 ? '+' : ''}
                    {formatCurrency(holding.unrealized_pnl)}
                  </div>
                  <div className="text-xs">
                    ({formatPercent(holding.unrealized_pnl_percent, { showSign: true })})
                  </div>
                </td>
                <td className={cn('py-3 px-4 text-right tabular-nums', getValueColor(holding.day_change))}>
                  <div>
                    {holding.day_change >= 0 ? '+' : ''}
                    {formatCurrency(holding.day_change)}
                  </div>
                  <div className="text-xs">
                    ({formatPercent(holding.day_change_percent, { showSign: true })})
                  </div>
                </td>
                <td className="py-3 px-4 text-right tabular-nums">
                  {formatPercent(holding.weight * 100)}
                </td>
                <td className="py-3 pl-4 text-center">
                  <span
                    className={cn(
                      'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium',
                      holding.is_ltcg_eligible
                        ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                        : 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400'
                    )}
                  >
                    {holding.is_ltcg_eligible ? 'LTCG' : 'STCG'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
