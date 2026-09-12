'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { useMarketsStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { StockCard } from './stock-card';
import { StockSearch } from './stock-search';
import { ChevronLeft, ChevronRight, Filter } from 'lucide-react';

interface StockQuote {
  symbol: string;
  name: string;
  exchange?: string;
  last_price: number;
  change: number;
  change_percent: number;
  volume?: number;
  sector?: string;
  industry?: string;
}

interface PaginatedResponse {
  items: StockQuote[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

const INDICES = [
  { value: 'NIFTY50', label: 'NIFTY 50' },
  { value: 'NIFTY100', label: 'NIFTY 100' },
  { value: 'NIFTYMIDCAP100', label: 'NIFTY Midcap 100' },
  { value: 'NIFTYSMLCAP100', label: 'NIFTY Smallcap 100' },
];

const SECTORS = [
  'Information Technology',
  'Financial Services',
  'Healthcare',
  'Consumer Goods',
  'Automobile',
  'Energy',
  'Metals',
  'Pharma',
];

export function StockBrowser() {
  const router = useRouter();
  const { selectedIndex, setSelectedIndex } = useMarketsStore();
  const [stocks, setStocks] = useState<StockQuote[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [selectedSector, setSelectedSector] = useState<string | undefined>();
  const [showFilters, setShowFilters] = useState(false);
  // A search started in the top navigation arrives as ?q=
  const [navQuery, setNavQuery] = useState<string>();

  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('q');
    if (q) setNavQuery(q);
  }, []);

  useEffect(() => {
    fetchStocks();
  }, [selectedIndex, selectedSector, page]);

  const fetchStocks = async () => {
    try {
      setLoading(true);
      const response = await api.markets.listStocks({
        index: selectedIndex,
        sector: selectedSector,
        page,
        page_size: 20,
      });
      const data: PaginatedResponse = response.data;
      setStocks(data.items);
      setTotalPages(data.total_pages);
      setTotal(data.total);
    } catch (error) {
      console.error('Failed to fetch stocks:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleStockClick = (symbol: string) => {
    router.push(`/markets/stocks/${symbol}`);
  };

  return (
    <Card data-tour="stock-browser">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
        <CardTitle>Browse Stocks</CardTitle>
        <div className="flex items-center gap-2">
          <div data-tour="stock-search">
            <StockSearch
              onSelect={(result) => handleStockClick(result.symbol)}
              initialQuery={navQuery}
            />
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowFilters(!showFilters)}
          >
            <Filter className="h-4 w-4 mr-2" />
            Filters
          </Button>
        </div>
      </CardHeader>

      {showFilters && (
        <div className="px-6 pb-4 space-y-4">
          <div>
            <p className="text-sm font-medium mb-2">Index</p>
            <div className="flex flex-wrap gap-2">
              {INDICES.map((index) => (
                <Button
                  key={index.value}
                  variant={selectedIndex === index.value ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => {
                    setSelectedIndex(index.value);
                    setPage(1);
                  }}
                >
                  {index.label}
                </Button>
              ))}
            </div>
          </div>
          <div>
            <p className="text-sm font-medium mb-2">Sector</p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant={!selectedSector ? 'default' : 'outline'}
                size="sm"
                onClick={() => {
                  setSelectedSector(undefined);
                  setPage(1);
                }}
              >
                All
              </Button>
              {SECTORS.map((sector) => (
                <Button
                  key={sector}
                  variant={selectedSector === sector ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => {
                    setSelectedSector(sector);
                    setPage(1);
                  }}
                >
                  {sector}
                </Button>
              ))}
            </div>
          </div>
        </div>
      )}

      <CardContent>
        {loading ? (
          <div className="space-y-2">
            {[1, 2, 3, 4, 5].map((i) => (
              <div
                key={i}
                className="h-16 bg-muted animate-pulse rounded"
              />
            ))}
          </div>
        ) : stocks.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            No stocks found matching your criteria.
          </div>
        ) : (
          <>
            <div className="space-y-2">
              {stocks.map((stock) => (
                <StockCard
                  key={stock.symbol}
                  stock={stock}
                  onClick={() => handleStockClick(stock.symbol)}
                />
              ))}
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between mt-4 pt-4 border-t">
              <p className="text-sm text-muted-foreground">
                Showing {(page - 1) * 20 + 1} -{' '}
                {Math.min(page * 20, total)} of {total} stocks
              </p>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                >
                  <ChevronLeft className="h-4 w-4" />
                  Previous
                </Button>
                <span className="text-sm">
                  Page {page} of {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                >
                  Next
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
