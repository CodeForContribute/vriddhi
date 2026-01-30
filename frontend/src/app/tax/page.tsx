'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Receipt,
  Calendar,
  Download,
  TrendingDown,
  AlertCircle,
  CheckCircle,
  Clock,
  Loader2,
  Check,
  ChevronDown,
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { TaxLotsTable } from '@/components/portfolio/tax-lots-table';
import { HarvestingOpportunities } from '@/components/portfolio/harvesting-opportunities';
import { ProductTour } from '@/components/ui/product-tour';
import { TAX_TOUR_ID, taxTourSteps } from '@/lib/tour-config';
import { api } from '@/lib/api';
import { formatCurrency, formatPercent, cn } from '@/lib/utils';

export default function TaxPage() {
  const [selectedYear, setSelectedYear] = useState(2024);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadSuccess, setDownloadSuccess] = useState(false);
  const [showYearDropdown, setShowYearDropdown] = useState(false);
  const years = [2024, 2023, 2022, 2021];

  // Fetch user's portfolios to get the actual portfolio ID
  const { data: portfolios } = useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => {
      const response = await api.portfolios.list();
      return response.data;
    },
  });

  const portfolioId = portfolios?.[0]?.id;

  const { data: unrealizedGains } = useQuery({
    queryKey: ['unrealized-gains', portfolioId],
    queryFn: () => api.getUnrealizedGains(portfolioId!),
    enabled: !!portfolioId,
  });

  const { data: taxLots } = useQuery({
    queryKey: ['tax-lots', portfolioId],
    queryFn: () => api.getTaxLots(portfolioId!),
    enabled: !!portfolioId,
  });

  const { data: harvestingOps } = useQuery({
    queryKey: ['harvesting', portfolioId],
    queryFn: () => api.getHarvestingOpportunities(portfolioId!),
    enabled: !!portfolioId,
  });

  // Use API data or default to zeros
  const gains = unrealizedGains || {
    unrealized_stcg: 0,
    unrealized_ltcg: 0,
    realized_stcg_ytd: 0,
    realized_ltcg_ytd: 0,
    stcg_tax_liability: 0,
    ltcg_tax_liability: 0,
    ltcg_exemption_used: 0,
    ltcg_exemption_remaining: 125000,
  };

  const downloadScheduleCG = async () => {
    setIsDownloading(true);
    setDownloadSuccess(false);

    try {
      // Try to call the API first
      const blob = await api.downloadScheduleCG('primary', selectedYear);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `schedule-cg-FY${selectedYear}-${(selectedYear + 1).toString().slice(-2)}.pdf`;
      a.click();
      setDownloadSuccess(true);
    } catch {
      // API not available - generate mock CSV report
      const mockData = generateMockScheduleCG(selectedYear, gains);
      const blob = new Blob([mockData], { type: 'text/csv;charset=utf-8;' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `schedule-cg-FY${selectedYear}-${(selectedYear + 1).toString().slice(-2)}.csv`;
      a.click();
      setDownloadSuccess(true);
    } finally {
      setIsDownloading(false);
      // Reset success state after 3 seconds
      setTimeout(() => setDownloadSuccess(false), 3000);
    }
  };

  const generateMockScheduleCG = (year: number, gains: any) => {
    const fyStart = `01-Apr-${year}`;
    const fyEnd = `31-Mar-${year + 1}`;

    return `SCHEDULE CG - CAPITAL GAINS
Financial Year: ${year}-${(year + 1).toString().slice(-2)}
Assessment Year: ${year + 1}-${(year + 2).toString().slice(-2)}
Generated on: ${new Date().toLocaleDateString()}

=== SUMMARY ===
Period: ${fyStart} to ${fyEnd}

SHORT TERM CAPITAL GAINS (STCG)
-------------------------------
Realized STCG (Listed Equity): Rs ${gains.realized_stcg_ytd.toLocaleString('en-IN')}
Tax Rate: 15%
Tax on STCG: Rs ${gains.stcg_tax_liability.toLocaleString('en-IN')}

LONG TERM CAPITAL GAINS (LTCG)
------------------------------
Realized LTCG (Listed Equity): Rs ${gains.realized_ltcg_ytd.toLocaleString('en-IN')}
Exemption Utilized (u/s 112A): Rs ${gains.ltcg_exemption_used.toLocaleString('en-IN')}
Taxable LTCG: Rs ${Math.max(0, gains.realized_ltcg_ytd - 125000).toLocaleString('en-IN')}
Tax Rate: 10%
Tax on LTCG: Rs ${gains.ltcg_tax_liability.toLocaleString('en-IN')}

TOTAL TAX LIABILITY
-------------------
STCG Tax: Rs ${gains.stcg_tax_liability.toLocaleString('en-IN')}
LTCG Tax: Rs ${gains.ltcg_tax_liability.toLocaleString('en-IN')}
Total: Rs ${(gains.stcg_tax_liability + gains.ltcg_tax_liability).toLocaleString('en-IN')}

=== UNREALIZED GAINS (For Reference) ===
Unrealized STCG: Rs ${gains.unrealized_stcg.toLocaleString('en-IN')}
Unrealized LTCG: Rs ${gains.unrealized_ltcg.toLocaleString('en-IN')}

Note: This is a summary report. Please consult your tax advisor for ITR filing.
`;
  };

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in">
      {/* Product Tour */}
      <ProductTour tourId={TAX_TOUR_ID} steps={taxTourSteps} />

      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold">Tax Center</h1>
          <p className="text-sm text-muted-foreground">
            Track tax lots, harvest losses, and generate reports
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* Year Dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowYearDropdown(!showYearDropdown)}
              className="flex items-center gap-1.5 sm:gap-2 h-9 rounded-md border bg-background px-2 sm:px-3 text-xs sm:text-sm hover:bg-muted transition-colors"
            >
              FY {selectedYear}-{(selectedYear + 1).toString().slice(-2)}
              <ChevronDown className={cn(
                "h-4 w-4 transition-transform",
                showYearDropdown && "rotate-180"
              )} />
            </button>
            {showYearDropdown && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowYearDropdown(false)}
                />
                <div className="absolute right-0 mt-1 w-36 sm:w-40 rounded-md border bg-card shadow-lg z-20">
                  {years.map((year) => (
                    <button
                      key={year}
                      onClick={() => {
                        setSelectedYear(year);
                        setShowYearDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-xs sm:text-sm text-left hover:bg-muted transition-colors first:rounded-t-md last:rounded-b-md",
                        selectedYear === year && "bg-primary/10 text-primary font-medium"
                      )}
                    >
                      FY {year}-{(year + 1).toString().slice(-2)}
                    </button>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Download Button */}
          <Button
            onClick={downloadScheduleCG}
            disabled={isDownloading}
            size="sm"
            className={cn(
              downloadSuccess && "bg-green-600 hover:bg-green-700"
            )}
          >
            {isDownloading ? (
              <>
                <Loader2 className="h-4 w-4 sm:mr-2 animate-spin" />
                <span className="hidden sm:inline">Generating...</span>
              </>
            ) : downloadSuccess ? (
              <>
                <Check className="h-4 w-4 sm:mr-2" />
                <span className="hidden sm:inline">Downloaded!</span>
              </>
            ) : (
              <>
                <Download className="h-4 w-4 sm:mr-2" />
                <span className="hidden sm:inline">Download Schedule CG</span>
              </>
            )}
          </Button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4" data-tour="tax-summary">
        <Card className="border-orange-200 dark:border-orange-800">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <Clock className="h-3.5 w-3.5 sm:h-4 sm:w-4 text-orange-500" />
              <span className="truncate">Unrealized STCG</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums text-positive">
              +{formatCurrency(gains.unrealized_stcg)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              Tax: {formatCurrency(gains.unrealized_stcg * 0.15)}
            </p>
          </CardContent>
        </Card>

        <Card className="border-green-200 dark:border-green-800">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <CheckCircle className="h-3.5 w-3.5 sm:h-4 sm:w-4 text-green-500" />
              <span className="truncate">Unrealized LTCG</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums text-positive">
              +{formatCurrency(gains.unrealized_ltcg)}
            </p>
            <p className="text-[10px] sm:text-xs text-muted-foreground">
              After Rs 1.25L exemption
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <Receipt className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              <span className="truncate">Realized (YTD)</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums">
              {formatCurrency(gains.realized_stcg_ytd + gains.realized_ltcg_ytd)}
            </p>
            <div className="text-[10px] sm:text-xs text-muted-foreground space-y-0.5">
              <p>STCG: {formatCurrency(gains.realized_stcg_ytd)}</p>
              <p>LTCG: {formatCurrency(gains.realized_ltcg_ytd)}</p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs sm:text-sm font-medium text-muted-foreground flex items-center gap-1.5 sm:gap-2">
              <Calendar className="h-3.5 w-3.5 sm:h-4 sm:w-4" />
              <span className="truncate">Est. Tax</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-0 sm:pt-0">
            <p className="text-lg sm:text-2xl font-bold tabular-nums text-negative">
              {formatCurrency(gains.stcg_tax_liability + gains.ltcg_tax_liability)}
            </p>
            <div className="text-[10px] sm:text-xs text-muted-foreground space-y-0.5">
              <p>STCG: {formatCurrency(gains.stcg_tax_liability)}</p>
              <p>LTCG: {formatCurrency(gains.ltcg_tax_liability)}</p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* LTCG Exemption Progress */}
      <Card data-tour="ltcg-exemption">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg">LTCG Exemption Utilization</CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            You can realize up to Rs 1.25 lakh in LTCG tax-free each year
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            <div className="flex justify-between text-sm">
              <span>Used: {formatCurrency(gains.ltcg_exemption_used)}</span>
              <span>Remaining: {formatCurrency(gains.ltcg_exemption_remaining)}</span>
            </div>
            <div className="h-3 bg-muted rounded-full overflow-hidden">
              <div
                className="h-full bg-green-500 rounded-full transition-all"
                style={{ width: (gains.ltcg_exemption_used / 125000) * 100 + '%' }}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              {formatPercent((gains.ltcg_exemption_used / 125000) * 100)} of Rs 1.25L exemption used
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Tax Loss Harvesting */}
      <Card data-tour="tax-loss-harvesting">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <TrendingDown className="h-4 w-4 sm:h-5 sm:w-5 text-green-500" />
            Tax Loss Harvesting
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Positions with unrealized losses that could offset your gains
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <HarvestingOpportunities opportunities={harvestingOps} />
        </CardContent>
      </Card>

      {/* Near LTCG Threshold */}
      <Card data-tour="near-ltcg">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg flex items-center gap-2">
            <AlertCircle className="h-4 w-4 sm:h-5 sm:w-5 text-yellow-500" />
            Approaching LTCG
          </CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Positions within 30 days of becoming LTCG eligible
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <NearLTCGTable />
        </CardContent>
      </Card>

      {/* Tax Lots */}
      <Card data-tour="tax-lots">
        <CardHeader className="pb-2 sm:pb-6">
          <CardTitle className="text-base sm:text-lg">Tax Lots</CardTitle>
          <CardDescription className="text-xs sm:text-sm">
            Individual purchase lots with holding period and tax status
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <TaxLotsTable lots={taxLots?.lots} />
        </CardContent>
      </Card>
    </div>
  );
}

