'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { useUIStore } from '@/lib/store';
import { Button } from '@/components/ui/button';
import { StockCard } from './stock-card';
import { Trash2, MoreVertical, Edit2, X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface WatchlistItem {
  id: string;
  symbol: string;
  item_type: string;
  name?: string;
  last_price?: number;
  change?: number;
  change_percent?: number;
}

interface Watchlist {
  id: string;
  name: string;
  description?: string;
  is_default: boolean;
  item_count: number;
  items?: WatchlistItem[];
}

interface WatchlistCardProps {
  watchlist: Watchlist;
  onDelete: () => void;
  onRefresh: () => void;
}

export function WatchlistCard({ watchlist, onDelete, onRefresh }: WatchlistCardProps) {
  const router = useRouter();
  const { addNotification } = useUIStore();
  const [showMenu, setShowMenu] = useState(false);

  const handleRemoveItem = async (itemId: string, symbol: string) => {
    try {
      await api.markets.removeWatchlistItem(watchlist.id, itemId);
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Removed',
        message: `${symbol} removed from watchlist`,
      });
      onRefresh();
    } catch (error) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: 'Failed to remove item',
      });
    }
  };

  const handleItemClick = (item: WatchlistItem) => {
    if (item.item_type === 'mutual_fund') {
      router.push(`/markets/mutual-funds/${item.symbol}`);
    } else {
      router.push(`/markets/stocks/${item.symbol}`);
    }
  };

  return (
    <div className="space-y-2">
      {/* Watchlist header */}
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="font-medium">{watchlist.name}</p>
          {watchlist.description && (
            <p className="text-sm text-muted-foreground">{watchlist.description}</p>
          )}
        </div>
        <div className="relative">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowMenu(!showMenu)}
          >
            <MoreVertical className="h-4 w-4" />
          </Button>
          {showMenu && (
            <div className="absolute right-0 top-full mt-1 bg-background border rounded-lg shadow-lg z-10 py-1 min-w-[120px]">
              <button
                className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted text-left"
                onClick={() => {
                  setShowMenu(false);
                  router.push(`/markets/watchlists?edit=${watchlist.id}`);
                }}
              >
                <Edit2 className="h-4 w-4" />
                Edit
              </button>
              <button
                className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-muted text-left text-red-600"
                onClick={() => {
                  setShowMenu(false);
                  onDelete();
                }}
              >
                <Trash2 className="h-4 w-4" />
                Delete
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Watchlist items */}
      {!watchlist.items || watchlist.items.length === 0 ? (
        <div className="text-center py-6 text-muted-foreground border rounded-lg border-dashed">
          <p>No items in this watchlist.</p>
          <p className="text-sm mt-1">
            Add stocks or mutual funds to track them here.
          </p>
        </div>
      ) : (
        <div className="space-y-1">
          {(watchlist.items || []).map((item) => (
            <div
              key={item.id}
              className="flex items-center justify-between p-3 rounded-lg hover:bg-muted cursor-pointer transition-colors group"
              onClick={() => handleItemClick(item)}
            >
              <div className="flex items-center gap-3">
                <div
                  className={cn(
                    'w-8 h-8 rounded flex items-center justify-center text-xs font-bold',
                    item.item_type === 'mutual_fund'
                      ? 'bg-blue-500/10 text-blue-500'
                      : 'bg-primary/10 text-primary'
                  )}
                >
                  {item.item_type === 'mutual_fund' ? 'MF' : item.symbol.slice(0, 2)}
                </div>
                <div>
                  <p className="font-medium">{item.symbol}</p>
                  {item.name && (
                    <p className="text-xs text-muted-foreground truncate max-w-[150px]">
                      {item.name}
                    </p>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-right">
                  {item.last_price ? (
                    <>
                      <p className="font-medium">
                        {new Intl.NumberFormat('en-IN', {
                          maximumFractionDigits: 2,
                        }).format(Number(item.last_price))}
                      </p>
                      {item.change_percent !== undefined && (
                        <p
                          className={cn(
                            'text-xs',
                            Number(item.change_percent) >= 0
                              ? 'text-green-600'
                              : 'text-red-600'
                          )}
                        >
                          {Number(item.change_percent) >= 0 ? '+' : ''}
                          {Number(item.change_percent).toFixed(2)}%
                        </p>
                      )}
                    </>
                  ) : (
                    <p className="text-sm text-muted-foreground">--</p>
                  )}
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  className="opacity-0 group-hover:opacity-100 transition-opacity"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleRemoveItem(item.id, item.symbol);
                  }}
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
