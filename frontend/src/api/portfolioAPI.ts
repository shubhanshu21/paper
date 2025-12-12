import api from '../services/api';

export interface PortfolioSummary {
  totalValue: number;
  totalCost: number;
  totalGainLoss: number;
  totalGainLossPercent: number;
  cash: number;
  holdingsCount: number;
}

export const portfolioAPI = {
  getSummary: async (portfolioId?: string): Promise<PortfolioSummary> => {
    const params = portfolioId ? { portfolio_id: portfolioId } : {};
    const response = await api.get('/portfolio/summary', { params });
    return response.data;
  },
};
