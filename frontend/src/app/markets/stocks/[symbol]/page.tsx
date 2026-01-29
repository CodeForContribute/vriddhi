'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { useUIStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { PriceChart, AddToWatchlistModal } from '@/components/markets';
import {
  ArrowLeft,
  Plus,
  TrendingUp,
  TrendingDown,
  Building2,
  Calendar,
  BarChart3,
  Activity,
} from 'lucide-react';
import { cn } from '@/lib/utils';

interface StockDetail {
  symbol: string;
  name: string;
  isin?: string;
  exchange?: string;
  security_type: string;
  sector?: string;
  industry?: string;
  market_cap_category?: string;
  lot_size: number;
  is_fo_enabled: boolean;
  listing_date?: string;
  last_price?: number;
  change?: number;
  change_percent?: number;
  open?: number;
  high?: number;
  low?: number;
  volume?: number;
  week_52_high?: number;
  week_52_low?: number;
}

export default function StockDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { addNotification } = useUIStore();
  const symbol = params.symbol as string;

  const [stock, setStock] = useState<StockDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [showWatchlistModal, setShowWatchlistModal] = useState(false);

  useEffect(() => {
    if (symbol) {
      fetchStockDetail();
    }
  }, [symbol]);

  const fetchStockDetail = async () => {
    try {
      setLoading(true);
      const response = await api.markets.getStock(symbol);
      setStock(response.data);
    } catch (error) {
      console.error('Failed to fetch stock:', error);
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: `Stock ${symbol} not found`,
      });
    } finally {
      setLoading(false);
    }
  };

  const formatNumber = (num?: number | string) => {
    if (num === undefined || num === null) return '--';
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(Number(num));
  };

  const formatVolume = (vol?: number) => {
    if (!vol) return '--';
    if (vol >= 10000000) return `${(vol / 10000000).toFixed(2)} Cr`;
    if (vol >= 100000) return `${(vol / 100000).toFixed(2)} L`;
    if (vol >= 1000) return `${(vol / 1000).toFixed(2)} K`;
    return vol.toString();
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-48 bg-muted animate-pulse rounded" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-96 bg-muted animate-pulse rounded-lg" />
          <div className="h-96 bg-muted animate-pulse rounded-lg" />
        </div>
      </div>
    );
  }

  if (!stock) {
    return (
      <div className="flex flex-col items-center justify-center py-16">
        <p className="text-lg font-medium">Stock not found</p>
        <p className="text-muted-foreground mb-4">
          The stock {symbol} could not be found.
        </p>
        <Button onClick={() => router.back()}>
          <ArrowLeft className="h-4 w-4 mr-2" />
          Go Back
        </Button>
      </div>
    );
  }

  const isPositive = Number(stock.change || 0) >= 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.back()}
            className="mb-2 -ml-2"
          >
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back
          </Button>
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-lg bg-primary/10 flex items-center justify-center">
              <span className="text-lg font-bold text-primary">
                {stock.symbol.slice(0, 2)}
              </span>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold">{stock.symbol}</h1>
                {stock.exchange && (
                  <span className="text-sm text-muted-foreground bg-muted px-2 py-0.5 rounded">
                    {stock.exchange}
                  </span>
                )}
                {stock.is_fo_enabled && (
                  <span className="text-xs bg-blue-500/10 text-blue-500 px-2 py-0.5 rounded">
                    F&O
                  </span>
                )}
              </div>
              <p className="text-muted-foreground">{stock.name}</p>
            </div>
          </div>
        </div>
        <Button onClick={() => setShowWatchlistModal(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Add to Watchlist
        </Button>
      </div>

      {/* Price Summary */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-4xl font-bold">
                {formatNumber(stock.last_price)}
              </p>
              <div
                className={cn(
                  'flex items-center gap-2 mt-1 text-lg',
                  isPositive ? 'text-green-600' : 'text-red-600'
                )}
              >
                {isPositive ? (
                  <TrendingUp className="h-5 w-5" />
                ) : (
                  <TrendingDown className="h-5 w-5" />
                )}
                <span>
                  {isPositive ? '+' : ''}
                  {formatNumber(stock.change)} (
                  {stock.change_percent ? Number(stock.change_percent).toFixed(2) : '0.00'}%)
                </span>
              </div>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
              <div>
                <p className="text-sm text-muted-foreground">Open</p>
                <p className="font-medium">{formatNumber(stock.open)}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">High</p>
                <p className="font-medium">{formatNumber(stock.high)}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Low</p>
                <p className="font-medium">{formatNumber(stock.low)}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Volume</p>
                <p className="font-medium">{formatVolume(stock.volume)}</p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chart */}
        <div className="lg:col-span-2">
          <PriceChart symbol={stock.symbol} name={stock.name} type="stock" />
        </div>

        {/* Details */}
        <div className="space-y-6">
          {/* 52-Week Range */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">52 Week Range</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span>{formatNumber(stock.week_52_low)}</span>
                  <span>{formatNumber(stock.week_52_high)}</span>
                </div>
                <div className="relative h-2 bg-muted rounded-full overflow-hidden">
                  <div
                    className="absolute h-full bg-primary rounded-full"
                    style={{
                      left: stock.week_52_low && stock.week_52_high && stock.last_price
                        ? `${((Number(stock.last_price) - Number(stock.week_52_low)) / (Number(stock.week_52_high) - Number(stock.week_52_low))) * 100}%`
                        : '50%',
                      width: '4px',
                      transform: 'translateX(-50%)',
                    }}
                  />
                </div>
                <p className="text-center text-sm text-muted-foreground">
                  Current: {formatNumber(stock.last_price)}
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Company Info */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Company Info</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {stock.sector && (
                <div className="flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Sector</p>
                    <p className="text-sm">{stock.sector}</p>
                  </div>
                </div>
              )}
              {stock.industry && (
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Industry</p>
                    <p className="text-sm">{stock.industry}</p>
                  </div>
                </div>
              )}
              {stock.market_cap_category && (
                <div className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Market Cap</p>
                    <p className="text-sm capitalize">{stock.market_cap_category}</p>
                  </div>
                </div>
              )}
              {stock.listing_date && (
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Listed On</p>
                    <p className="text-sm">
                      {new Date(stock.listing_date).toLocaleDateString('en-IN', {
                        year: 'numeric',
                        month: 'short',
                        day: 'numeric',
                      })}
                    </p>
                  </div>
                </div>
              )}
              {stock.isin && (
                <div>
                  <p className="text-xs text-muted-foreground">ISIN</p>
                  <p className="text-sm font-mono">{stock.isin}</p>
                </div>
              )}
              <div>
                <p className="text-xs text-muted-foreground">Lot Size</p>
                <p className="text-sm">{stock.lot_size}</p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Watchlist Modal */}
      <AddToWatchlistModal
        isOpen={showWatchlistModal}
        onClose={() => setShowWatchlistModal(false)}
        symbol={stock.symbol}
        itemType="stock"
      />
    </div>
  );
}
