'use client';

import { useState, useEffect, useMemo } from 'react';
import { api } from '@/lib/api';
import { useMarketsStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '@/lib/utils';

interface HistoricalPrice {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  adj_close?: number;
  volume: number;
}

interface PriceChartProps {
  symbol: string;
  name?: string;
  type?: 'stock' | 'mutual_fund';
}

const TIMEFRAMES = [
  { value: '1W', label: '1W' },
  { value: '1M', label: '1M' },
  { value: '3M', label: '3M' },
  { value: '6M', label: '6M' },
  { value: '1Y', label: '1Y' },
  { value: '5Y', label: '5Y' },
];

export function PriceChart({ symbol, name, type = 'stock' }: PriceChartProps) {
  const { chartTimeframe, setChartTimeframe } = useMarketsStore();
  const [data, setData] = useState<HistoricalPrice[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, [symbol, chartTimeframe]);

  const fetchData = async () => {
    try {
      setLoading(true);
      let response;
      if (type === 'mutual_fund') {
        response = await api.markets.getMutualFundHistorical(symbol, { period: chartTimeframe });
        // Transform NAV data to match price structure
        setData(
          response.data.map((d: any) => ({
            date: d.date,
            close: d.nav,
            open: d.nav,
            high: d.nav,
            low: d.nav,
            volume: 0,
          }))
        );
      } else {
        response = await api.markets.getStockHistorical(symbol, { period: chartTimeframe });
        setData(response.data);
      }
    } catch (error) {
      console.error('Failed to fetch historical data:', error);
    } finally {
      setLoading(false);
    }
  };

  const chartData = useMemo(() => {
    if (data.length === 0) return { points: [], stats: null };

    const startPrice = data[0]?.close || 0;
    const endPrice = data[data.length - 1]?.close || 0;
    const change = endPrice - startPrice;
    const changePercent = startPrice > 0 ? (change / startPrice) * 100 : 0;
    const high = Math.max(...data.map((d) => d.high || d.close));
    const low = Math.min(...data.map((d) => d.low || d.close));

    // Create normalized points for SVG path
    const maxPrice = Math.max(...data.map((d) => d.close));
    const minPrice = Math.min(...data.map((d) => d.close));
    const priceRange = maxPrice - minPrice || 1;

    const points = data.map((d, i) => ({
      x: (i / (data.length - 1)) * 100,
      y: 100 - ((d.close - minPrice) / priceRange) * 100,
      date: d.date,
      price: d.close,
    }));

    return {
      points,
      stats: {
        startPrice,
        endPrice,
        change,
        changePercent,
        high,
        low,
      },
    };
  }, [data]);

  const pathD = useMemo(() => {
    if (chartData.points.length < 2) return '';
    return chartData.points
      .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`)
      .join(' ');
  }, [chartData.points]);

  const areaD = useMemo(() => {
    if (chartData.points.length < 2) return '';
    const linePath = chartData.points
      .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`)
      .join(' ');
    return `${linePath} L 100 100 L 0 100 Z`;
  }, [chartData.points]);

  const isPositive = (chartData.stats?.change || 0) >= 0;

  const formatNumber = (num: number) => {
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(num);
  };

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <div>
          <CardTitle className="text-base">{symbol}</CardTitle>
          {name && (
            <p className="text-sm text-muted-foreground truncate max-w-[200px]">
              {name}
            </p>
          )}
        </div>
        <div className="flex gap-1 bg-muted rounded-lg p-1">
          {TIMEFRAMES.map((tf) => (
            <Button
              key={tf.value}
              variant={chartTimeframe === tf.value ? 'default' : 'ghost'}
              size="sm"
              onClick={() => setChartTimeframe(tf.value as any)}
              className="h-6 px-2 text-xs"
            >
              {tf.label}
            </Button>
          ))}
        </div>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="h-48 bg-muted animate-pulse rounded" />
        ) : data.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-muted-foreground">
            No historical data available
          </div>
        ) : (
          <>
            {/* Stats row */}
            <div className="flex items-center gap-4 mb-4">
              <div>
                <p className="text-2xl font-bold">
                  {formatNumber(chartData.stats?.endPrice || 0)}
                </p>
                <div
                  className={cn(
                    'flex items-center gap-1 text-sm',
                    isPositive ? 'text-green-600' : 'text-red-600'
                  )}
                >
                  {isPositive ? (
                    <TrendingUp className="h-4 w-4" />
                  ) : (
                    <TrendingDown className="h-4 w-4" />
                  )}
                  <span>
                    {isPositive ? '+' : ''}
                    {formatNumber(chartData.stats?.change || 0)} (
                    {chartData.stats?.changePercent.toFixed(2)}%)
                  </span>
                </div>
              </div>
              <div className="flex gap-6 ml-auto text-sm">
                <div>
                  <p className="text-muted-foreground">High</p>
                  <p className="font-medium">{formatNumber(chartData.stats?.high || 0)}</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Low</p>
                  <p className="font-medium">{formatNumber(chartData.stats?.low || 0)}</p>
                </div>
              </div>
            </div>

            {/* Chart */}
            <div className="relative h-48">
              <svg
                viewBox="0 0 100 100"
                preserveAspectRatio="none"
                className="w-full h-full"
              >
                {/* Gradient fill */}
                <defs>
                  <linearGradient id={`gradient-${symbol}`} x1="0" y1="0" x2="0" y2="1">
                    <stop
                      offset="0%"
                      stopColor={isPositive ? 'rgb(34, 197, 94)' : 'rgb(239, 68, 68)'}
                      stopOpacity="0.3"
                    />
                    <stop
                      offset="100%"
                      stopColor={isPositive ? 'rgb(34, 197, 94)' : 'rgb(239, 68, 68)'}
                      stopOpacity="0"
                    />
                  </linearGradient>
                </defs>

                {/* Area fill */}
                <path
                  d={areaD}
                  fill={`url(#gradient-${symbol})`}
                />

                {/* Line */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={isPositive ? 'rgb(34, 197, 94)' : 'rgb(239, 68, 68)'}
                  strokeWidth="0.5"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>

              {/* X-axis labels */}
              <div className="absolute bottom-0 left-0 right-0 flex justify-between text-xs text-muted-foreground">
                {data.length > 0 && (
                  <>
                    <span>
                      {new Date(data[0].date).toLocaleDateString('en-IN', {
                        month: 'short',
                        day: 'numeric',
                      })}
                    </span>
                    <span>
                      {new Date(data[data.length - 1].date).toLocaleDateString(
                        'en-IN',
                        { month: 'short', day: 'numeric' }
                      )}
                    </span>
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
