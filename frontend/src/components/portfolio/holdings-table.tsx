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

// Mock data for demo
const mockHoldings: Holding[] = [
  {
    id: '1',
    symbol: 'RELIANCE',
    name: 'Reliance Industries Ltd',
    quantity: 50,
    average_price: 2400,
    current_price: 2875,
    invested_value: 120000,
    current_value: 143750,
    unrealized_pnl: 23750,
    unrealized_pnl_percent: 19.79,
    weight: 0.056,
    day_change: 1250,
    day_change_percent: 0.88,
    is_ltcg_eligible: true,
    holding_days: 456,
  },
  {
    id: '2',
    symbol: 'TCS',
    name: 'Tata Consultancy Services Ltd',
    quantity: 30,
    average_price: 3200,
    current_price: 3950,
    invested_value: 96000,
    current_value: 118500,
    unrealized_pnl: 22500,
    unrealized_pnl_percent: 23.44,
    weight: 0.047,
    day_change: -890,
    day_change_percent: -0.75,
    is_ltcg_eligible: true,
    holding_days: 380,
  },
  {
    id: '3',
    symbol: 'HDFCBANK',
    name: 'HDFC Bank Ltd',
    quantity: 100,
    average_price: 1580,
    current_price: 1720,
    invested_value: 158000,
    current_value: 172000,
    unrealized_pnl: 14000,
    unrealized_pnl_percent: 8.86,
    weight: 0.068,
    day_change: 2100,
    day_change_percent: 1.24,
    is_ltcg_eligible: true,
    holding_days: 520,
  },
  {
    id: '4',
    symbol: 'INFY',
    name: 'Infosys Ltd',
    quantity: 80,
    average_price: 1450,
    current_price: 1620,
    invested_value: 116000,
    current_value: 129600,
    unrealized_pnl: 13600,
    unrealized_pnl_percent: 11.72,
    weight: 0.051,
    day_change: 640,
    day_change_percent: 0.50,
    is_ltcg_eligible: false,
    holding_days: 180,
  },
  {
    id: '5',
    symbol: 'ICICIBANK',
    name: 'ICICI Bank Ltd',
    quantity: 120,
    average_price: 920,
    current_price: 1085,
    invested_value: 110400,
    current_value: 130200,
    unrealized_pnl: 19800,
    unrealized_pnl_percent: 17.93,
    weight: 0.051,
    day_change: -360,
    day_change_percent: -0.28,
    is_ltcg_eligible: true,
    holding_days: 400,
  },
];

type SortKey = keyof Holding;
type SortOrder = 'asc' | 'desc';

export function HoldingsTable({ holdings, isLoading }: HoldingsTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>('current_value');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

  const data = holdings.length > 0 ? holdings : mockHoldings;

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

  return (
    <div className="overflow-x-auto">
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
  );
}
