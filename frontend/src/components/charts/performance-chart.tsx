'use client';

import { useEffect, useState, useMemo } from 'react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import { formatDate, formatPercent, cn } from '@/lib/utils';
import { api } from '@/lib/api';

interface PerformanceChartProps {
  period?: string;
  data?: any[];
  portfolioId?: string;
}

interface HistoryPoint {
  date: string;
  portfolio: number;
  benchmark: number;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: any[];
  label?: string;
}

const CustomTooltip = ({ active, payload, label }: CustomTooltipProps) => {
  if (active && payload && payload.length) {
    const portfolioReturn = payload[0].value - 100;
    const benchmarkReturn = payload[1]?.value - 100;
    const alpha = portfolioReturn - (benchmarkReturn || 0);

    return (
      <div className="bg-popover border rounded-lg shadow-lg p-3 min-w-[180px]">
        <p className="text-sm text-muted-foreground mb-2">
          {formatDate(label || '', { format: 'long' })}
        </p>
        <div className="space-y-1">
          <div className="flex justify-between">
            <span className="text-sm">Portfolio:</span>
            <span className="text-sm font-medium text-primary">
              {formatPercent(portfolioReturn, { showSign: true })}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-sm text-muted-foreground">Nifty 50:</span>
            <span className="text-sm text-muted-foreground">
              {formatPercent(benchmarkReturn || 0, { showSign: true })}
            </span>
          </div>
          <div className="flex justify-between border-t pt-1 mt-1">
            <span className="text-sm">Alpha:</span>
            <span className={cn('text-sm font-medium', alpha >= 0 ? 'text-positive' : 'text-negative')}>
              {formatPercent(alpha, { showSign: true })}
            </span>
          </div>
        </div>
      </div>
    );
  }
  return null;
};

export function PerformanceChart({ period = '1Y', data, portfolioId }: PerformanceChartProps) {
  const [apiData, setApiData] = useState<HistoryPoint[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!portfolioId) return;

    const fetchHistory = async () => {
      setLoading(true);
      setError(null);
      try {
        const response = await api.portfolios.get(portfolioId);
        // Try to fetch real history data
        const historyResponse = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/portfolio/${portfolioId}/history?period=${period}`,
          {
            headers: {
              Authorization: `Bearer ${localStorage.getItem('access_token')}`,
            },
          }
        );
        if (historyResponse.ok) {
          const historyData = await historyResponse.json();
          if (historyData.data && historyData.data.length > 0) {
            // Parse string values to numbers
            const parsedData = historyData.data.map((point: any) => ({
              date: point.date,
              portfolio: parseFloat(point.portfolio) || 100,
              benchmark: parseFloat(point.benchmark) || 100,
            }));
            setApiData(parsedData);
          } else {
            setApiData(null);
          }
        }
      } catch (err) {
        console.error('Failed to fetch portfolio history:', err);
        setError('Failed to load data');
        setApiData(null);
      } finally {
        setLoading(false);
      }
    };

    fetchHistory();
  }, [portfolioId, period]);

  // Real history only: with none, show an empty state rather than a made-up curve.
  const chartData = useMemo(() => {
    if (apiData && apiData.length > 0) {
      return apiData;
    }
    return data ?? [];
  }, [apiData, data]);

  if (loading) {
    return (
      <div className="w-full h-full flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (chartData.length === 0) {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center text-center">
        <p className="text-sm text-muted-foreground">
          {error ? 'Could not load performance history' : 'No performance history yet'}
        </p>
        {!error && (
          <p className="text-xs text-muted-foreground mt-1">
            History builds up once the portfolio has holdings
          </p>
        )}
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="colorPortfolio" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="hsl(var(--primary))" stopOpacity={0.3} />
            <stop offset="95%" stopColor="hsl(var(--primary))" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
        <XAxis
          dataKey="date"
          tickFormatter={(value) => {
            const date = new Date(value);
            if (period === '1M') {
              return date.toLocaleDateString('en-IN', { day: 'numeric' });
            }
            return date.toLocaleDateString('en-IN', { month: 'short', year: '2-digit' });
          }}
          className="text-xs"
          tick={{ fill: 'hsl(var(--muted-foreground))' }}
          tickLine={false}
          axisLine={false}
          interval="preserveStartEnd"
        />
        <YAxis
          tickFormatter={(value) => formatPercent(value - 100)}
          className="text-xs"
          tick={{ fill: 'hsl(var(--muted-foreground))' }}
          tickLine={false}
          axisLine={false}
          domain={['dataMin - 5', 'dataMax + 5']}
          width={60}
        />
        <Tooltip content={<CustomTooltip />} />
        <ReferenceLine y={100} stroke="hsl(var(--muted-foreground))" strokeDasharray="3 3" />
        <Area
          type="monotone"
          dataKey="portfolio"
          stroke="hsl(var(--primary))"
          strokeWidth={2}
          fill="url(#colorPortfolio)"
          name="Portfolio"
        />
        <Area
          type="monotone"
          dataKey="benchmark"
          stroke="hsl(var(--muted-foreground))"
          strokeWidth={1}
          strokeDasharray="5 5"
          fill="none"
          name="Nifty 50"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
