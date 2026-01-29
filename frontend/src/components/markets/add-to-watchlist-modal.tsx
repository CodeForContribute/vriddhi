'use client';

import { useState, useEffect } from 'react';
import { api } from '@/lib/api';
import { useMarketsStore, useUIStore } from '@/lib/store';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Plus, Star, Check } from 'lucide-react';

interface AddToWatchlistModalProps {
  isOpen: boolean;
  onClose: () => void;
  symbol: string;
  itemType?: string;
  schemeCode?: string;
}

interface Watchlist {
  id: string;
  name: string;
  description?: string;
  is_default: boolean;
  item_count: number;
  items?: { symbol: string }[];
}

export function AddToWatchlistModal({
  isOpen,
  onClose,
  symbol,
  itemType = 'stock',
  schemeCode,
}: AddToWatchlistModalProps) {
  const { addNotification } = useUIStore();
  const { watchlists, setWatchlists, addWatchlist } = useMarketsStore();
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newWatchlistName, setNewWatchlistName] = useState('');
  const [addingTo, setAddingTo] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      fetchWatchlists();
    }
  }, [isOpen]);

  const fetchWatchlists = async () => {
    try {
      setLoading(true);
      const response = await api.markets.listWatchlists();
      setWatchlists(response.data);
    } catch (error) {
      console.error('Failed to fetch watchlists:', error);
    } finally {
      setLoading(false);
    }
  };

  const isInWatchlist = (watchlist: Watchlist) => {
    return watchlist.items?.some((item) => item.symbol === symbol.toUpperCase());
  };

  const handleAddToWatchlist = async (watchlistId: string) => {
    try {
      setAddingTo(watchlistId);
      await api.markets.addWatchlistItem(watchlistId, {
        symbol,
        item_type: itemType,
        scheme_code: schemeCode,
      });
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Added to Watchlist',
        message: `${symbol} has been added to your watchlist`,
      });
      fetchWatchlists();
    } catch (error: any) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: error.response?.data?.detail || 'Failed to add to watchlist',
      });
    } finally {
      setAddingTo(null);
    }
  };

  const handleCreateWatchlist = async () => {
    if (!newWatchlistName.trim()) return;

    try {
      const response = await api.markets.createWatchlist({
        name: newWatchlistName.trim(),
        is_default: watchlists.length === 0,
      });
      addWatchlist(response.data);
      setNewWatchlistName('');
      setCreating(false);
      // Auto-add to the new watchlist
      await handleAddToWatchlist(response.data.id);
    } catch (error: any) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: error.response?.data?.detail || 'Failed to create watchlist',
      });
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Add {symbol} to Watchlist</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 mt-4">
          {loading ? (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-12 bg-muted animate-pulse rounded" />
              ))}
            </div>
          ) : (
            <>
              {/* Existing watchlists */}
              <div className="space-y-2">
                {watchlists.map((watchlist) => {
                  const inWatchlist = isInWatchlist(watchlist);
                  return (
                    <button
                      key={watchlist.id}
                      className={`w-full flex items-center justify-between p-3 rounded-lg border transition-colors ${
                        inWatchlist
                          ? 'bg-green-500/10 border-green-500/30'
                          : 'hover:bg-muted'
                      }`}
                      onClick={() => !inWatchlist && handleAddToWatchlist(watchlist.id)}
                      disabled={inWatchlist || addingTo === watchlist.id}
                    >
                      <div className="flex items-center gap-2">
                        {watchlist.is_default && (
                          <Star className="h-4 w-4 text-yellow-500" />
                        )}
                        <span className="font-medium">{watchlist.name}</span>
                        <span className="text-sm text-muted-foreground">
                          ({watchlist.item_count} items)
                        </span>
                      </div>
                      {inWatchlist ? (
                        <Check className="h-5 w-5 text-green-600" />
                      ) : addingTo === watchlist.id ? (
                        <div className="h-5 w-5 border-2 border-primary border-t-transparent rounded-full animate-spin" />
                      ) : (
                        <Plus className="h-5 w-5 text-muted-foreground" />
                      )}
                    </button>
                  );
                })}
              </div>

              {/* Create new watchlist */}
              {creating ? (
                <div className="flex items-center gap-2 p-3 rounded-lg border">
                  <input
                    type="text"
                    value={newWatchlistName}
                    onChange={(e) => setNewWatchlistName(e.target.value)}
                    placeholder="Watchlist name..."
                    className="flex-1 px-3 py-1.5 rounded border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20"
                    autoFocus
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleCreateWatchlist();
                      if (e.key === 'Escape') setCreating(false);
                    }}
                  />
                  <Button size="sm" onClick={handleCreateWatchlist}>
                    Create
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setCreating(false);
                      setNewWatchlistName('');
                    }}
                  >
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  variant="outline"
                  className="w-full"
                  onClick={() => setCreating(true)}
                >
                  <Plus className="h-4 w-4 mr-2" />
                  Create New Watchlist
                </Button>
              )}
            </>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
