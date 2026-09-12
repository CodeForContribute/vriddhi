import axios, { AxiosInstance, AxiosError } from 'axios';

const getApiBaseUrl = (): string => {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (url) return url;

  // Fallback URL - used during build and development
  // In production, NEXT_PUBLIC_API_URL should be set at build time or runtime
  return 'http://localhost:8000/api/v1';
};

const API_BASE_URL = getApiBaseUrl();

/**
 * Create axios instance with default configuration
 */
const axiosInstance: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
axiosInstance.interceptors.request.use(
  (config) => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null;
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor for error handling
axiosInstance.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    if (error.response?.status === 401) {
      // Clear tokens and redirect to login
      if (typeof window !== 'undefined') {
        // Clear localStorage
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        localStorage.removeItem('isAuthenticated');

        // Clear cookies
        document.cookie = 'tensor_access_token=; path=/; max-age=0';
        document.cookie = 'tensor_refresh_token=; path=/; max-age=0';

        // Redirect to login with current path
        const currentPath = window.location.pathname;
        const loginUrl = currentPath !== '/login'
          ? `/login?redirect=${encodeURIComponent(currentPath)}`
          : '/login';
        window.location.href = loginUrl;
      }
    }
    return Promise.reject(error);
  }
);

/**
 * API client for backend endpoints
 */
