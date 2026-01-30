'use client';

import { useEffect, useState, useMemo } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Cell,
} from 'recharts';

interface FactorData {
  factor: string;
  factor_name: string;
  exposure: number;
  t_statistic: number;
}

interface FactorExposureChartProps {
  portfolioId?: string;
  data?: FactorData[];
}

const defaultData: FactorData[] = [
  { factor: 'market', factor_name: 'Market', exposure: 1.05, t_statistic: 15.2 },
  { factor: 'size', factor_name: 'Size', exposure: -0.15, t_statistic: -2.1 },
  { factor: 'value', factor_name: 'Value', exposure: 0.22, t_statistic: 3.4 },
  { factor: 'momentum', factor_name: 'Momentum', exposure: 0.35, t_statistic: 4.8 },
  { factor: 'quality', factor_name: 'Quality', exposure: 0.28, t_statistic: 3.9 },
  { factor: 'low_vol', factor_name: 'Low Vol', exposure: -0.18, t_statistic: -2.5 },
  { factor: 'fii', factor_name: 'FII Ownership', exposure: 0.42, t_statistic: 5.1 },
  { factor: 'promoter', factor_name: 'Promoter', exposure: 0.12, t_statistic: 1.8 },
  { factor: 'psu', factor_name: 'PSU', exposure: -0.08, t_statistic: -1.2 },
  { factor: 'liquidity', factor_name: 'Liquidity', exposure: 0.25, t_statistic: 3.2 },
  { factor: 'export', factor_name: 'Export', exposure: 0.15, t_statistic: 2.1 },
];

interface CustomTooltipProps {
  active?: boolean;
  payload?: any[];
}

const CustomTooltip = ({ active, payload }: CustomTooltipProps) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    const isSignificant = Math.abs(data.t_statistic) > 2;
    return (
      <div className="bg-popover border rounded-lg shadow-lg p-3">
        <p className="text-sm font-medium">{data.factor_name}</p>
        <p className="text-sm">
          Exposure: {data.exposure > 0 ? '+' : ''}{data.exposure.toFixed(2)}
        </p>
        <p className="text-sm text-muted-foreground">
          t-stat: {data.t_statistic.toFixed(1)} 
          {isSignificant ? ' (significant)' : ' (not significant)'}
        </p>
      </div>
    );
  }
  return null;
};

export function FactorExposureChart({ portfolioId, data }: FactorExposureChartProps) {
  const [apiData, setApiData] = useState<FactorData[] | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!portfolioId) return;

    const fetchFactors = async () => {
      setLoading(true);
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/risk/factors/${portfolioId}`,
          {
            headers: {
              Authorization: `Bearer ${localStorage.getItem('access_token')}`,
            },
          }
        );
        if (response.ok) {
          const factorData = await response.json();
          if (factorData.exposures && Array.isArray(factorData.exposures)) {
            // Transform API response to chart format
            const transformedData = factorData.exposures.map((exp: any) => ({
              factor: exp.factor || exp.name,
              factor_name: exp.factor_name || exp.name,
              exposure: exp.exposure || exp.beta || 0,
              t_statistic: exp.t_statistic || exp.t_stat || 0,
            }));
            setApiData(transformedData);
          }
        }
      } catch (err) {
        console.error('Failed to fetch factor exposures:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchFactors();
  }, [portfolioId]);

  const chartData = useMemo(() => {
    if (apiData && apiData.length > 0) return apiData;
    return data || defaultData;
  }, [apiData, data]);

  if (loading) {
    return (
      <div className="w-full h-full flex items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={chartData}
        layout="vertical"
        margin={{ top: 5, right: 30, left: 80, bottom: 5 }}
      >
        <CartesianGrid strokeDasharray="3 3" className="stroke-muted" horizontal={false} />
        <XAxis
          type="number"
          domain={[-0.5, 1.5]}
          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis
          type="category"
          dataKey="factor_name"
          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
          tickLine={false}
          axisLine={false}
          width={75}
        />
        <Tooltip content={<CustomTooltip />} />
        <ReferenceLine x={0} stroke="hsl(var(--muted-foreground))" />
        <Bar dataKey="exposure" radius={[0, 4, 4, 0]}>
          {chartData.map((entry, index) => (
            <Cell
              key={index}
              fill={entry.exposure >= 0 ? 'hsl(142, 76%, 36%)' : 'hsl(0, 84%, 60%)'}
              fillOpacity={Math.abs(entry.t_statistic) > 2 ? 1 : 0.5}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
