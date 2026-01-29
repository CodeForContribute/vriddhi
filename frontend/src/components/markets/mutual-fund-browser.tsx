'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { MutualFundCard } from './mutual-fund-card';
import { ChevronLeft, ChevronRight, Filter, Search } from 'lucide-react';

interface MutualFundResult {
  scheme_code: string;
  symbol: string;
  name: string;
  fund_house?: string;
  category?: string;
}

interface PaginatedResponse {
  items: MutualFundResult[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

const CATEGORIES = [
  'Equity',
  'Debt',
  'Hybrid',
  'Solution Oriented',
  'Index Funds',
  'ETF',
  'Fund of Funds',
];

const FUND_HOUSES = [
  'SBI Mutual Fund',
  'HDFC Mutual Fund',
  'ICICI Prudential',
  'Axis Mutual Fund',
  'Kotak Mutual Fund',
  'Nippon India',
  'Aditya Birla Sun Life',
  'UTI Mutual Fund',
];

export function MutualFundBrowser() {
  const router = useRouter();
  const [funds, setFunds] = useState<MutualFundResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [selectedCategory, setSelectedCategory] = useState<string | undefined>();
  const [selectedFundHouse, setSelectedFundHouse] = useState<string | undefined>();
  const [showFilters, setShowFilters] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    if (searchQuery) {
      searchFunds();
    } else {
      fetchFunds();
    }
  }, [selectedCategory, selectedFundHouse, page]);

  const fetchFunds = async () => {
    try {
      setLoading(true);
      const response = await api.markets.listMutualFunds({
        category: selectedCategory,
        fund_house: selectedFundHouse,
        page,
        page_size: 20,
      });
      const data: PaginatedResponse = response.data;
      setFunds(data.items);
      setTotalPages(data.total_pages);
      setTotal(data.total);
    } catch (error) {
      console.error('Failed to fetch mutual funds:', error);
    } finally {
      setLoading(false);
    }
  };

  const searchFunds = async () => {
    if (!searchQuery) {
      fetchFunds();
      return;
    }

    try {
      setLoading(true);
      const response = await api.markets.searchMutualFunds(searchQuery, 20);
      setFunds(response.data);
      setTotalPages(1);
      setTotal(response.data.length);
    } catch (error) {
      console.error('Failed to search mutual funds:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFundClick = (schemeCode: string) => {
    router.push(`/markets/mutual-funds/${schemeCode}`);
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    searchFunds();
  };

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
        <CardTitle>Browse Mutual Funds</CardTitle>
        <div className="flex items-center gap-2">
          <form onSubmit={handleSearch} className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search funds..."
              className="pl-10 pr-4 py-2 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 w-64"
            />
          </form>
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
            <p className="text-sm font-medium mb-2">Category</p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant={!selectedCategory ? 'default' : 'outline'}
                size="sm"
                onClick={() => {
                  setSelectedCategory(undefined);
                  setPage(1);
                }}
              >
                All
              </Button>
              {CATEGORIES.map((category) => (
                <Button
                  key={category}
                  variant={selectedCategory === category ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => {
                    setSelectedCategory(category);
                    setPage(1);
                  }}
                >
                  {category}
                </Button>
              ))}
            </div>
          </div>
          <div>
            <p className="text-sm font-medium mb-2">Fund House</p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant={!selectedFundHouse ? 'default' : 'outline'}
                size="sm"
                onClick={() => {
                  setSelectedFundHouse(undefined);
                  setPage(1);
                }}
              >
                All
              </Button>
              {FUND_HOUSES.map((house) => (
                <Button
                  key={house}
                  variant={selectedFundHouse === house ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => {
                    setSelectedFundHouse(house);
                    setPage(1);
                  }}
                >
                  {house}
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
        ) : funds.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            No mutual funds found matching your criteria.
          </div>
        ) : (
          <>
            <div className="space-y-2">
              {funds.map((fund) => (
                <MutualFundCard
                  key={fund.scheme_code}
                  fund={fund}
                  onClick={() => handleFundClick(fund.scheme_code)}
                />
              ))}
            </div>

            {/* Pagination */}
            {!searchQuery && (
              <div className="flex items-center justify-between mt-4 pt-4 border-t">
                <p className="text-sm text-muted-foreground">
                  Showing {(page - 1) * 20 + 1} -{' '}
                  {Math.min(page * 20, total)} of {total} funds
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
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