export const api = {
  // Auth
  auth: {
    login: (email: string, password: string) => {
      const formData = new URLSearchParams();
      formData.append('username', email);
      formData.append('password', password);
      return axiosInstance.post('/auth/login', formData, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      });
    },
    register: (data: { email: string; password: string; full_name: string }) =>
      axiosInstance.post('/auth/register', data),
    refresh: (refreshToken: string) =>
      axiosInstance.post('/auth/refresh', { refresh_token: refreshToken }),
    logout: () => axiosInstance.post('/auth/logout'),
    me: () => axiosInstance.get('/auth/me'),
    getProfile: () => axiosInstance.get('/auth/profile'),
    updateProfile: (data: { full_name?: string; phone?: string; pan?: string; tax_slab?: string }) =>
      axiosInstance.put('/auth/profile', data),
  },

  // Portfolios
  portfolios: {
    list: () => axiosInstance.get('/portfolio/'),
    get: (id: string) => axiosInstance.get(`/portfolio/${id}`),
    create: (data: { name: string; description?: string; risk_tolerance?: string }) =>
      axiosInstance.post('/portfolio/', data),
    update: (id: string, data: { name?: string; description?: string }) =>
      axiosInstance.put(`/portfolio/${id}`, data),
    delete: (id: string) => axiosInstance.delete(`/portfolio/${id}`),
    getHoldings: (id: string) => axiosInstance.get(`/portfolio/${id}/holdings`),
    addHolding: (id: string, data: any) =>
      axiosInstance.post(`/portfolio/${id}/holdings/add`, data),
    deleteHolding: (portfolioId: string, holdingId: string) =>
      axiosInstance.delete(`/portfolio/${portfolioId}/holdings/${holdingId}`),
    getSummary: (id: string) => axiosInstance.get(`/portfolio/${id}/summary`),
    getHistory: (id: string, period: string = '1Y') =>
      axiosInstance.get(`/portfolio/${id}/history`, { params: { period } }),
  },

  // Tax
  tax: {
    getTaxLots: (portfolioId: string) =>
      axiosInstance.get(`/tax/lots/${portfolioId}`),
    getHarvestingOpportunities: (portfolioId: string) =>
      axiosInstance.get(`/tax/harvesting/${portfolioId}`),
    calculateTax: (portfolioId: string, fiscalYear?: string) =>
      axiosInstance.get(`/tax/calculate/${portfolioId}`, { params: { fiscal_year: fiscalYear } }),
    getScheduleCG: (portfolioId: string, fiscalYear: string) =>
      axiosInstance.get(`/tax/schedule-cg/${portfolioId}`, {
        params: { fiscal_year: fiscalYear },
        responseType: 'blob',
      }),
  },

  // Optimization
  optimization: {
    optimize: (portfolioId: string, params: any) =>
      axiosInstance.post(`/optimize/optimize/${portfolioId}`, params),
    getJob: (jobId: string) => axiosInstance.get(`/optimize/jobs/${jobId}`),
    backtest: (portfolioId: string, params: any) =>
      axiosInstance.post(`/optimize/backtest/${portfolioId}`, params),
  },

  // Risk
  risk: {
    getMetrics: (portfolioId: string) =>
      axiosInstance.get(`/risk/metrics/${portfolioId}`),
    getFactorExposures: (portfolioId: string) =>
      axiosInstance.get(`/risk/factors/${portfolioId}`),
    getRegime: () => axiosInstance.get('/risk/regime'),
    stressTest: (portfolioId: string, scenarios: string[]) =>
      axiosInstance.post(`/risk/stress-test/${portfolioId}`, { scenarios }),
    getCorrelation: (portfolioId: string) =>
      axiosInstance.get(`/risk/correlation/${portfolioId}`),
  },

  // Sync
  sync: {
    syncPrices: (portfolioId: string) =>
      axiosInstance.post(`/sync/prices/${portfolioId}`),
    syncCorporateActions: (portfolioId: string) =>
      axiosInstance.post(`/sync/corporate-actions/${portfolioId}`),
    getStatus: (portfolioId: string) =>
      axiosInstance.get(`/sync/status/${portfolioId}`),
    getProgress: (syncId: string) =>
      axiosInstance.get(`/sync/progress/${syncId}`),
  },

  // Brokers
  brokers: {
    list: () => axiosInstance.get('/brokers/'),
    getSmallcaseConfig: () => axiosInstance.get('/brokers/smallcase/config'),
    connect: (broker: string, redirectUrl?: string) => {
      // Groww uses API-based connection, not OAuth
      if (broker === 'groww') {
        return axiosInstance.post('/brokers/groww/connect');
      }
      return axiosInstance.post('/brokers/connect', { broker_type: broker, redirect_uri: redirectUrl });
    },
    callback: (broker: string, code: string, state: string) =>
      axiosInstance.post('/brokers/callback', { broker_type: broker, auth_code: code, state }),
    disconnect: (broker: string) =>
      axiosInstance.delete(`/brokers/${broker}`),
    syncHoldings: (broker: string, portfolioId: string) =>
      axiosInstance.post(`/brokers/${broker}/sync/${portfolioId}`),
    getHoldings: (broker: string) =>
      axiosInstance.get(`/brokers/${broker}/holdings`),
  },

  // Imports
  imports: {
    // Parse and import in one call. The two methods that used to live here
    // (/import/parse and /import/holdings/{id}) are not routes the backend
    // serves; the real ones are quick-import, or preview + confirm below.
    quickImport: async (
      portfolioId: string,
      formData: FormData,
      brokerFormat: string = 'auto_detect'
    ) => {
      const response = await axiosInstance.post(
        `/import/${portfolioId}/quick-import`,
        formData,
        {
          params: { broker_format: brokerFormat },
          headers: { 'Content-Type': 'multipart/form-data' },
        }
      );
      return response.data;
    },
  },

  // Preview and confirm import (used by import modal)
  previewImport: async (portfolioId: string, formData: FormData, format: string) => {
    // broker_format is a query parameter, not a form field. Sending it in the
    // body meant the API never saw the format the user picked and always fell
    // back to auto-detect.
    const response = await axiosInstance.post(
      `/import/${portfolioId}/preview?broker_format=${encodeURIComponent(format)}`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return response.data;
  },

  confirmImport: async (portfolioId: string, data: any) => {
    const response = await axiosInstance.post(`/import/${portfolioId}/confirm`, data);
    return response.data;
  },

  // Notifications
  notifications: {
    list: (page?: number, pageSize?: number) =>
      axiosInstance.get('/notifications/', { params: { page, page_size: pageSize } }),
    // The API marks notifications read one at a time (PUT /{id}/read); there
    // is no bulk /mark-read endpoint, which is why this silently did nothing.
    markRead: (ids: string[]) =>
      Promise.all(ids.map((id) => axiosInstance.put(`/notifications/${id}/read`))),
    markAllRead: () => axiosInstance.put('/notifications/read-all'),
    unreadCount: () => axiosInstance.get('/notifications/unread-count'),
    getPreferences: () => axiosInstance.get('/notifications/preferences'),
    updatePreferences: (prefs: any) =>
      axiosInstance.put('/notifications/preferences', prefs),
  },

  // Reports
  reports: {
    getPortfolioReport: (portfolioId: string, type: string, format: string = 'pdf') =>
      axiosInstance.get(`/reports/portfolio/${portfolioId}`, {
        params: { report_type: type, format },
        responseType: 'blob',
      }),
  },

  // Markets
  markets: {
    // Market status & overview
    getStatus: () => axiosInstance.get('/markets/status'),
    getIndices: () => axiosInstance.get('/markets/indices'),
    getTopMovers: (type: 'gainers' | 'losers' = 'gainers', index?: string, limit?: number) =>
      axiosInstance.get('/markets/top-movers', { params: { mover_type: type, index, limit } }),
    getFIIDII: (days?: number) =>
      axiosInstance.get('/markets/fii-dii', { params: { days } }),

    // Stocks
    listStocks: (params: { index?: string; sector?: string; market_cap?: string; page?: number; page_size?: number }) =>
      axiosInstance.get('/markets/stocks', { params }),
    searchStocks: (q: string, limit?: number) =>
      axiosInstance.get('/markets/stocks/search', { params: { q, limit } }),
    getStock: (symbol: string) =>
      axiosInstance.get(`/markets/stocks/${symbol}`),
    getStockQuote: (symbol: string) =>
      axiosInstance.get(`/markets/stocks/${symbol}/quote`),
    getStockHistorical: (symbol: string, params?: { from?: string; to?: string; period?: string }) =>
      axiosInstance.get(`/markets/stocks/${symbol}/historical`, { params }),

    // Mutual Funds
    listMutualFunds: (params: { category?: string; fund_house?: string; page?: number; page_size?: number }) =>
      axiosInstance.get('/markets/mutual-funds', { params }),
    searchMutualFunds: (q: string, limit?: number) =>
      axiosInstance.get('/markets/mutual-funds/search', { params: { q, limit } }),
    getMutualFund: (schemeCode: string) =>
      axiosInstance.get(`/markets/mutual-funds/${schemeCode}`),
    getMutualFundHistorical: (schemeCode: string, params?: { from?: string; to?: string; period?: string }) =>
      axiosInstance.get(`/markets/mutual-funds/${schemeCode}/historical`, { params }),

    // Watchlists
    listWatchlists: () => axiosInstance.get('/markets/watchlists'),
    createWatchlist: (data: { name: string; description?: string; is_default?: boolean }) =>
      axiosInstance.post('/markets/watchlists', data),
    getWatchlist: (id: string) => axiosInstance.get(`/markets/watchlists/${id}`),
    updateWatchlist: (id: string, data: { name?: string; description?: string; is_default?: boolean }) =>
      axiosInstance.put(`/markets/watchlists/${id}`, data),
    deleteWatchlist: (id: string) => axiosInstance.delete(`/markets/watchlists/${id}`),
    addWatchlistItem: (watchlistId: string, data: { symbol: string; item_type?: string; scheme_code?: string; notes?: string; alert_price_above?: number; alert_price_below?: number }) =>
      axiosInstance.post(`/markets/watchlists/${watchlistId}/items`, data),
    removeWatchlistItem: (watchlistId: string, itemId: string) =>
      axiosInstance.delete(`/markets/watchlists/${watchlistId}/items/${itemId}`),
  },

  // Health check
  health: () => axiosInstance.get('/health'),

  // Helper methods for components
  getPortfolio: async (portfolioId: string) => {
    // Fetch portfolio, holdings, and summary in parallel
    const [portfolioRes, holdingsRes, summaryRes] = await Promise.all([
      axiosInstance.get(`/portfolio/${portfolioId}`),
      axiosInstance.get(`/portfolio/${portfolioId}/holdings`),
      axiosInstance.get(`/portfolio/${portfolioId}/summary`),
    ]);

    const portfolio = portfolioRes.data;
    const holdings = holdingsRes.data || [];
    const summaryData = summaryRes.data;

    // Map holdings to expected frontend format
    const mappedHoldings = holdings.map((h: any) => ({
      id: h.security_id || h.id,
      symbol: h.symbol,
      name: h.name,
      quantity: parseFloat(h.quantity) || 0,
      average_price: parseFloat(h.average_cost) || 0,
      current_price: parseFloat(h.current_price) || 0,
      invested_value: (parseFloat(h.average_cost) || 0) * (parseFloat(h.quantity) || 0),
      current_value: parseFloat(h.current_value) || 0,
      unrealized_pnl: parseFloat(h.unrealized_gain) || 0,
      unrealized_pnl_percent: parseFloat(h.unrealized_gain_pct) || 0,
      weight: parseFloat(h.current_weight) || 0,
      day_change: parseFloat(h.day_change) || 0,
      day_change_percent: parseFloat(h.day_change_pct) || 0,
      is_ltcg_eligible: h.is_ltcg ?? (h.holding_days ? h.holding_days > 365 : false),
      holding_days: h.holding_days || 0,
    }));

    // Map summary to expected format
    const summary = {
      total_invested: parseFloat(summaryData?.total_cost) || 0,
      current_value: parseFloat(summaryData?.total_value) || 0,
      total_pnl: parseFloat(summaryData?.total_gain) || 0,
      total_pnl_percent: parseFloat(summaryData?.total_gain_pct) || 0,
      day_change: parseFloat(summaryData?.day_change) || 0,
      day_change_percent: parseFloat(summaryData?.day_change_pct) || 0,
      realized_pnl_ytd: parseFloat(summaryData?.realized_gain_ytd) || 0,
      cash_balance: parseFloat(summaryData?.cash_balance) || 0,
    };

    return {
      ...portfolio,
      holdings: mappedHoldings,
      summary,
    };
  },

  getPortfolioPerformance: async (portfolioId: string, period: string = '1M') => {
    const response = await axiosInstance.get(`/portfolio/${portfolioId}/performance`, {
      params: { period },
    });
    return response.data;
  },

  getPortfolioRisk: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/risk/metrics/${portfolioId}`);
    return response.data;
  },

  quickSync: async (portfolioId: string) => {
    const response = await axiosInstance.post(`/sync/quick/${portfolioId}`);
    return response.data;
  },

  fullSync: async (portfolioId: string, force: boolean = false) => {
    const response = await axiosInstance.post(`/sync/full/${portfolioId}?force=${force}`);
    return response.data;
  },

  getSyncStatus: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/sync/status/${portfolioId}`);
    return response.data;
  },

  getSyncResult: async (syncId: string) => {
    const response = await axiosInstance.get(`/sync/result/${syncId}`);
    return response.data;
  },

  getSyncProgress: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/sync/progress/${portfolioId}`);
    return response.data;
  },

  getSyncHistory: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/sync/history/${portfolioId}`);
    return response.data;
  },

  getCurrentRegime: async () => {
    const response = await axiosInstance.get('/risk/regime');
    return response.data;
  },

  getFactorExposures: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/risk/factors/${portfolioId}`);
    return response.data;
  },

  // /risk/stress-tests/{id} is not a route the backend serves; the real one
  // is /risk/portfolio/{id}/stress. This 404'd on every Risk page load.
  getStressTests: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/risk/portfolio/${portfolioId}/stress`);
    return response.data;
  },

  getUnrealizedGains: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/tax/unrealized-gains/${portfolioId}`);
    return response.data;
  },

  getTaxLots: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/tax/lots/${portfolioId}`);
    return response.data;
  },

  getHarvestingOpportunities: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/tax/harvesting/${portfolioId}`);
    return response.data;
  },

  getNearLTCG: async (portfolioId: string) => {
    const response = await axiosInstance.get(`/tax/near-ltcg/${portfolioId}`);
    return response.data;
  },

  // The route is /tax/portfolio/{id}/schedule-cg and the parameter is
  // financial_year in "2024-25" form. The flat alias this used does not
  // exist, so the download 404'd every time - and the caller quietly handed
  // the user a locally generated mock CSV instead.
  downloadScheduleCG: async (portfolioId: string, year: number) => {
    const financialYear = `${year}-${String((year + 1) % 100).padStart(2, '0')}`;
    const response = await axiosInstance.get(`/tax/portfolio/${portfolioId}/schedule-cg`, {
      params: { financial_year: financialYear },
      responseType: 'blob',
    });
    return response.data;
  },

  getNotifications: async (page: number = 1, pageSize: number = 20) => {
    const response = await axiosInstance.get('/notifications/', {
      params: { page, page_size: pageSize },
    });
    return response.data;
  },

  markNotificationsRead: async (ids: string[]) => {
    await Promise.all(ids.map((id) => axiosInstance.put(`/notifications/${id}/read`)));
    return { marked: ids.length };
  },

  markAllNotificationsRead: async () => {
    const response = await axiosInstance.put('/notifications/read-all');
    return response.data;
  },

  getUnreadNotificationCount: async () => {
    const response = await axiosInstance.get('/notifications/unread-count');
    return response.data;
  },

  startOptimization: async (portfolioId: string, params: any) => {
    const response = await axiosInstance.post('/optimize/', {
      portfolio_id: portfolioId,
      risk_aversion: params.risk_profile === 'conservative' ? 4 : params.risk_profile === 'aggressive' ? 1 : 2,
      tax_aware: params.tax_aware ?? true,
      regime_aware: params.regime_aware ?? true,
      ...params,
    });
    return response.data;
  },

  getOptimizationStatus: async (jobId: string) => {
    const response = await axiosInstance.get(`/optimize/${jobId}/status`);
    return response.data;
  },

  getOptimizationResult: async (jobId: string) => {
    const response = await axiosInstance.get(`/optimize/${jobId}/result`);
    return response.data;
  },

  getAlerts: async () => {
    const response = await axiosInstance.get('/alerts/');
    return response.data;
  },

  // Generic HTTP methods for direct endpoint access
  get: (url: string, config?: any) => axiosInstance.get(url, config),
  post: (url: string, data?: any, config?: any) => axiosInstance.post(url, data, config),
  put: (url: string, data?: any, config?: any) => axiosInstance.put(url, data, config),
  delete: (url: string, config?: any) => axiosInstance.delete(url, config),
};

export default api;
