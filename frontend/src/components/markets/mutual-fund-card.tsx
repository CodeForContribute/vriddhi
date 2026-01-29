'use client';

import { TrendingUp, TrendingDown, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface MutualFundResult {
  scheme_code: string;
  symbol: string;
  name: string;
  fund_house?: string;
  category?: string;
  nav?: number;
  nav_change?: number;
  nav_change_percent?: number;
  returns_1y?: number;
}

interface MutualFundCardProps {
  fund: MutualFundResult;
  onClick?: () => void;
  onAddToWatchlist?: () => void;
}

export function MutualFundCard({
  fund,
  onClick,
  onAddToWatchlist,
}: MutualFundCardProps) {
  const isPositive = Number(fund.nav_change_percent || 0) >= 0;

  const formatNumber = (num?: number | string) => {
    if (num === undefined || num === null) return '--';
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(Number(num));
  };

  return (
    <div
      className={cn(
        'flex items-center justify-between p-4 rounded-lg border hover:bg-muted/50 transition-colors',
        onClick && 'cursor-pointer'
      )}
      onClick={onClick}
    >
      <div className="flex items-center gap-4">
        <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center">
          <span className="text-xs font-bold text-blue-500">MF</span>
        </div>
        <div>
          <p className="font-medium truncate max-w-[300px]">{fund.name}</p>
          <div className="flex items-center gap-2 mt-1">
            {fund.fund_house && (
              <span className="text-xs text-muted-foreground">
                {fund.fund_house}
              </span>
            )}
            {fund.category && (
              <span className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">
                {fund.category}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-6">
        {fund.returns_1y !== undefined && (
          <div className="text-right hidden md:block">
            <p className="text-xs text-muted-foreground">1Y Returns</p>
            <p
              className={cn(
                'text-sm font-medium',
                Number(fund.returns_1y) >= 0 ? 'text-green-600' : 'text-red-600'
              )}
            >
              {Number(fund.returns_1y) >= 0 ? '+' : ''}
              {Number(fund.returns_1y).toFixed(2)}%
            </p>
          </div>
        )}

        <div className="text-right">
          <p className="text-xs text-muted-foreground">NAV</p>
          <p className="text-lg font-semibold">{formatNumber(fund.nav)}</p>
          {fund.nav_change_percent !== undefined && (
            <div
              className={cn(
                'flex items-center gap-1 text-xs justify-end',
                isPositive ? 'text-green-600' : 'text-red-600'
              )}
            >
              {isPositive ? (
                <TrendingUp className="h-3 w-3" />
              ) : (
                <TrendingDown className="h-3 w-3" />
              )}
              <span>
                {isPositive ? '+' : ''}
                {Number(fund.nav_change_percent).toFixed(2)}%
              </span>
            </div>
          )}
        </div>

        {onAddToWatchlist && (
          <Button
            variant="ghost"
            size="icon"
            onClick={(e) => {
              e.stopPropagation();
              onAddToWatchlist();
            }}
          >
            <Plus className="h-4 w-4" />
          </Button>
        )}
      </div>
    </div>
  );
}
