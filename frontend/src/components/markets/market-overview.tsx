'use client';

import { useState, useEffect } from 'react';
import { api } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { IndexCard } from './index-card';
import { Clock, TrendingUp, TrendingDown } from 'lucide-react';
import { getMarketStatus as getLocalMarketStatus, getISTTimeString } from '@/lib/market-status';

interface MarketStatus {
  market: string;
  status: 'open' | 'closed' | 'pre_open' | 'post_close';
  timestamp: string;
  message?: string;
}

interface IndexQuote {
  symbol: string;
  name: string;
  last_price: number;
  change: number;
  change_percent: number;
  prev_close?: number;
  timestamp?: string;
}

export function MarketOverview() {
  const [status, setStatus] = useState<MarketStatus | null>(null);
  const [indices, setIndices] = useState<IndexQuote[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
    // Refresh every minute
    const interval = setInterval(fetchData, 60000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      const [statusRes, indicesRes] = await Promise.all([
        api.markets.getStatus(),
        api.markets.getIndices(),
      ]);
      setStatus(statusRes.data);
      setIndices(indicesRes.data);
    } catch (error) {
      console.error('Failed to fetch market data:', error);
      // Use local market status as fallback
      const localStatus = getLocalMarketStatus();
      setStatus({
        market: 'NSE',
        status: localStatus.status === 'pre-market' ? 'pre_open' :
                localStatus.status === 'post-market' ? 'post_close' :
                localStatus.isOpen ? 'open' : 'closed',
        timestamp: new Date().toISOString(),
        message: localStatus.message,
      });
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status?: string) => {
    switch (status) {
      case 'open':
        return 'bg-green-500';
      case 'pre_open':
        return 'bg-yellow-500';
      case 'closed':
      case 'post_close':
        return 'bg-red-500';
      default:
        return 'bg-gray-500';
    }
  };

  const getStatusLabel = (status?: string) => {
    switch (status) {
      case 'open':
        return 'Market Open';
      case 'pre_open':
        return 'Pre-Open';
      case 'closed':
        return 'Market Closed';
      case 'post_close':
        return 'Post Close';
      default:
        return 'Unknown';
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-10 bg-muted animate-pulse rounded" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 bg-muted animate-pulse rounded-lg" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Market Status Banner */}
      <Card className="bg-muted/50">
        <CardContent className="py-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className={`h-3 w-3 rounded-full ${getStatusColor(status?.status)} animate-pulse`} />
              <span className="font-medium">{getStatusLabel(status?.status)}</span>
              {status?.message && (
                <span className="text-sm text-muted-foreground">
                  {status.message}
                </span>
              )}
            </div>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Clock className="h-4 w-4" />
              <span>
                {status?.timestamp
                  ? new Date(status.timestamp).toLocaleTimeString('en-IN', {
                      hour: '2-digit',
                      minute: '2-digit',
                      timeZone: 'Asia/Kolkata',
                    })
                  : '--:--'}
              </span>
              <span>IST</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Index Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {indices.map((index) => (
          <IndexCard key={index.symbol} index={index} />
        ))}
      </div>
    </div>
  );
}
