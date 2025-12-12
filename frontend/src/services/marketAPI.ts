import api from './api';


// Market API service interfacing with the NSE-based backend
export const marketAPI = {
  // Get market indices (Nifty, Sensex, Bank Nifty, etc.)
  getMarketIndices: () => {
    return api.get('/market/indices');
  },

  // Get top gainers
  getTopGainers: (limit: number = 10) => {
    return api.get('/market/top-gainers', { params: { limit } });
  },

  // Get top losers
  getTopLosers: (limit: number = 10) => {
    return api.get('/market/top-losers', { params: { limit } });
  },

  // Get most active stocks
  getMostActive: (limit: number = 10) => {
    return api.get('/market/most-active', { params: { limit } });
  },

  // Get market news - Using NDTV Profit RSS feed
  getMarketNews: (limit?: number) => {
    return api.get('/market/news', { params: { limit } });
  },

  // Alias for compatibility
  getIndices: () => {
    return api.get('/market/indices');
  },

  // Get stock quote by symbol
  getStockQuote: (symbol: string) => {
    return api.get(`/market/stocks/${symbol}/quote`);
  },

  // Get stock historical data
  getHistoricalData: (symbol: string, period: string = '30d') => {
    return api.get(`/market/historical/${symbol}`, { params: { period } });
  },

  // Search stocks
  searchStocks: (query: string) => {
    return api.get('/market/search', { params: { q: query } });
  },

  // Get market depth
  getMarketDepth: (symbol: string) => {
    return api.get(`/market/depth/${symbol}`);
  },

  // Get sector performance
  getSectorPerformance: () => {
    return api.get('/market/sectors');
  },

  // Market Status
  getMarketStatus: () => {
    return api.get('/market/status');
  }
};

// Mock data for development (will be replaced with real API calls)
export const mockMarketData = {
  getIndices: () => Promise.resolve({
    data: [
      { symbol: 'NSE:NIFTY 50', name: 'NIFTY 50', price: 19845.35, change: 125.80, changePercent: 0.64 },
      { symbol: 'BSE:SENSEX', name: 'SENSEX', price: 65832.40, change: 420.15, changePercent: 0.64 },
      { symbol: 'NSE:NIFTY BANK', name: 'BANK NIFTY', price: 44520.80, change: 180.25, changePercent: 0.41 },
    ]
  }),

  getTopGainers: () => Promise.resolve({
    data: [
      { symbol: 'NSE:TCS', name: 'Tata Consultancy Services', price: 3542.80, change: 85.20, changePercent: 2.46 },
      { symbol: 'NSE:INFY', name: 'Infosys', price: 1458.60, change: 28.40, changePercent: 1.98 },
      { symbol: 'NSE:HDFCBANK', name: 'HDFC Bank', price: 1685.40, change: 22.15, changePercent: 1.33 },
    ]
  }),

  getTopLosers: () => Promise.resolve({
    data: [
      { symbol: 'NSE:RELIANCE', name: 'Reliance Industries', price: 2542.30, change: -45.60, changePercent: -1.76 },
      { symbol: 'NSE:TATAMOTORS', name: 'Tata Motors', price: 685.20, change: -12.80, changePercent: -1.84 },
      { symbol: 'NSE:BHARTIARTL', name: 'Bharti Airtel', price: 945.60, change: -15.20, changePercent: -1.58 },
    ]
  }),

  getMostActive: () => Promise.resolve({
    data: [
      { symbol: 'NSE:RELIANCE', name: 'Reliance Industries', price: 2542.30, volume: 12542000, change: -45.60, changePercent: -1.76 },
      { symbol: 'NSE:TCS', name: 'Tata Consultancy Services', price: 3542.80, volume: 8956000, change: 85.20, changePercent: 2.46 },
      { symbol: 'NSE:INFY', name: 'Infosys', price: 1458.60, volume: 7823000, change: 28.40, changePercent: 1.98 },
    ]
  }),
};
