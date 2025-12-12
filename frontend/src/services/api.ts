import axios from 'axios';
import { logApiCall } from '../utils/apiLogger';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1';
const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000';

export const getImageUrl = (imagePath: string) => {
  if (!imagePath) return '';
  // If the path already starts with /, just prepend the base URL
  if (imagePath.startsWith('/')) {
    return `${BASE_URL}${imagePath}`;
  }
  // Otherwise, assume it's a relative path
  return `${BASE_URL}/${imagePath}`;
};

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true, // Important for cookie-based authentication
});

// Add token to requests
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  // Log API calls
  if (config.url) {
    logApiCall(config.url);
  }

  return config;
});

// Handle response errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Don't redirect on 401 for login endpoint - let the login component handle it
    const isLoginEndpoint = error.config?.url?.includes('/auth/login');

    if (error.response?.status === 401 && !isLoginEndpoint) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// Auth APIs
export const authAPI = {
  login: (email: string, password: string) =>
    api.post('/auth/login', { email, password }),
  signup: (data: { email: string; password: string; full_name: string; username: string }) =>
    api.post('/auth/register', data),
  logout: () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user');
  },
};

// Stock APIs
export const stockAPI = {
  search: (query: string) =>
    api.get('/market/search', { params: { q: query } }),
  getQuote: (symbol: string) =>
    api.get(`/market/quote/${symbol}`),
  getHistorical: (symbol: string, period: string = '1d') =>
    api.get(`/market/historical/${symbol}`, { params: { period } }),
};

// Options APIs
export const optionsAPI = {
  search: (query: string) =>
    api.get('/options/search', { params: { q: query } }),
  getChain: (symbol: string, expiry: string) =>
    api.get(`/options/chain/${symbol}/${expiry}`),
};

// Watchlist APIs
export const watchlistAPI = {
  getAll: () => api.get('/watchlist'),
  get: () => api.get('/watchlist'),
  create: (data: { name: string; symbols: string[] }) =>
    api.put('/watchlist', data),  // Use PUT for updating entire watchlist
  add: (symbol: string) =>
    api.post('/watchlist', { symbol }),  // Add single symbol
  remove: (symbol: string) =>
    api.delete(`/watchlist/${symbol}`),
  check: (symbol: string) =>
    api.get(`/watchlist/check/${symbol}`),
};

// Positions APIs - ✅ SIMPLIFIED & OPTIMIZED
export const positionsAPI = {
  getAll: () => api.get('/positions'),  // ← NEW: Simpler endpoint
  getOpen: () => api.get('/positions'),  // ← OPTIMIZED: Same as getAll
  getClosed: () => api.get('/positions/closed'),
  getSummary: () => api.get('/positions/summary'),
  getTradeHistory: () => api.get('/positions/trade-history'),
  getPositionDetails: (positionId: string) => api.get(`/positions/${positionId}`),
  squareOff: (positionId: string) => api.post(`/positions/${positionId}/square-off`),
  convertPositionType: (positionId: string, productType: string) =>
    api.put(`/positions/${positionId}/convert`, { product_type: productType }),
  getBySymbol: (symbol: string) => api.get(`/positions/${symbol}`),
  closePosition: (positionId: string) => api.post(`/positions/${positionId}/close`),
};

