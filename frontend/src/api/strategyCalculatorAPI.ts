// Strategy Calculator API Client
// Consumes Python backend APIs for option strategy calculations

import api from '../services/api';

export interface StrategyLeg {
  action: 'buy' | 'sell';
  type: 'call' | 'put';
  strike: number;
  premium: number;
  quantity: number;
}

export interface PayoffResponse {
  prices: number[];
  pnl: number[];
  pnl_today?: number[]; // Theoretical PnL at T=Now
  sd_levels?: Record<string, number>; // SD price levels: {'-2σ': price, '-1σ': price, ...}
  max_profit: number | string; // Can be "Unlimited"
  max_loss: number | string; // Can be "Unlimited"
  breakeven_points: number[];
  net_cost: number;
  required_margin: number;
  margin_breakdown?: {
    final_margin: number;
    overall_margin: number;
    hedge_benefit: number;
  };
  pop?: number;
}

export interface LegGreeks {
  strike: number;
  type: string;
  action: string;
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
}

export interface GreeksResponse {
  total_delta: number;
  total_gamma: number;
  total_theta: number;
  total_vega: number;
  legs: LegGreeks[];
}

export const strategyCalculatorAPI = {
  /**
   * Build complete strategy using Python backend.
   * Backend handles strike selection, premium lookup, and payoff calculation.
   */
  buildStrategy: async (
    strategyType: string,
    spot: number,
    optionChain: any[],
    step: number = 50,
    distance: number = 4,
    iv: number = 0.15,
    daysToExpiry: number = 1,
    lotSize: number = 1
  ): Promise<{
    legs: StrategyLeg[];
    payoff: { prices: number[]; pnl: number[]; pnl_today?: number[]; sd_levels?: Record<string, number> };
    summary: {
      max_profit: number | string;
      max_loss: number | string;
      breakeven_points: number[];
      net_cost: number;
      required_margin: number;
    };
    metadata: any;
  }> => {
    const response = await api.post('/strategy/build-strategy', {
      strategy_type: strategyType,
      spot,
      option_chain: optionChain,
      step,
      distance,
      iv,
      days_to_expiry: daysToExpiry,
      lot_size: lotSize
    });
    return response.data;
  },

  /**
   * Calculate payoff chart data using Python backend (Black-Scholes)
   */
  calculatePayoff: async (legs: StrategyLeg[], spot: number, iv: number = 0.15, daysToExpiry: number = 1, lotSize: number = 1): Promise<PayoffResponse> => {
    const response = await api.post('/strategy/calculate-payoff', {
      legs,
      spot,
      iv,
      days_to_expiry: daysToExpiry,
      lot_size: lotSize
    });
    return response.data as PayoffResponse;
  },

  /**
   * Calculate Greeks for strategy using py_vollib
   */
  calculateGreeks: async (
    legs: StrategyLeg[],
    spot: number,
    timeToExpiry: number, // in years (30 days = 30/365 = 0.0833)
    impliedVolatility: number, // as decimal (15% = 0.15)
    riskFreeRate: number = 0.05,
    lotSize: number = 1
  ): Promise<GreeksResponse> => {
    const response = await api.post('/strategy/calculate-greeks', {
      legs,
      spot,
      time_to_expiry: timeToExpiry,
      implied_volatility: impliedVolatility,
      risk_free_rate: riskFreeRate,
      lot_size: lotSize
    });
    return response.data as GreeksResponse;
  },

  /**
   * Calculate theoretical fair value using Black-Scholes
   */
  calculateFairValue: async (
    spot: number,
    strike: number,
    timeToExpiry: number,
    impliedVolatility: number,
    optionType: 'call' | 'put',
    riskFreeRate: number = 0.05
  ): Promise<{ fair_value: number }> => {
    const response = await api.post('/strategy/fair-value', {
      spot,
      strike,
      time_to_expiry: timeToExpiry,
      implied_volatility: impliedVolatility,
      option_type: optionType,
      risk_free_rate: riskFreeRate
    });
    return response.data as { fair_value: number };
  }
};
