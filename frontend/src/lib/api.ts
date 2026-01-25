import axios, { AxiosInstance, AxiosError } from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';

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
    login: (email: string, password: string) =>
      axiosInstance.post('/auth/login', { email, password }),
    register: (data: { email: string; password: string; full_name: string }) =>
      axiosInstance.post('/auth/register', data),
    refresh: (refreshToken: string) =>
      axiosInstance.post('/auth/refresh', { refresh_token: refreshToken }),
    me: () => axiosInstance.get('/auth/me'),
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
    list: () => axiosInstance.get('/brokers/connections'),
    connect: (broker: string, redirectUrl?: string) =>
      axiosInstance.post('/brokers/connect', { broker, redirect_url: redirectUrl }),
    callback: (broker: string, code: string, state: string) =>
      axiosInstance.post('/brokers/callback', { broker, code, state }),
    disconnect: (connectionId: string) =>
      axiosInstance.delete(`/brokers/connections/${connectionId}`),
    syncHoldings: (connectionId: string, portfolioId: string) =>
      axiosInstance.post(`/brokers/sync/${connectionId}`, { portfolio_id: portfolioId }),
  },

  // Imports
  imports: {
    parseCSV: (file: File, format: string) => {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('format', format);
      return axiosInstance.post('/import/parse', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
    },
    importHoldings: (portfolioId: string, holdings: any[], replaceExisting: boolean) =>
      axiosInstance.post(`/import/holdings/${portfolioId}`, {
        holdings,
        replace_existing: replaceExisting,
      }),
  },

  // Preview and confirm import (used by import modal)
  previewImport: async (portfolioId: string, formData: FormData, format: string) => {
    formData.append('broker_format', format);
    const response = await axiosInstance.post(`/import/${portfolioId}/preview`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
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
    markRead: (ids: string[]) =>
      axiosInstance.post('/notifications/mark-read', { notification_ids: ids }),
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

  // Health check
  health: () => axiosInstance.get('/health'),
};

export default api;
