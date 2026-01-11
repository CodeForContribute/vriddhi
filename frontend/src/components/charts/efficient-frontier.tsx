'use client';

import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import { formatPercent } from '@/lib/utils';

interface EfficientFrontierChartProps {
  currentPortfolio?: {
    expected_return: number;
    volatility: number;
  } | null;
  optimizedPortfolio?: {
    expected_return: number;
    volatility: number;
  } | null;
}

const generateFrontierData = () => {
  const data = [];
  for (let vol = 8; vol <= 25; vol += 0.5) {
    const maxReturn = 8 + (vol - 8) * 0.6 + Math.random() * 2;
    data.push({
      volatility: vol,
      return: maxReturn,
    });
  }
  return data;
};

const frontierData = generateFrontierData();

interface CustomTooltipProps {
  active?: boolean;
  payload?: any[];
}

const CustomTooltip = ({ active, payload }: CustomTooltipProps) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-popover border rounded-lg shadow-lg p-3">
        <p className="text-sm font-medium">{data.name || 'Portfolio'}</p>
        <p className="text-sm">
          Return: {formatPercent(data.return)}
        </p>
        <p className="text-sm text-muted-foreground">
          Volatility: {formatPercent(data.volatility)}
        </p>
      </div>
    );
  }
  return null;
};

export function EfficientFrontierChart({
  currentPortfolio,
  optimizedPortfolio,
}: EfficientFrontierChartProps) {
  const currentData = currentPortfolio ? [{
    volatility: currentPortfolio.volatility * 100,
    return: currentPortfolio.expected_return * 100,
    name: 'Current Portfolio',
  }] : [{
    volatility: 18,
    return: 12,
    name: 'Current Portfolio',
  }];

  const optimizedData = optimizedPortfolio ? [{
    volatility: optimizedPortfolio.volatility * 100,
    return: optimizedPortfolio.expected_return * 100,
    name: 'Optimized Portfolio',
  }] : [];

  return (
    <ResponsiveContainer width="100%" height="100%">
      <ScatterChart margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
        <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
        <XAxis
          type="number"
          dataKey="volatility"
          name="Volatility"
          unit="%"
          domain={[5, 30]}
          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
          tickLine={false}
          axisLine={false}
          label={{
            value: 'Volatility (%)',
            position: 'bottom',
            offset: 0,
            fill: 'hsl(var(--muted-foreground))',
            fontSize: 12,
          }}
        />
        <YAxis
          type="number"
          dataKey="return"
          name="Return"
          unit="%"
          domain={[5, 25]}
          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 12 }}
          tickLine={false}
          axisLine={false}
          label={{
            value: 'Expected Return (%)',
            angle: -90,
            position: 'insideLeft',
            fill: 'hsl(var(--muted-foreground))',
            fontSize: 12,
          }}
        />
        <Tooltip content={<CustomTooltip />} />
        
        {/* Efficient Frontier Line */}
        <Scatter
          name="Efficient Frontier"
          data={frontierData}
          fill="hsl(var(--primary))"
          fillOpacity={0.3}
          line={{ stroke: 'hsl(var(--primary))', strokeWidth: 2 }}
          shape="circle"
          legendType="none"
        />
        
        {/* Current Portfolio */}
        <Scatter
          name="Current"
          data={currentData}
          fill="hsl(var(--destructive))"
          shape="diamond"
        />
        
        {/* Optimized Portfolio */}
        {optimizedData.length > 0 && (
          <Scatter
            name="Optimized"
            data={optimizedData}
            fill="hsl(142, 76%, 36%)"
            shape="star"
          />
        )}
      </ScatterChart>
    </ResponsiveContainer>
  );
}
