'use client';

import { Card, CardContent } from '@/components/ui/card';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '@/lib/utils';

interface IndexQuote {
  symbol: string;
  name: string;
  last_price: number;
  change: number;
  change_percent: number;
  open?: number;
  high?: number;
  low?: number;
  prev_close?: number;
  timestamp?: string;
}

interface IndexCardProps {
  index: IndexQuote;
  onClick?: () => void;
}

export function IndexCard({ index, onClick }: IndexCardProps) {
  const isPositive = Number(index.change) >= 0;

  const formatNumber = (num: number) => {
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(num);
  };

  return (
    <Card
      className={cn(
        'cursor-pointer transition-all hover:shadow-md',
        isPositive ? 'border-green-500/20' : 'border-red-500/20'
      )}
      onClick={onClick}
    >
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-sm text-muted-foreground">{index.symbol}</p>
            <p className="text-2xl font-bold mt-1">
              {formatNumber(Number(index.last_price))}
            </p>
          </div>
          <div
            className={cn(
              'flex items-center gap-1 px-2 py-1 rounded-md text-sm font-medium',
              isPositive
                ? 'bg-green-500/10 text-green-600'
                : 'bg-red-500/10 text-red-600'
            )}
          >
            {isPositive ? (
              <TrendingUp className="h-4 w-4" />
            ) : (
              <TrendingDown className="h-4 w-4" />
            )}
            <span>
              {isPositive ? '+' : ''}
              {Number(index.change_percent).toFixed(2)}%
            </span>
          </div>
        </div>
        <div className="mt-2 flex items-center gap-2 text-sm">
          <span className={isPositive ? 'text-green-600' : 'text-red-600'}>
            {isPositive ? '+' : ''}
            {formatNumber(Number(index.change))}
          </span>
          {index.prev_close && (
            <span className="text-muted-foreground">
              from {formatNumber(Number(index.prev_close))}
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
