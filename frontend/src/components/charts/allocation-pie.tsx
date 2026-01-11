'use client';

import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import { formatPercent } from '@/lib/utils';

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

// Mock data
const defaultData = [
  { name: 'Large Cap', value: 35 },
  { name: 'Mid Cap', value: 25 },
  { name: 'Small Cap', value: 15 },
  { name: 'IT', value: 10 },
  { name: 'Banking', value: 8 },
  { name: 'Pharma', value: 5 },
  { name: 'Others', value: 2 },
];

interface AllocationPieChartProps {
  data?: Record<string, number>;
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
          {formatPercent(data.value)}
        </p>
      </div>
    );
  }
  return null;
};

export function AllocationPieChart({ data, type = 'sector' }: AllocationPieChartProps) {
  // Convert data to chart format
  const chartData = data
    ? Object.entries(data).map(([name, value]) => ({
        name,
        value: Number(value) * 100, // Convert to percentage
      }))
    : defaultData;

  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Pie
          data={chartData}
          cx="50%"
          cy="50%"
          innerRadius={60}
          outerRadius={100}
          paddingAngle={2}
          dataKey="value"
          label={({ name, percent }) => 
            percent > 0.05 ? name : ''
          }
          labelLine={false}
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
        <Legend
          layout="vertical"
          align="right"
          verticalAlign="middle"
          iconType="circle"
          iconSize={8}
          formatter={(value) => (
            <span className="text-xs text-muted-foreground">{value}</span>
          )}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}
