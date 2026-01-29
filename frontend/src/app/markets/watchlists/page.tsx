'use client';

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { api } from '@/lib/api';
import { useMarketsStore, useUIStore } from '@/lib/store';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { WatchlistCard } from '@/components/markets';
import {
  ArrowLeft,
  Plus,
  Star,
  Edit2,
  Trash2,
  MoreVertical,
  Check,
  X,
} from 'lucide-react';
import { cn } from '@/lib/utils';

interface Watchlist {
  id: string;
  name: string;
  description?: string;
  is_default: boolean;
  item_count: number;
  items: any[];
  created_at: string;
  updated_at: string;
}

export default function WatchlistsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const editId = searchParams.get('edit');
  const { addNotification } = useUIStore();
  const { watchlists, setWatchlists, removeWatchlist, updateWatchlist } =
    useMarketsStore();
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newWatchlistName, setNewWatchlistName] = useState('');
  const [newWatchlistDescription, setNewWatchlistDescription] = useState('');
  const [editingId, setEditingId] = useState<string | null>(editId);
  const [editName, setEditName] = useState('');
  const [editDescription, setEditDescription] = useState('');

  useEffect(() => {
    fetchWatchlists();
  }, []);

  useEffect(() => {
    if (editId) {
      const watchlist = watchlists.find((w) => w.id === editId);
      if (watchlist) {
        setEditingId(editId);
        setEditName(watchlist.name);
        setEditDescription(watchlist.description || '');
      }
    }
  }, [editId, watchlists]);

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

  const handleCreateWatchlist = async () => {
    if (!newWatchlistName.trim()) return;

    try {
      const response = await api.markets.createWatchlist({
        name: newWatchlistName.trim(),
        description: newWatchlistDescription.trim() || undefined,
        is_default: watchlists.length === 0,
      });
      setWatchlists([...watchlists, response.data]);
      setNewWatchlistName('');
      setNewWatchlistDescription('');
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

  const handleUpdateWatchlist = async (id: string) => {
    if (!editName.trim()) return;

    try {
      const response = await api.markets.updateWatchlist(id, {
        name: editName.trim(),
        description: editDescription.trim() || undefined,
      });
      updateWatchlist(id, response.data);
      setEditingId(null);
      router.replace('/markets/watchlists');
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Watchlist Updated',
      });
    } catch (error: any) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: error.response?.data?.detail || 'Failed to update watchlist',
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

  const handleSetDefault = async (id: string) => {
    try {
      await api.markets.updateWatchlist(id, { is_default: true });
      fetchWatchlists();
      addNotification({
        id: Date.now().toString(),
        type: 'success',
        title: 'Default Watchlist Updated',
      });
    } catch (error) {
      addNotification({
        id: Date.now().toString(),
        type: 'error',
        title: 'Error',
        message: 'Failed to set default watchlist',
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.push('/markets')}
            className="mb-2 -ml-2"
          >
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back to Markets
          </Button>
          <h1 className="text-2xl font-bold">Manage Watchlists</h1>
          <p className="text-muted-foreground">
            Create and organize your watchlists
          </p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <Plus className="h-4 w-4 mr-2" />
          New Watchlist
        </Button>
      </div>

      {/* Create New Watchlist Form */}
      {creating && (
        <Card>
          <CardHeader>
            <CardTitle>Create New Watchlist</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label className="text-sm font-medium">Name</label>
              <input
                type="text"
                value={newWatchlistName}
                onChange={(e) => setNewWatchlistName(e.target.value)}
                placeholder="My Watchlist"
                className="w-full mt-1 px-3 py-2 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20"
                autoFocus
              />
            </div>
            <div>
              <label className="text-sm font-medium">Description (optional)</label>
              <input
                type="text"
                value={newWatchlistDescription}
                onChange={(e) => setNewWatchlistDescription(e.target.value)}
                placeholder="Stocks to watch..."
                className="w-full mt-1 px-3 py-2 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20"
              />
            </div>
            <div className="flex gap-2">
              <Button onClick={handleCreateWatchlist}>Create Watchlist</Button>
              <Button
                variant="outline"
                onClick={() => {
                  setCreating(false);
                  setNewWatchlistName('');
                  setNewWatchlistDescription('');
                }}
              >
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Watchlist List */}
      {loading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-32 bg-muted animate-pulse rounded-lg" />
          ))}
        </div>
      ) : watchlists.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <Star className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <p className="text-lg font-medium">No Watchlists Yet</p>
            <p className="text-muted-foreground mb-4">
              Create your first watchlist to start tracking stocks and mutual funds.
            </p>
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4 mr-2" />
              Create Watchlist
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {watchlists.map((watchlist) => (
            <Card key={watchlist.id}>
              {editingId === watchlist.id ? (
                <CardContent className="py-4 space-y-4">
                  <div>
                    <label className="text-sm font-medium">Name</label>
                    <input
                      type="text"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      className="w-full mt-1 px-3 py-2 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20"
                      autoFocus
                    />
                  </div>
                  <div>
                    <label className="text-sm font-medium">Description</label>
                    <input
                      type="text"
                      value={editDescription}
                      onChange={(e) => setEditDescription(e.target.value)}
                      className="w-full mt-1 px-3 py-2 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary/20"
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      onClick={() => handleUpdateWatchlist(watchlist.id)}
                    >
                      <Check className="h-4 w-4 mr-1" />
                      Save
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setEditingId(null);
                        router.replace('/markets/watchlists');
                      }}
                    >
                      <X className="h-4 w-4 mr-1" />
                      Cancel
                    </Button>
                  </div>
                </CardContent>
              ) : (
                <CardContent className="py-4">
                  <div className="flex items-start justify-between mb-4">
                    <div>
                      <div className="flex items-center gap-2">
                        {watchlist.is_default && (
                          <Star className="h-4 w-4 text-yellow-500 fill-current" />
                        )}
                        <h3 className="font-semibold">{watchlist.name}</h3>
                        <span className="text-sm text-muted-foreground">
                          ({watchlist.item_count} items)
                        </span>
                      </div>
                      {watchlist.description && (
                        <p className="text-sm text-muted-foreground mt-1">
                          {watchlist.description}
                        </p>
                      )}
                      {watchlist.created_at && (
                        <p className="text-xs text-muted-foreground mt-2">
                          Created{' '}
                          {new Date(watchlist.created_at).toLocaleDateString('en-IN')}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      {!watchlist.is_default && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleSetDefault(watchlist.id)}
                        >
                          <Star className="h-4 w-4 mr-1" />
                          Set Default
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={() => {
                          setEditingId(watchlist.id);
                          setEditName(watchlist.name);
                          setEditDescription(watchlist.description || '');
                        }}
                      >
                        <Edit2 className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="text-red-600 hover:text-red-700 hover:bg-red-50"
                        onClick={() => handleDeleteWatchlist(watchlist.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                  <WatchlistCard
                    watchlist={watchlist}
                    onDelete={() => handleDeleteWatchlist(watchlist.id)}
                    onRefresh={fetchWatchlists}
                  />
                </CardContent>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
