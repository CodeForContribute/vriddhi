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

export function TaxLotsTable({ lots }: TaxLotsTableProps) {
  // Show empty state if no lots provided
  if (!lots || lots.length === 0) {
    return (
      <div className="py-8 text-center text-muted-foreground">
        <p className="text-sm">No tax lots found.</p>
        <p className="text-xs mt-1">Add holdings to your portfolio to see tax lot tracking.</p>
      </div>
    );
  }

  const data = lots;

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