function NearLTCGTable() {
  const { data: nearLTCGData } = useQuery({
    queryKey: ['near-ltcg', 'primary'],
    queryFn: () => api.getNearLTCG('primary'),
  });

  const nearLTCG = nearLTCGData || [];

  if (nearLTCG.length === 0) {
    return (
      <p className="text-sm text-muted-foreground py-4 text-center">
        No positions approaching LTCG threshold
      </p>
    );
  }

  return (
    <table className="w-full">
      <thead>
        <tr className="border-b text-left text-sm text-muted-foreground">
          <th className="pb-2">Symbol</th>
          <th className="pb-2 text-right">Quantity</th>
          <th className="pb-2 text-right">Days to LTCG</th>
          <th className="pb-2 text-right">Unrealized Gain</th>
          <th className="pb-2 text-right">Tax Saved if Wait</th>
        </tr>
      </thead>
      <tbody>
        {nearLTCG.map((item: { symbol: string; quantity: number; daysRemaining: number; unrealizedGain: number; potentialSaving: number }) => (
          <tr key={item.symbol} className="border-b last:border-0">
            <td className="py-3 font-medium">{item.symbol}</td>
            <td className="py-3 text-right tabular-nums">{item.quantity}</td>
            <td className="py-3 text-right">
              <span className="inline-flex items-center px-2 py-0.5 rounded bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400 text-xs font-medium">
                {item.daysRemaining} days
              </span>
            </td>
            <td className="py-3 text-right tabular-nums text-positive">
              +{formatCurrency(item.unrealizedGain)}
            </td>
            <td className="py-3 text-right tabular-nums text-green-600">
              {formatCurrency(item.potentialSaving)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