// Orders APIs - ✅ SIMPLIFIED & OPTIMIZED
export const ordersAPI = {
  // Core order operations
  create: (data: {
    symbol: string;
    order_side: 'BUY' | 'SELL';
    quantity: number;
    order_type: 'MARKET' | 'LIMIT' | 'STOP_LOSS' | 'STOP_LIMIT';
    price?: number;
    trigger_price?: number;
    product_type?: 'DELIVERY' | 'INTRADAY' | 'MARGIN' | 'COVERAGE' | 'OPTIONS';
    validity?: 'DAY' | 'GTC' | 'IOC' | 'FOK';
    exchange?: string;
    segment?: string;
    instrument_type?: 'STOCK' | 'OPTIONS' | 'FUTURES';
    notes?: string;
    strike_price?: number;
    expiry_date?: string;
    option_type?: 'CE' | 'PE';
    lot_size?: number;
    contract_code?: string;
    contract_month?: string;
  }) => api.post('/orders', data),

  // Order book and history - ✅ OPTIMIZED
  getAll: () => api.get('/orders'),  // ← Fast endpoint
  getOrderBook: () => api.get('/orders'),
  getActive: () => api.get('/orders'),  // ← Same as getAll now
  getOpen: () => api.get('/orders'),  // ← Same endpoint
  getHistory: (limit?: number) => api.get('/orders', { params: { limit } }),
  getClosed: () => api.get('/orders/history'),
  getStatus: () => api.get('/orders/status'),

  // Order details
  getOrderDetails: (orderId: number) => api.get(`/orders/${orderId}`),

  // Order management
  cancel: (orderId: number, reason?: string) =>
    api.post(`/orders/${orderId}/cancel`, { reason }),
  modify: (orderId: number, modifications: any) =>
    api.put(`/orders/${orderId}/modify`, modifications),

  // Order validation
  validate: (orderData: any) => api.post('/orders/validate', orderData),

  // Market data for orders
  getMarketData: (symbol: string, exchange?: string) =>
    api.get('/orders/public/market-data', { params: { symbol, exchange } }),
};

// Portfolio APIs
export const portfolioAPI = {
  getSummary: () => api.get('/portfolio/summary'),
  getHoldings: () => api.get('/portfolio/holdings'),
  getPerformance: () => api.get('/portfolio/performance'),
  resetPortfolio: (start_balance?: number) => api.post('/portfolio/reset', { start_balance }),
  updateBalance: (balance: number) => api.post('/portfolio/update-balance', { balance }),
};

// Market APIs
export const marketAPI = {
  getIndices: () => api.get('/market/indices'),
  getInstruments: (exchange?: string) => api.get('/market/instruments', { params: { exchange } }),
  getStocks: (page?: number, limit?: number, sector?: string) =>
    api.get('/market/stocks', { params: { page, limit, sector } }),
  getStock: (symbol: string) => api.get(`/market/stocks/${symbol}`),
  getStockQuote: (symbol: string) => api.get(`/market/stocks/${symbol}/quote`),
  getComparison: (symbols: string[]) => api.post('/market/comparison', { symbols }),
  getIntraday: (symbol: string) => api.get(`/market/intraday/${symbol}`),
  getMarketStatus: () => api.get('/market/status'),

  // Top gainers and losers
  getTopGainers: (limit?: number) => api.get('/market/top-gainers', { params: { limit } }),
  getTopLosers: (limit?: number) => api.get('/market/top-losers', { params: { limit } }),

  // NSE specific gainers and losers
  getNSEGainers: (limit?: number) => api.get('/market/nse/gainers', { params: { limit } }),
  getNSELosers: (limit?: number) => api.get('/market/nse/losers', { params: { limit } }),

  // Additional market data methods
  getMarketIndices: () => api.get('/market/indices'),
  getMostActive: (limit?: number) => api.get('/market/most-active', { params: { limit } }),
  getMarketNews: (limit?: number) => api.get('/market/news', { params: { limit } }),
};

// Instruments APIs
export const instrumentsAPI = {
  sync: (batchSize: number = 1000) =>
    api.post('/instruments/sync', { batch_size: batchSize }),
  search: (query: string, limit: number = 20, offset: number = 0) =>
    api.get('/instruments/search', { params: { q: query, limit, offset } }),
  publicSearch: (query: string, limit: number = 10, offset: number = 0) =>
    api.get('/instruments/public/search', { params: { q: query, limit, offset } }),
  getBySymbol: (symbol: string) =>
    api.get(`/instruments/public/symbol/${symbol}`), // Use public endpoint
  getBySecurityId: (securityId: number) =>
    api.get(`/instruments/security-id/${securityId}`),
  getStats: () => api.get('/instruments/stats'),
  getSyncStatus: () => api.get('/instruments/sync-status'),
};

// Account APIs
export const accountAPI = {
  getProfile: () => api.get('/auth/profile'),
  updateProfile: (data: any) =>
    api.put('/auth/profile', data),
  uploadAvatar: (file: File) => {
    const formData = new FormData();
    formData.append('avatar', file);
    return api.post('/auth/upload-avatar', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  },
  getBalance: () => api.get('/portfolio/summary'),
};

export default api;
