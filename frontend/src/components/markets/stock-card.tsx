'use client';

import { TrendingUp, TrendingDown, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface StockQuote {
  symbol: string;
  name: string;
  exchange?: string;
  last_price: number;
  change: number;
  change_percent: number;
  volume?: number;
  sector?: string;
  industry?: string;
}

interface StockCardProps {
  stock: StockQuote;
  onClick?: () => void;
  onAddToWatchlist?: () => void;
  compact?: boolean;
}

export function StockCard({
  stock,
  onClick,
  onAddToWatchlist,
  compact = false,
}: StockCardProps) {
  const isPositive = Number(stock.change) >= 0;

  const formatNumber = (num: number) => {
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(num);
  };

  const formatVolume = (vol?: number) => {
    if (!vol) return '--';
    if (vol >= 10000000) return `${(vol / 10000000).toFixed(2)} Cr`;
    if (vol >= 100000) return `${(vol / 100000).toFixed(2)} L`;
    if (vol >= 1000) return `${(vol / 1000).toFixed(2)} K`;
    return vol.toString();
  };

  if (compact) {
    return (
      <div
        className={cn(
          'flex items-center justify-between p-2 rounded-lg hover:bg-muted cursor-pointer transition-colors',
          onClick && 'cursor-pointer'
        )}
        onClick={onClick}
      >
        <div className="flex items-center gap-3">
          <div>
            <p className="font-medium">{stock.symbol}</p>
            <p className="text-xs text-muted-foreground truncate max-w-[150px]">
              {stock.name}
            </p>
          </div>
        </div>
        <div className="text-right">
          <p className="font-medium">{formatNumber(Number(stock.last_price))}</p>
          <p
            className={cn(
              'text-xs',
              isPositive ? 'text-green-600' : 'text-red-600'
            )}
          >
            {isPositive ? '+' : ''}
            {Number(stock.change_percent).toFixed(2)}%
          </p>
        </div>
      </div>
    );
  }

  return (
    <div
      className={cn(
        'flex items-center justify-between p-4 rounded-lg border hover:bg-muted/50 transition-colors',
        onClick && 'cursor-pointer'
      )}
      onClick={onClick}
    >
      <div className="flex items-center gap-4">
        <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center">
          <span className="text-xs font-bold text-primary">
            {stock.symbol.slice(0, 2)}
          </span>
        </div>
        <div>
          <div className="flex items-center gap-2">
            <p className="font-medium">{stock.symbol}</p>
            {stock.exchange && (
              <span className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">
                {stock.exchange}
              </span>
            )}
          </div>
          <p className="text-sm text-muted-foreground truncate max-w-[200px]">
            {stock.name}
          </p>
          {stock.sector && (
            <p className="text-xs text-muted-foreground">{stock.sector}</p>
          )}
        </div>
      </div>

      <div className="flex items-center gap-4">
        {stock.volume && (
          <div className="text-right hidden md:block">
            <p className="text-xs text-muted-foreground">Volume</p>
            <p className="text-sm">{formatVolume(stock.volume)}</p>
          </div>
        )}

        <div className="text-right">
          <p className="text-lg font-semibold">{formatNumber(Number(stock.last_price))}</p>
          <div
            className={cn(
              'flex items-center gap-1 text-sm',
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
              {formatNumber(Number(stock.change))} ({Number(stock.change_percent).toFixed(2)}%)
            </span>
          </div>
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
