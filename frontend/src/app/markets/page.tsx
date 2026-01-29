'use client';

import { useState } from 'react';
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
    <div className="space-y-6">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold">Markets</h1>
        <p className="text-muted-foreground">
          Browse stocks, mutual funds, and manage your watchlists
        </p>
      </div>

      {/* Market Overview */}
      <MarketOverview />

      {/* Tab Navigation */}
      <div className="flex gap-2 border-b pb-2">
        {TABS.map((tab) => (
          <Button
            key={tab.value}
            variant={activeTab === tab.value ? 'default' : 'ghost'}
            onClick={() => setActiveTab(tab.value)}
            className="gap-2"
          >
            <tab.icon className="h-4 w-4" />
            {tab.label}
          </Button>
        ))}
      </div>

      {/* Tab Content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2">
          {activeTab === 'stocks' && <StockBrowser />}
          {activeTab === 'mutual-funds' && <MutualFundBrowser />}
          {activeTab === 'watchlists' && <WatchlistPanel />}
        </div>

        {/* Sidebar */}
        <div className="space-y-6">
          <TopMoversTable />
          <FIIDIIPanel />
        </div>
      </div>
    </div>
  );
}
