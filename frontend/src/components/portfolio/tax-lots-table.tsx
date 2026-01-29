'use client';

import { formatCurrency, formatDate, formatPercent, cn, getTaxType } from '@/lib/utils';

interface TaxLot {
  id: string;
  symbol: string;
  purchase_date: string;
  quantity: number;
  cost_basis: number;
  current_value: number;
  unrealized_gain: number;
  holding_days: number;
}

interface TaxLotsTableProps {
  lots?: TaxLot[];
}

const defaultLots: TaxLot[] = [
  { id: '1', symbol: 'RELIANCE', purchase_date: '2023-01-15', quantity: 25, cost_basis: 60000, current_value: 71875, unrealized_gain: 11875, holding_days: 456 },
  { id: '2', symbol: 'RELIANCE', purchase_date: '2023-06-20', quantity: 25, cost_basis: 60000, current_value: 71875, unrealized_gain: 11875, holding_days: 300 },
  { id: '3', symbol: 'TCS', purchase_date: '2023-03-10', quantity: 30, cost_basis: 96000, current_value: 118500, unrealized_gain: 22500, holding_days: 380 },
  { id: '4', symbol: 'HDFCBANK', purchase_date: '2022-09-05', quantity: 100, cost_basis: 158000, current_value: 172000, unrealized_gain: 14000, holding_days: 520 },
  { id: '5', symbol: 'INFY', purchase_date: '2024-01-15', quantity: 80, cost_basis: 116000, current_value: 129600, unrealized_gain: 13600, holding_days: 180 },
  { id: '6', symbol: 'ICICIBANK', purchase_date: '2023-04-20', quantity: 120, cost_basis: 110400, current_value: 130200, unrealized_gain: 19800, holding_days: 400 },
];

export function TaxLotsTable({ lots }: TaxLotsTableProps) {
  const data = lots || defaultLots;

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          <tr className="border-b text-left text-sm text-muted-foreground">
            <th className="pb-2">Symbol</th>
            <th className="pb-2">Purchase Date</th>
            <th className="pb-2 text-right">Quantity</th>
            <th className="pb-2 text-right">Cost Basis</th>
            <th className="pb-2 text-right">Current Value</th>
            <th className="pb-2 text-right">Unrealized P&L</th>
            <th className="pb-2 text-right">Holding Period</th>
            <th className="pb-2 text-center">Tax Status</th>
          </tr>
        </thead>
        <tbody>
          {data.map((lot) => {
            const taxType = getTaxType(lot.purchase_date);
            const pnlPercent = ((lot.current_value - lot.cost_basis) / lot.cost_basis) * 100;

            return (
              <tr key={lot.id} className="border-b last:border-0 hover:bg-muted/50">
                <td className="py-3 font-medium">{lot.symbol}</td>
                <td className="py-3 text-muted-foreground">
                  {formatDate(lot.purchase_date)}
                </td>
                <td className="py-3 text-right tabular-nums">{lot.quantity}</td>
                <td className="py-3 text-right tabular-nums">
                  {formatCurrency(lot.cost_basis)}
                </td>
                <td className="py-3 text-right tabular-nums">
                  {formatCurrency(lot.current_value)}
                </td>
                <td className={cn(
                  'py-3 text-right tabular-nums',
                  lot.unrealized_gain >= 0 ? 'text-positive' : 'text-negative'
                )}>
                  <div>
                    {lot.unrealized_gain >= 0 ? '+' : ''}
                    {formatCurrency(lot.unrealized_gain)}
                  </div>
                  <div className="text-xs">
                    ({formatPercent(pnlPercent, { showSign: true })})
                  </div>
                </td>
                <td className="py-3 text-right text-muted-foreground">
                  {lot.holding_days} days
                </td>
                <td className="py-3 text-center">
                  <span
                    className={cn(
                      'inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium',
                      taxType === 'LTCG'
                        ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                        : 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-400'
                    )}
                  >
                    {taxType}
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
