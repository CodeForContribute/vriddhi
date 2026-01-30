'use client';

import { useMemo } from 'react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';

const COLORS = [
  'hsl(221, 83%, 53%)',  // Primary blue
  'hsl(142, 76%, 36%)',  // Green
  'hsl(38, 92%, 50%)',   // Orange
  'hsl(262, 83%, 58%)',  // Purple
  'hsl(0, 84%, 60%)',    // Red
  'hsl(180, 70%, 45%)',  // Cyan
  'hsl(320, 70%, 50%)',  // Pink
  'hsl(45, 93%, 47%)',   // Yellow
];

// Sector mapping for common Indian stocks
const SECTOR_MAP: Record<string, string> = {
  'HDFCBANK': 'Banking',
  'ICICIBANK': 'Banking',
  'SBIN': 'Banking',
  'KOTAKBANK': 'Banking',
  'AXISBANK': 'Banking',
  'TCS': 'IT',
  'INFY': 'IT',
  'WIPRO': 'IT',
  'HCLTECH': 'IT',
  'TECHM': 'IT',
  'RELIANCE': 'Energy',
  'ONGC': 'Energy',
  'BPCL': 'Energy',
  'IOC': 'Energy',
  'HINDUNILVR': 'FMCG',
  'ITC': 'FMCG',
  'NESTLEIND': 'FMCG',
  'BRITANNIA': 'FMCG',
  'SUNPHARMA': 'Pharma',
  'DRREDDY': 'Pharma',
  'CIPLA': 'Pharma',
  'MARUTI': 'Auto',
  'TATAMOTORS': 'Auto',
  'M&M': 'Auto',
  'BAJAJ-AUTO': 'Auto',
  'BHARTIARTL': 'Telecom',
  'JIOFI': 'Telecom',
  'ASIANPAINT': 'Consumer',
  'TITAN': 'Consumer',
  'PIDILITIND': 'Consumer',
};

interface Holding {
  symbol?: string;
  current_value?: number;
  weight?: number;
  sector?: string;
}

interface AllocationPieChartProps {
  data?: Record<string, number> | Holding[];
  type?: 'sector' | 'asset';
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: any[];
}

const CustomTooltip = ({ active, payload }: CustomTooltipProps) => {
  if (active && payload && payload.length) {
    const data = payload[0];
    return (
      <div className="bg-popover border rounded-lg shadow-lg p-3">
        <p className="text-sm font-medium">{data.name}</p>
        <p className="text-sm text-muted-foreground">
          {Math.round(data.value)}%
        </p>
      </div>
    );
  }
  return null;
};

export function AllocationPieChart({ data, type = 'sector' }: AllocationPieChartProps) {
  // Convert data to chart format
  const chartData = useMemo(() => {
    if (!data) return [];

    // Check if data is a holdings array
    if (Array.isArray(data)) {
      // Calculate sector allocation from holdings
      const sectorTotals: Record<string, number> = {};
      let totalValue = 0;

      data.forEach((holding: Holding) => {
        const value = parseFloat(String(holding.current_value)) || 0;
        const sector = holding.sector || SECTOR_MAP[holding.symbol || ''] || 'Other';
        sectorTotals[sector] = (sectorTotals[sector] || 0) + value;
        totalValue += value;
      });

      if (totalValue === 0) return [];

      return Object.entries(sectorTotals)
        .map(([name, value]) => ({
          name,
          value: (value / totalValue) * 100,
        }))
        .sort((a, b) => b.value - a.value);
    }

    // If data is already Record<string, number>
    return Object.entries(data).map(([name, value]) => ({
      name,
      value: Number(value) * 100, // Convert to percentage
    }));
  }, [data]);

  if (chartData.length === 0) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <p className="text-muted-foreground">No allocation data</p>
          <p className="text-sm text-muted-foreground mt-1">
            Add holdings to see {type} allocation
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex items-center h-full">
      {/* Pie Chart */}
      <div className="w-1/2 h-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={45}
              outerRadius={75}
              paddingAngle={2}
              dataKey="value"
            >
              {chartData.map((entry, index) => (
                <Cell
                  key={entry.name}
                  fill={COLORS[index % COLORS.length]}
                  className="stroke-background"
                  strokeWidth={2}
                />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
          </PieChart>
        </ResponsiveContainer>
      </div>

      {/* Custom Legend */}
      <div className="w-1/2 flex flex-col gap-2 pl-4">
        {chartData.map((entry, index) => (
          <div key={entry.name} className="flex items-center gap-2">
            <div
              className="w-3 h-3 rounded-full flex-shrink-0"
              style={{ backgroundColor: COLORS[index % COLORS.length] }}
            />
            <span className="text-sm text-foreground truncate">{entry.name}</span>
            <span className="text-sm text-muted-foreground ml-auto">
              {Math.round(entry.value)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
