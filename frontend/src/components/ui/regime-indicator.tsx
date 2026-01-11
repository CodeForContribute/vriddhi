'use client';

import { cn, getRegimeColor, getRegimeLabel } from '@/lib/utils';
import { Activity, TrendingUp, TrendingDown, AlertTriangle } from 'lucide-react';

interface RegimeIndicatorProps {
  regime?: {
    current_regime: string;
    regime_probability: number;
    regime_duration_days: number;
  };
  isLoading?: boolean;
}

const regimeIcons: Record<string, typeof Activity> = {
  'bull_low_vol': TrendingUp,
  'bull_high_vol': TrendingUp,
  'bear_low_vol': TrendingDown,
  'bear_high_vol': TrendingDown,
  'crisis': AlertTriangle,
};

export function RegimeIndicator({ regime, isLoading }: RegimeIndicatorProps) {
  if (isLoading) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-muted animate-pulse">
        <div className="h-4 w-4 rounded-full bg-muted-foreground/20" />
        <div className="h-4 w-24 rounded bg-muted-foreground/20" />
      </div>
    );
  }

  // Default to mock data if no regime
  const currentRegime = regime?.current_regime || 'bull_low_vol';
  const probability = regime?.regime_probability || 0.75;
  const duration = regime?.regime_duration_days || 15;

  const Icon = regimeIcons[currentRegime] || Activity;
  const color = getRegimeColor(currentRegime);
  const label = getRegimeLabel(currentRegime);

  return (
    <div className="flex items-center gap-3">
      <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-muted">
        <div className={cn('h-3 w-3 rounded-full', color)} />
        <div className="flex flex-col">
          <span className="text-sm font-medium">{label}</span>
          <span className="text-xs text-muted-foreground">
            {Math.round(probability * 100)}% confidence · {duration}d
          </span>
        </div>
        <Icon className="h-4 w-4 ml-2 text-muted-foreground" />
      </div>
    </div>
  );
}
