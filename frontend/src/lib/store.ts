import { create } from 'zustand';
import { persist } from 'zustand/middleware';

// User types
interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
}

// Auth store
interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  setAuth: (user: User, accessToken: string, refreshToken: string) => void;
  clearAuth: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      setAuth: (user, accessToken, refreshToken) =>
        set({
          user,
          accessToken,
          refreshToken,
          isAuthenticated: true,
        }),
      clearAuth: () =>
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
        }),
    }),
    {
      name: 'auth-storage',
    }
  )
);

// Portfolio types
interface Portfolio {
  id: string;
  name: string;
  description?: string;
  risk_tolerance: string;
  is_active: boolean;
}

// Portfolio store
interface PortfolioState {
  portfolios: Portfolio[];
  selectedPortfolioId: string | null;
  isLoading: boolean;
  setPortfolios: (portfolios: Portfolio[]) => void;
  setSelectedPortfolio: (id: string | null) => void;
  addPortfolio: (portfolio: Portfolio) => void;
  updatePortfolio: (id: string, updates: Partial<Portfolio>) => void;
  removePortfolio: (id: string) => void;
  setLoading: (loading: boolean) => void;
}

export const usePortfolioStore = create<PortfolioState>()(
  persist(
    (set) => ({
      portfolios: [],
      selectedPortfolioId: null,
      isLoading: false,
      setPortfolios: (portfolios) => set({ portfolios }),
      setSelectedPortfolio: (id) => set({ selectedPortfolioId: id }),
      addPortfolio: (portfolio) =>
        set((state) => ({ portfolios: [...state.portfolios, portfolio] })),
      updatePortfolio: (id, updates) =>
        set((state) => ({
          portfolios: state.portfolios.map((p) =>
            p.id === id ? { ...p, ...updates } : p
          ),
        })),
      removePortfolio: (id) =>
        set((state) => ({
          portfolios: state.portfolios.filter((p) => p.id !== id),
          selectedPortfolioId:
            state.selectedPortfolioId === id ? null : state.selectedPortfolioId,
        })),
      setLoading: (loading) => set({ isLoading: loading }),
    }),
    {
      name: 'portfolio-storage',
    }
  )
);

// UI store
interface UIState {
  sidebarOpen: boolean;
  theme: 'light' | 'dark' | 'system';
  notifications: Notification[];
  toggleSidebar: () => void;
  setSidebarOpen: (open: boolean) => void;
  setTheme: (theme: 'light' | 'dark' | 'system') => void;
  addNotification: (notification: Notification) => void;
  removeNotification: (id: string) => void;
  clearNotifications: () => void;
}

interface Notification {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message?: string;
  duration?: number;
}

export const useUIStore = create<UIState>()(
  persist(
    (set) => ({
      sidebarOpen: true,
      theme: 'system',
      notifications: [],
      toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
      setSidebarOpen: (open) => set({ sidebarOpen: open }),
      setTheme: (theme) => set({ theme }),
      addNotification: (notification) =>
        set((state) => ({
          notifications: [...state.notifications, notification],
        })),
      removeNotification: (id) =>
        set((state) => ({
          notifications: state.notifications.filter((n) => n.id !== id),
        })),
      clearNotifications: () => set({ notifications: [] }),
    }),
    {
      name: 'ui-storage',
      partialize: (state) => ({ theme: state.theme, sidebarOpen: state.sidebarOpen }),
    }
  )
);

// Sync status store
interface SyncState {
  isSyncing: boolean;
  lastSyncTime: string | null;
  syncProgress: number;
  syncError: string | null;
  setSyncing: (syncing: boolean) => void;
  setLastSyncTime: (time: string | null) => void;
  setSyncProgress: (progress: number) => void;
  setSyncError: (error: string | null) => void;
}

export const useSyncStore = create<SyncState>()((set) => ({
  isSyncing: false,
  lastSyncTime: null,
  syncProgress: 0,
  syncError: null,
  setSyncing: (syncing) => set({ isSyncing: syncing }),
  setLastSyncTime: (time) => set({ lastSyncTime: time }),
  setSyncProgress: (progress) => set({ syncProgress: progress }),
  setSyncError: (error) => set({ syncError: error }),
}));

// Watchlist types
interface WatchlistItem {
  id: string;
  symbol: string;
  item_type: string;
  name?: string;
  last_price?: number;
  change?: number;
  change_percent?: number;
}

export interface Watchlist {
  id: string;
  name: string;
  description?: string;
  is_default: boolean;
  item_count: number;
  created_at?: string;
  items?: WatchlistItem[];
}


// Markets store
interface MarketsState {
  // Watchlist state
  watchlists: Watchlist[];
  activeWatchlistId: string | null;
  // View state
  selectedIndex: string;
  chartTimeframe: '1D' | '1W' | '1M' | '3M' | '6M' | '1Y' | '5Y' | 'MAX';
  activeTab: 'stocks' | 'mutual-funds' | 'watchlists';
  // Loading state
  isLoading: boolean;
  // Actions
  setWatchlists: (watchlists: Watchlist[]) => void;
  addWatchlist: (watchlist: Watchlist) => void;
  updateWatchlist: (id: string, updates: Partial<Watchlist>) => void;
  removeWatchlist: (id: string) => void;
  setActiveWatchlistId: (id: string | null) => void;
  setSelectedIndex: (index: string) => void;
  setChartTimeframe: (timeframe: '1D' | '1W' | '1M' | '3M' | '6M' | '1Y' | '5Y' | 'MAX') => void;
  setActiveTab: (tab: 'stocks' | 'mutual-funds' | 'watchlists') => void;
  setLoading: (loading: boolean) => void;
}

export const useMarketsStore = create<MarketsState>()(
  persist(
    (set) => ({
      watchlists: [],
      activeWatchlistId: null,
      selectedIndex: 'NIFTY50',
      chartTimeframe: '1M',
      activeTab: 'stocks',
      isLoading: false,
      setWatchlists: (watchlists) => set({ watchlists }),
      addWatchlist: (watchlist) =>
        set((state) => ({ watchlists: [...state.watchlists, watchlist] })),
      updateWatchlist: (id, updates) =>
        set((state) => ({
          watchlists: state.watchlists.map((w) =>
            w.id === id ? { ...w, ...updates } : w
          ),
        })),
      removeWatchlist: (id) =>
        set((state) => ({
          watchlists: state.watchlists.filter((w) => w.id !== id),
          activeWatchlistId:
            state.activeWatchlistId === id ? null : state.activeWatchlistId,
        })),
      setActiveWatchlistId: (id) => set({ activeWatchlistId: id }),
      setSelectedIndex: (index) => set({ selectedIndex: index }),
      setChartTimeframe: (timeframe) => set({ chartTimeframe: timeframe }),
      setActiveTab: (tab) => set({ activeTab: tab }),
      setLoading: (loading) => set({ isLoading: loading }),
    }),
    {
      name: 'markets-storage',
      partialize: (state) => ({
        activeWatchlistId: state.activeWatchlistId,
        selectedIndex: state.selectedIndex,
        chartTimeframe: state.chartTimeframe,
        activeTab: state.activeTab,
      }),
    }
  )
);
