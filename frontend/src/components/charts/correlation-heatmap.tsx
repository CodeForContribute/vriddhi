'use client';

import { useMemo, useEffect, useState } from 'react';
import { cn } from '@/lib/utils';

interface CorrelationHeatmapProps {
  portfolioId?: string;
  data?: {
    symbols: string[];
    matrix: number[][];
  };
}

const defaultSymbols = ['RELIANCE', 'TCS', 'HDFCBANK', 'INFY', 'ICICIBANK', 'HDFC', 'SBIN', 'BHARTIARTL', 'ITC', 'KOTAKBANK'];

const generateCorrelationMatrix = (size: number = 10) => {
  const matrix: number[][] = [];
  for (let i = 0; i < size; i++) {
    matrix[i] = [];
    for (let j = 0; j < size; j++) {
      if (i === j) {
        matrix[i][j] = 1;
      } else if (j < i) {
        matrix[i][j] = matrix[j][i];
      } else {
        matrix[i][j] = 0.2 + Math.random() * 0.6;
      }
    }
  }
  return matrix;
};

const getColorClass = (value: number) => {
  if (value >= 0.8) return 'bg-red-500';
  if (value >= 0.6) return 'bg-orange-400';
  if (value >= 0.4) return 'bg-yellow-400';
  if (value >= 0.2) return 'bg-green-300';
  return 'bg-green-500';
};

export function CorrelationHeatmap({ portfolioId, data }: CorrelationHeatmapProps) {
  const [apiData, setApiData] = useState<{ symbols: string[]; matrix: number[][] } | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!portfolioId) return;

    const fetchCorrelation = async () => {
      setLoading(true);
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/risk/correlation/${portfolioId}`,
          {
            headers: {
              Authorization: `Bearer ${localStorage.getItem('access_token')}`,
            },
          }
        );
        if (response.ok) {
          const correlationData = await response.json();
          if (correlationData.symbols && correlationData.matrix) {
            setApiData(correlationData);
          }
        }
      } catch (err) {
        console.error('Failed to fetch correlation data:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchCorrelation();
  }, [portfolioId]);

  // Use API data if available, otherwise use provided data or generate mock
  const symbols = useMemo(() => {
    if (apiData?.symbols) return apiData.symbols;
    if (data?.symbols) return data.symbols;
    return defaultSymbols;
  }, [apiData, data]);

  const matrix = useMemo(() => {
    if (apiData?.matrix) return apiData.matrix;
    if (data?.matrix) return data.matrix;
    return generateCorrelationMatrix(symbols.length);
  }, [apiData, data, symbols.length]);

  if (loading) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex-1 overflow-auto">
        <div className="min-w-[400px]">
          <div className="flex">
            <div className="w-20 flex-shrink-0" />
            {symbols.map((symbol) => (
              <div
                key={symbol}
                className="flex-1 text-center text-xs font-medium text-muted-foreground p-1 truncate"
                style={{ writingMode: 'vertical-rl', transform: 'rotate(180deg)', minHeight: '60px' }}
              >
                {symbol}
              </div>
            ))}
          </div>
          
          {symbols.map((rowSymbol, i) => (
            <div key={rowSymbol} className="flex">
              <div className="w-20 flex-shrink-0 text-xs font-medium text-muted-foreground flex items-center truncate pr-2">
                {rowSymbol}
              </div>
              {matrix[i].map((value, j) => (
                <div
                  key={j}
                  className="flex-1 aspect-square relative group"
                >
                  <div
                    className={cn(
                      'absolute inset-0.5 rounded',
                      getColorClass(value),
                      i === j && 'opacity-30'
                    )}
                    style={{ opacity: i === j ? 0.3 : 0.3 + value * 0.7 }}
                  />
                  <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity">
                    <span className="text-xs font-medium bg-popover px-1 rounded shadow">
                      {value.toFixed(2)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
      
      <div className="flex items-center justify-center gap-4 mt-4 pt-4 border-t">
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded bg-green-500" />
          <span className="text-xs text-muted-foreground">Low</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded bg-yellow-400" />
          <span className="text-xs text-muted-foreground">Medium</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded bg-red-500" />
          <span className="text-xs text-muted-foreground">High</span>
        </div>
      </div>
    </div>
  );
}
