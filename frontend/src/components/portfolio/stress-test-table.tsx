'use client';

import { TrendingDown } from 'lucide-react';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

interface StressScenario {
  scenario_name: string;
  scenario_description: string;
  portfolio_impact: number;
  portfolio_impact_percent: number;
}

interface StressTestTableProps {
  scenarios?: StressScenario[];
}

const defaultScenarios: StressScenario[] = [
  {
    scenario_name: 'COVID Crash (Mar 2020)',
    scenario_description: 'Rapid market decline due to pandemic uncertainty',
    portfolio_impact: -485000,
    portfolio_impact_percent: -19.0,
  },
  {
    scenario_name: 'Global Financial Crisis (2008)',
    scenario_description: 'Lehman collapse and credit crisis',
    portfolio_impact: -892000,
    portfolio_impact_percent: -35.0,
  },
  {
    scenario_name: 'Demonetization (Nov 2016)',
    scenario_description: 'Currency demonetization shock',
    portfolio_impact: -178500,
    portfolio_impact_percent: -7.0,
  },
  {
    scenario_name: 'IL&FS Crisis (Sep 2018)',
    scenario_description: 'NBFC liquidity crisis',
    portfolio_impact: -306000,
    portfolio_impact_percent: -12.0,
  },
  {
    scenario_name: 'Taper Tantrum (May 2013)',
    scenario_description: 'Fed tapering announcement shock',
    portfolio_impact: -229500,
    portfolio_impact_percent: -9.0,
  },
  {
    scenario_name: 'Rate Hike Cycle (2022)',
    scenario_description: 'Aggressive central bank tightening',
    portfolio_impact: -255000,
    portfolio_impact_percent: -10.0,
  },
];

export function StressTestTable({ scenarios }: StressTestTableProps) {
  const data = scenarios || defaultScenarios;

  const getSeverityColor = (percent: number) => {
    const abs = Math.abs(percent);
    if (abs >= 30) return 'bg-red-500';
    if (abs >= 20) return 'bg-orange-500';
    if (abs >= 10) return 'bg-yellow-500';
    return 'bg-green-500';
  };

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          <tr className="border-b text-left">
            <th className="pb-3 font-medium">Scenario</th>
            <th className="pb-3 font-medium text-right">Impact</th>
            <th className="pb-3 font-medium text-right">% Change</th>
            <th className="pb-3 font-medium">Severity</th>
          </tr>
        </thead>
        <tbody>
          {data.map((scenario) => (
            <tr key={scenario.scenario_name} className="border-b last:border-0">
              <td className="py-4">
                <div>
                  <p className="font-medium">{scenario.scenario_name}</p>
                  <p className="text-sm text-muted-foreground">
                    {scenario.scenario_description}
                  </p>
                </div>
              </td>
              <td className="py-4 text-right">
                <span className="text-negative font-medium tabular-nums">
                  {formatCurrency(scenario.portfolio_impact)}
                </span>
              </td>
              <td className="py-4 text-right">
                <div className="flex items-center justify-end gap-2">
                  <TrendingDown className="h-4 w-4 text-negative" />
                  <span className="text-negative font-medium tabular-nums">
                    {formatPercent(scenario.portfolio_impact_percent)}
                  </span>
                </div>
              </td>
              <td className="py-4">
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-2 bg-muted rounded-full overflow-hidden max-w-[100px]">
                    <div
                      className={cn('h-full rounded-full', getSeverityColor(scenario.portfolio_impact_percent))}
                      style={{ width: Math.min(Math.abs(scenario.portfolio_impact_percent) * 2.5, 100) + '%' }}
                    />
                  </div>
                  <span className="text-xs text-muted-foreground w-16">
                    {Math.abs(scenario.portfolio_impact_percent) >= 30
                      ? 'Severe'
                      : Math.abs(scenario.portfolio_impact_percent) >= 20
                      ? 'High'
                      : Math.abs(scenario.portfolio_impact_percent) >= 10
                      ? 'Moderate'
                      : 'Low'}
                  </span>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
