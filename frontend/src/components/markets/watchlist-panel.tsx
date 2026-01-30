'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { useMarketsStore, useUIStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { WatchlistCard } from './watchlist-card';
import { Plus, Star, Trash2, Edit2 } from 'lucide-react';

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
  items: WatchlistItem[];
}

export function WatchlistPanel() {
  const router = useRouter();
  const { addNotification } = useUIStore();
  const {
    watchlists,
    setWatchlists,
    activeWatchlistId,
    setActiveWatchlistId,
    addWatchlist,
    removeWatchlist,
  } = useMarketsStore();
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newWatchlistName, setNewWatchlistName] = useState('');

  useEffect(() => {
    fetchWatchlists();
  }, []);

  const fetchWatchlists = async () => {
    try {
      setLoading(true);
      const response = await api.markets.listWatchlists();
      setWatchlists(response.data);
      // Set active watchlist to first or default one
      if (response.data.length > 0 && !activeWatchlistId) {
        const defaultWatchlist = response.data.find((w: Watchlist) => w.is_default);
        setActiveWatchlistId(defaultWatchlist?.id || response.data[0].id);
      }
    } catch (error) {
      console.error('Failed to fetch watchlists:', error);
    } finally {
      setLoading(false);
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
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Watchlist Created',
        message: `${response.data.name} has been created`,
      });
    } catch (error: any) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: error.response?.data?.detail || 'Failed to create watchlist',
      });
    }
  };

  const handleDeleteWatchlist = async (id: string) => {
    try {
      await api.markets.deleteWatchlist(id);
      removeWatchlist(id);
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Watchlist Deleted',
      });
    } catch (error) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: 'Failed to delete watchlist',
      });
    }
  };

  const activeWatchlist = watchlists.find((w) => w.id === activeWatchlistId);

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Watchlists</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-12 bg-muted animate-pulse rounded" />
            ))}
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card data-tour="watchlist">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
        <CardTitle>Watchlists</CardTitle>
        <Button
          variant="outline"
          size="sm"
          onClick={() => setCreating(true)}
        >
          <Plus className="h-4 w-4 mr-2" />
          New Watchlist
        </Button>
      </CardHeader>
      <CardContent>
        {/* Create new watchlist form */}
        {creating && (
          <div className="flex items-center gap-2 mb-4 p-3 rounded-lg border bg-muted/50">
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
        )}

        {/* Watchlist tabs */}
        {watchlists.length > 0 && (
          <div className="flex gap-2 mb-4 overflow-x-auto pb-2">
            {watchlists.map((watchlist) => (
              <Button
                key={watchlist.id}
                variant={activeWatchlistId === watchlist.id ? 'default' : 'outline'}
                size="sm"
                onClick={() => setActiveWatchlistId(watchlist.id)}
                className="flex-shrink-0"
              >
                {watchlist.is_default && <Star className="h-3 w-3 mr-1" />}
                {watchlist.name}
                <span className="ml-1 text-xs opacity-70">
                  ({watchlist.item_count})
                </span>
              </Button>
            ))}
          </div>
        )}

        {/* Active watchlist items */}
        {watchlists.length === 0 ? (
          <div className="text-center py-8 text-muted-foreground">
            <p>No watchlists yet.</p>
            <p className="text-sm mt-1">
              Create a watchlist to track your favorite stocks and funds.
            </p>
          </div>
        ) : activeWatchlist ? (
          <WatchlistCard
            watchlist={activeWatchlist}
            onDelete={() => handleDeleteWatchlist(activeWatchlist.id)}
            onRefresh={fetchWatchlists}
          />
        ) : null}

        {/* Link to full watchlists page */}
        <Button
          variant="link"
          className="w-full mt-4"
          onClick={() => router.push('/markets/watchlists')}
        >
          Manage All Watchlists
        </Button>
      </CardContent>
    </Card>
  );
}
