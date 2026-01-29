'use client';

import { useState, useEffect } from 'react';
import { api } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { TrendingUp, TrendingDown } from 'lucide-react';
import { cn } from '@/lib/utils';

interface FIIDIIActivity {
  date: string;
  fii_buy_value: number;
  fii_sell_value: number;
  fii_net_value: number;
  dii_buy_value: number;
  dii_sell_value: number;
  dii_net_value: number;
}

export function FIIDIIPanel() {
  const [data, setData] = useState<FIIDIIActivity[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const response = await api.markets.getFIIDII(7);
      setData(response.data);
    } catch (error) {
      console.error('Failed to fetch FII/DII data:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatCrores = (num: number | string) => {
    const crores = Number(num) / 100; // Assuming data is in crores
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 0,
    }).format(crores);
  };

  const latestData = data[0];

  // Calculate totals for the week
  const weekTotals = data.reduce(
    (acc, day) => ({
      fii_net_value: acc.fii_net_value + Number(day.fii_net_value),
      dii_net_value: acc.dii_net_value + Number(day.dii_net_value),
    }),
    { fii_net_value: 0, dii_net_value: 0 }
  );

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">FII/DII Activity</CardTitle>
      </CardHeader>
      <CardContent>
        {loading ? (
          <div className="space-y-3">
            <div className="h-20 bg-muted animate-pulse rounded" />
            <div className="h-20 bg-muted animate-pulse rounded" />
          </div>
        ) : (
          <div className="space-y-4">
            {/* Today's Data */}
            {latestData && (
              <div>
                <p className="text-xs text-muted-foreground mb-2">
                  Today ({new Date(latestData.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })})
                </p>
                <div className="grid grid-cols-2 gap-3">
                  {/* FII */}
                  <div className="p-3 rounded-lg bg-muted/50">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-medium">FII</span>
                      {Number(latestData.fii_net_value) >= 0 ? (
                        <TrendingUp className="h-4 w-4 text-green-600" />
                      ) : (
                        <TrendingDown className="h-4 w-4 text-red-600" />
                      )}
                    </div>
                    <p
                      className={cn(
                        'text-lg font-bold',
                        Number(latestData.fii_net_value) >= 0 ? 'text-green-600' : 'text-red-600'
                      )}
                    >
                      {Number(latestData.fii_net_value) >= 0 ? '+' : ''}
                      {formatCrores(latestData.fii_net_value)} Cr
                    </p>
                    <div className="text-xs text-muted-foreground mt-1">
                      Buy: {formatCrores(latestData.fii_buy_value)} |{' '}
                      Sell: {formatCrores(latestData.fii_sell_value)}
                    </div>
                  </div>

                  {/* DII */}
                  <div className="p-3 rounded-lg bg-muted/50">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-medium">DII</span>
                      {Number(latestData.dii_net_value) >= 0 ? (
                        <TrendingUp className="h-4 w-4 text-green-600" />
                      ) : (
                        <TrendingDown className="h-4 w-4 text-red-600" />
                      )}
                    </div>
                    <p
                      className={cn(
                        'text-lg font-bold',
                        Number(latestData.dii_net_value) >= 0 ? 'text-green-600' : 'text-red-600'
                      )}
                    >
                      {Number(latestData.dii_net_value) >= 0 ? '+' : ''}
                      {formatCrores(latestData.dii_net_value)} Cr
                    </p>
                    <div className="text-xs text-muted-foreground mt-1">
                      Buy: {formatCrores(latestData.dii_buy_value)} |{' '}
                      Sell: {formatCrores(latestData.dii_sell_value)}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Week Summary */}
            <div>
              <p className="text-xs text-muted-foreground mb-2">Last 7 Days</p>
              <div className="grid grid-cols-2 gap-3">
                <div className="flex items-center justify-between p-2 rounded bg-muted/30">
                  <span className="text-sm">FII Net</span>
                  <span
                    className={cn(
                      'text-sm font-medium',
                      weekTotals.fii_net_value >= 0 ? 'text-green-600' : 'text-red-600'
                    )}
                  >
                    {weekTotals.fii_net_value >= 0 ? '+' : ''}
                    {formatCrores(weekTotals.fii_net_value)} Cr
                  </span>
                </div>
                <div className="flex items-center justify-between p-2 rounded bg-muted/30">
                  <span className="text-sm">DII Net</span>
                  <span
                    className={cn(
                      'text-sm font-medium',
                      weekTotals.dii_net_value >= 0 ? 'text-green-600' : 'text-red-600'
                    )}
                  >
                    {weekTotals.dii_net_value >= 0 ? '+' : ''}
                    {formatCrores(weekTotals.dii_net_value)} Cr
                  </span>
                </div>
              </div>
            </div>

            {/* Mini chart placeholder */}
            <div className="pt-2 border-t">
              <div className="flex items-center gap-4 text-xs">
                {data.slice(0, 5).reverse().map((day) => (
                  <div
                    key={day.date}
                    className="flex-1 text-center"
                  >
                    <div
                      className={cn(
                        'h-8 rounded-sm mb-1',
                        Number(day.fii_net_value) >= 0 ? 'bg-green-500/30' : 'bg-red-500/30'
                      )}
                      style={{
                        height: `${Math.min(Math.abs(Number(day.fii_net_value)) / 100, 32)}px`,
                      }}
                    />
                    <span className="text-muted-foreground">
                      {new Date(day.date).toLocaleDateString('en-IN', { day: 'numeric' })}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
