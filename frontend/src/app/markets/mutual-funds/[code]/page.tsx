'use client';

import { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { useUIStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { PriceChart, AddToWatchlistModal } from '@/components/markets';
import {
  ArrowLeft,
  Plus,
  TrendingUp,
  TrendingDown,
  Building2,
  Tag,
} from 'lucide-react';
import { cn } from '@/lib/utils';

interface MutualFundDetail {
  scheme_code: string;
  symbol: string;
  name: string;
  isin?: string;
  fund_house?: string;
  category?: string;
  nav?: number;
  nav_date?: string;
  nav_change?: number;
  nav_change_percent?: number;
  returns_1m?: number;
  returns_3m?: number;
  returns_6m?: number;
  returns_1y?: number;
  returns_3y?: number;
  returns_5y?: number;
}

export default function MutualFundDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { addNotification } = useUIStore();
  const code = params.code as string;

  const [fund, setFund] = useState<MutualFundDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [showWatchlistModal, setShowWatchlistModal] = useState(false);

  useEffect(() => {
    if (code) {
      fetchFundDetail();
    }
  }, [code]);

  const fetchFundDetail = async () => {
    try {
      setLoading(true);
      const response = await api.markets.getMutualFund(code);
      setFund(response.data);
    } catch (error) {
      console.error('Failed to fetch mutual fund:', error);
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: `Mutual fund ${code} not found`,
      });
    } finally {
      setLoading(false);
    }
  };

  const formatNumber = (num?: number) => {
    if (num === undefined || num === null) return '--';
    return new Intl.NumberFormat('en-IN', {
      maximumFractionDigits: 2,
      minimumFractionDigits: 2,
    }).format(num);
  };

  const formatReturns = (returns?: number) => {
    if (returns === undefined || returns === null) return '--';
    const isPositive = returns >= 0;
    return (
      <span className={isPositive ? 'text-green-600' : 'text-red-600'}>
        {isPositive ? '+' : ''}
        {returns.toFixed(2)}%
      </span>
    );
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-48 bg-muted animate-pulse rounded" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-96 bg-muted animate-pulse rounded-lg" />
          <div className="h-96 bg-muted animate-pulse rounded-lg" />
        </div>
      </div>
    );
  }

  if (!fund) {
    return (
      <div className="flex flex-col items-center justify-center py-16">
        <p className="text-lg font-medium">Mutual Fund not found</p>
        <p className="text-muted-foreground mb-4">
          The mutual fund {code} could not be found.
        </p>
        <Button onClick={() => router.back()}>
          <ArrowLeft className="h-4 w-4 mr-2" />
          Go Back
        </Button>
      </div>
    );
  }

  const isPositive = (fund.nav_change_percent || 0) >= 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.back()}
            className="mb-2 -ml-2"
          >
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back
          </Button>
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-lg bg-blue-500/10 flex items-center justify-center">
              <span className="text-lg font-bold text-blue-500">MF</span>
            </div>
            <div>
              <h1 className="text-xl font-bold max-w-xl">{fund.name}</h1>
              <div className="flex items-center gap-2 mt-1">
                {fund.fund_house && (
                  <span className="text-sm text-muted-foreground">
                    {fund.fund_house}
                  </span>
                )}
                {fund.category && (
                  <span className="text-xs bg-muted px-2 py-0.5 rounded">
                    {fund.category}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
        <Button onClick={() => setShowWatchlistModal(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Add to Watchlist
        </Button>
      </div>

      {/* NAV Summary */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-sm text-muted-foreground">Net Asset Value (NAV)</p>
              <p className="text-4xl font-bold mt-1">
                {formatNumber(fund.nav)}
              </p>
              <div className="flex items-center gap-2 mt-1">
                {fund.nav_change_percent !== undefined && (
                  <div
                    className={cn(
                      'flex items-center gap-1',
                      isPositive ? 'text-green-600' : 'text-red-600'
                    )}
                  >
                    {isPositive ? (
                      <TrendingUp className="h-4 w-4" />
                    ) : (
                      <TrendingDown className="h-4 w-4" />
                    )}
                    <span>
                      {isPositive ? '+' : ''}
                      {fund.nav_change_percent.toFixed(2)}%
                    </span>
                  </div>
                )}
                {fund.nav_date && (
                  <span className="text-sm text-muted-foreground">
                    as of{' '}
                    {new Date(fund.nav_date).toLocaleDateString('en-IN', {
                      day: 'numeric',
                      month: 'short',
                      year: 'numeric',
                    })}
                  </span>
                )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Chart */}
        <div className="lg:col-span-2">
          <PriceChart
            symbol={fund.scheme_code || fund.symbol}
            name={fund.name}
            type="mutual_fund"
          />
        </div>

        {/* Details */}
        <div className="space-y-6">
          {/* Returns */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Returns</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                <div className="flex items-center justify-between py-2 border-b">
                  <span className="text-sm text-muted-foreground">1 Month</span>
                  <span className="font-medium">{formatReturns(fund.returns_1m)}</span>
                </div>
                <div className="flex items-center justify-between py-2 border-b">
                  <span className="text-sm text-muted-foreground">3 Months</span>
                  <span className="font-medium">{formatReturns(fund.returns_3m)}</span>
                </div>
                <div className="flex items-center justify-between py-2 border-b">
                  <span className="text-sm text-muted-foreground">6 Months</span>
                  <span className="font-medium">{formatReturns(fund.returns_6m)}</span>
                </div>
                <div className="flex items-center justify-between py-2 border-b">
                  <span className="text-sm text-muted-foreground">1 Year</span>
                  <span className="font-medium">{formatReturns(fund.returns_1y)}</span>
                </div>
                <div className="flex items-center justify-between py-2 border-b">
                  <span className="text-sm text-muted-foreground">3 Years</span>
                  <span className="font-medium">{formatReturns(fund.returns_3y)}</span>
                </div>
                <div className="flex items-center justify-between py-2">
                  <span className="text-sm text-muted-foreground">5 Years</span>
                  <span className="font-medium">{formatReturns(fund.returns_5y)}</span>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Fund Info */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-base">Fund Info</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {fund.fund_house && (
                <div className="flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Fund House</p>
                    <p className="text-sm">{fund.fund_house}</p>
                  </div>
                </div>
              )}
              {fund.category && (
                <div className="flex items-center gap-2">
                  <Tag className="h-4 w-4 text-muted-foreground" />
                  <div>
                    <p className="text-xs text-muted-foreground">Category</p>
                    <p className="text-sm">{fund.category}</p>
                  </div>
                </div>
              )}
              {fund.scheme_code && (
                <div>
                  <p className="text-xs text-muted-foreground">Scheme Code</p>
                  <p className="text-sm font-mono">{fund.scheme_code}</p>
                </div>
              )}
              {fund.isin && (
                <div>
                  <p className="text-xs text-muted-foreground">ISIN</p>
                  <p className="text-sm font-mono">{fund.isin}</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Watchlist Modal */}
      <AddToWatchlistModal
        isOpen={showWatchlistModal}
        onClose={() => setShowWatchlistModal(false)}
        symbol={fund.symbol}
        itemType="mutual_fund"
        schemeCode={fund.scheme_code}
      />
    </div>
  );
}
