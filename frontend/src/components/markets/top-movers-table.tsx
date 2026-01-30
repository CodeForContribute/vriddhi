'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '@/lib/utils';

interface TopMover {
  symbol: string;
  name: string;
  last_price: number;
  change: number;
  change_percent: number;
  volume?: number;
}

export function TopMoversTable() {
  const router = useRouter();
  const [moverType, setMoverType] = useState<'gainers' | 'losers'>('gainers');
  const [movers, setMovers] = useState<TopMover[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchMovers();
  }, [moverType]);

  const fetchMovers = async () => {
    try {
      setLoading(true);
      const response = await api.markets.getTopMovers(moverType, undefined, 10);
      setMovers(response.data);
    } catch (error) {
      console.error('Failed to fetch top movers:', error);
    } finally {
      setLoading(false);
    }
  };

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
    return vol.toString();
  };

  return (
    <Card data-tour="top-movers">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
        <CardTitle>Top Movers</CardTitle>
        <div className="flex items-center gap-1 bg-muted rounded-lg p-1">
          <Button
            variant={moverType === 'gainers' ? 'default' : 'ghost'}
            size="sm"
            onClick={() => setMoverType('gainers')}
            className="h-7"
          >
            <TrendingUp className="h-3 w-3 mr-1" />
            Gainers
          </Button>
          <Button
            variant={moverType === 'losers' ? 'default' : 'ghost'}
            size="sm"
            onClick={() => setMoverType('losers')}
            className="h-7"
          >
            <TrendingDown className="h-3 w-3 mr-1" />
            Losers
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <div key={i} className="h-10 bg-muted animate-pulse rounded" />
            ))}
          </div>
        ) : (
          <div className="space-y-1">
            {movers.map((mover, index) => (
              <div
                key={mover.symbol}
                className="flex items-center justify-between p-2 rounded hover:bg-muted cursor-pointer transition-colors"
                onClick={() => router.push(`/markets/stocks/${mover.symbol}`)}
              >
                <div className="flex items-center gap-3">
                  <span className="text-xs text-muted-foreground w-4">
                    {index + 1}
                  </span>
                  <div>
                    <p className="font-medium text-sm">{mover.symbol}</p>
                    <p className="text-xs text-muted-foreground truncate max-w-[100px]">
                      {mover.name}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  <span className="text-xs text-muted-foreground hidden md:block">
                    Vol: {formatVolume(mover.volume)}
                  </span>
                  <div className="text-right">
                    <p className="text-sm font-medium">
                      {formatNumber(Number(mover.last_price))}
                    </p>
                    <p
                      className={cn(
                        'text-xs flex items-center gap-0.5',
                        moverType === 'gainers'
                          ? 'text-green-600'
                          : 'text-red-600'
                      )}
                    >
                      {moverType === 'gainers' ? (
                        <TrendingUp className="h-3 w-3" />
                      ) : (
                        <TrendingDown className="h-3 w-3" />
                      )}
                      {moverType === 'gainers' ? '+' : ''}
                      {Number(mover.change_percent).toFixed(2)}%
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
