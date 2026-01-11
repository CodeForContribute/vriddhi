'use client';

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

interface FactorExposureChartProps {
  data?: Array<{
    factor: string;
    factor_name: string;
    exposure: number;
    t_statistic: number;
  }>;
}

const defaultData = [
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

export function FactorExposureChart({ data }: FactorExposureChartProps) {
  const chartData = data || defaultData;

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
