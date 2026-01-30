'use client';

import { useMarketsStore } from '@/lib/store';
import { Button } from '@/components/ui/button';
import {
  MarketOverview,
  StockBrowser,
  MutualFundBrowser,
  WatchlistPanel,
  TopMoversTable,
  FIIDIIPanel,
} from '@/components/markets';
import { ProductTour } from '@/components/ui/product-tour';
import { MARKETS_TOUR_ID, marketsTourSteps } from '@/lib/tour-config';
import { BarChart3, Building2, Star } from 'lucide-react';

type TabType = 'stocks' | 'mutual-funds' | 'watchlists';

const TABS: { value: TabType; label: string; icon: React.ElementType }[] = [
  { value: 'stocks', label: 'Stocks', icon: BarChart3 },
  { value: 'mutual-funds', label: 'Mutual Funds', icon: Building2 },
  { value: 'watchlists', label: 'Watchlists', icon: Star },
];

export default function MarketsPage() {
  const { activeTab, setActiveTab } = useMarketsStore();

  return (
    <div className="space-y-4 sm:space-y-6 animate-fade-in">
      {/* Product Tour */}
      <ProductTour tourId={MARKETS_TOUR_ID} steps={marketsTourSteps} />

      {/* Page Header */}
      <div>
        <h1 className="text-xl sm:text-2xl font-bold">Markets</h1>
        <p className="text-sm text-muted-foreground">
          Browse stocks, mutual funds, and manage your watchlists
        </p>
      </div>

      {/* Market Overview */}
      <div data-tour="market-overview">
        <MarketOverview />
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-1 sm:gap-2 border-b pb-2 overflow-x-auto">
        {TABS.map((tab) => (
          <Button
            key={tab.value}
            variant={activeTab === tab.value ? 'default' : 'ghost'}
            onClick={() => setActiveTab(tab.value)}
            className="gap-1.5 sm:gap-2 shrink-0 px-2 sm:px-4"
            size="sm"
          >
            <tab.icon className="h-4 w-4" />
            <span className="text-xs sm:text-sm">{tab.label}</span>
          </Button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 sm:gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2">
          {activeTab === 'stocks' && <StockBrowser />}
          {activeTab === 'mutual-funds' && <MutualFundBrowser />}
          {activeTab === 'watchlists' && <WatchlistPanel />}
        </div>

        {/* Sidebar - Stack on mobile */}
        <div className="space-y-4 sm:space-y-6">
          <TopMoversTable />
          <FIIDIIPanel />
        </div>
      </div>
    </div>
  );
}
