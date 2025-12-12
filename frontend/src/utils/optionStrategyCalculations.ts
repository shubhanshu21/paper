// Options Strategy Calculations Module
// Implements payoff calculations for various options strategies

export interface OptionLeg {
  type: 'call' | 'put';
  strike: number;
  premium: number;
  quantity: number;
  action: 'buy' | 'sell';
  expiry?: string; // Optional expiry date
  greeks?: {
    delta: number;
    gamma: number;
    theta: number;
    vega: number;
    rho: number;
  };
}

export interface StrategyPayoffPoint {
  price: number;
  payoff: number;
  payoffToday?: number; // Theoretical PnL at T=Now
}

export interface StrategySummary {
  maxProfit: number;
  maxLoss: number;
  breakEvenPoints: number[];
  netCost: number;
  strategy: string;
  requiredMargin?: number; // Estimated margin requirement from backend
  marginBreakdown?: {
    final_margin: number;
    overall_margin: number;
    hedge_benefit: number;
  };
}

export interface StrategyDefinition {
  name: string;
  description: string;
  legs: OptionLeg[];
  marketOutlook: 'bullish' | 'bearish' | 'neutral' | 'volatile';
}

// Base option payoff calculation
export const calculateOptionPayoff = (
  type: 'call' | 'put',
  strike: number,
  premium: number,
  underlyingPrice: number,
  action: 'buy' | 'sell'
): number => {
  const multiplier = action === 'buy' ? 1 : -1;

  if (type === 'call') {
    const intrinsicValue = Math.max(0, underlyingPrice - strike);
    return multiplier * (intrinsicValue - premium);
  } else {
    const intrinsicValue = Math.max(0, strike - underlyingPrice);
    return multiplier * (intrinsicValue - premium);
  }
};

// Calculate strategy payoff across price range
export const calculateStrategyPayoff = (
  legs: OptionLeg[],
  priceRange: { min: number; max: number; step: number }
): StrategyPayoffPoint[] => {
  const points: StrategyPayoffPoint[] = [];

  for (let price = priceRange.min; price <= priceRange.max; price += priceRange.step) {
    let totalPayoff = 0;

    for (const leg of legs) {
      const legPayoff = calculateOptionPayoff(
        leg.type,
        leg.strike,
        leg.premium,
        price,
        leg.action
      );
      totalPayoff += legPayoff * leg.quantity;
    }

    points.push({ price, payoff: totalPayoff });
  }

  return points;
};

// Calculate strategy summary
export const calculateStrategySummary = (
  legs: OptionLeg[],
  payoffPoints: StrategyPayoffPoint[]
): StrategySummary => {
  const payoffs = payoffPoints.map(p => p.payoff);
  const maxProfit = Math.max(...payoffs);
  const maxLoss = Math.min(...payoffs);

  // Calculate net cost (premium paid/received)
  const netCost = legs.reduce((total, leg) => {
    const cost = leg.premium * leg.quantity;
    return total + (leg.action === 'buy' ? -cost : cost);
  }, 0);

  // Calculate Estimated Margin
  // Heuristic:
  // - Uncovered Sell: ~100,000 INR per lot
  // - Covered Sell (Spread): ~25,000 INR per lot
  let sellQty = 0;
  let buyQty = 0;

  legs.forEach(leg => {
    if (leg.action === 'sell') sellQty += leg.quantity;
    if (leg.action === 'buy') buyQty += leg.quantity;
  });

  const uncoveredSells = Math.max(0, sellQty - buyQty);
  const coveredSells = sellQty - uncoveredSells;

  // Basic margin estimation
  const requiredMargin = (uncoveredSells * 100000) + (coveredSells * 25000);

  // Find break-even points
  const breakEvenPoints: number[] = [];
  for (let i = 1; i < payoffPoints.length; i++) {
    const prev = payoffPoints[i - 1];
    const curr = payoffPoints[i];

    // Check if payoff crosses zero (or touches zero from non-zero)
    // IMPORTANT: Ignore flat lines where payoff doesn't change (e.g., 0 to 0) to avoid duplicate BE points
    if (prev.payoff !== curr.payoff &&
      ((prev.payoff <= 0 && curr.payoff >= 0) || (prev.payoff >= 0 && curr.payoff <= 0))) {
      // Linear interpolation to find exact break-even
      const denominator = Math.abs(prev.payoff) + Math.abs(curr.payoff);
      if (denominator === 0) {
        continue;
      }
      const ratio = Math.abs(prev.payoff) / denominator;
      const breakEvenPrice = prev.price + ratio * (curr.price - prev.price);
      breakEvenPoints.push(Math.round(breakEvenPrice * 100) / 100);
    }
  }

  return {
    maxProfit,
    maxLoss,
    breakEvenPoints,
    netCost,
    strategy: 'Custom',
    requiredMargin
  };
};

// Predefined strategy builders
export class StrategyBuilder {
  private legs: OptionLeg[] = [];

  constructor(private name: string) { }

  addLeg(leg: OptionLeg): StrategyBuilder {
    this.legs.push(leg);
    return this;
  }

  getLegs(): OptionLeg[] {
    return [...this.legs];
  }

  getName(): string {
    return this.name;
  }
}

// Long Straddle Strategy
export const createLongStraddle = (atmStrike: number, callPremium: number, putPremium: number): StrategyDefinition => {
  return {
    name: 'Long Straddle',
    description: 'Buy ATM call and put. Profits from large price movements in either direction.',
    marketOutlook: 'volatile',
    legs: [
      { type: 'call', strike: atmStrike, premium: callPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: atmStrike, premium: putPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Short Straddle Strategy
export const createShortStraddle = (atmStrike: number, callPremium: number, putPremium: number): StrategyDefinition => {
  return {
    name: 'Short Straddle',
    description: 'Sell ATM call and put. Profits from minimal price movement.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: atmStrike, premium: callPremium, quantity: 1, action: 'sell' },
      { type: 'put', strike: atmStrike, premium: putPremium, quantity: 1, action: 'sell' }
    ]
  };
};

// Long Strangle Strategy
export const createLongStrangle = (
  callStrike: number,
  putStrike: number,
  callPremium: number,
  putPremium: number
): StrategyDefinition => {
  return {
    name: 'Long Strangle',
    description: 'Buy OTM call and put. Cheaper than straddle but requires larger price movement.',
    marketOutlook: 'volatile',
    legs: [
      { type: 'call', strike: callStrike, premium: callPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: putStrike, premium: putPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Short Strangle Strategy
export const createShortStrangle = (
  callStrike: number,
  putStrike: number,
  callPremium: number,
  putPremium: number
): StrategyDefinition => {
  return {
    name: 'Short Strangle',
    description: 'Sell OTM call and put. Profits from price staying between strikes.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: callStrike, premium: callPremium, quantity: 1, action: 'sell' },
      { type: 'put', strike: putStrike, premium: putPremium, quantity: 1, action: 'sell' }
    ]
  };
};

// Long Call Butterfly Strategy
export const createLongCallButterfly = (
  lowerStrike: number,
  middleStrike: number,
  upperStrike: number,
  lowerPremium: number,
  middlePremium: number,
  upperPremium: number
): StrategyDefinition => {
  return {
    name: 'Long Call Butterfly',
    description: 'Buy lower/upper strikes, sell 2 middle strikes. Limited profit/loss strategy.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'buy' },
      { type: 'call', strike: middleStrike, premium: middlePremium, quantity: 2, action: 'sell' },
      { type: 'call', strike: upperStrike, premium: upperPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Iron Condor Strategy
export const createIronCondor = (
  putShortStrike: number,
  putLongStrike: number,
  callShortStrike: number,
  callLongStrike: number,
  putShortPremium: number,
  putLongPremium: number,
  callShortPremium: number,
  callLongPremium: number
): StrategyDefinition => {
  return {
    name: 'Iron Condor',
    description: 'Combine bear put spread and bull call spread. Profits from price staying in range.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'put', strike: putLongStrike, premium: putLongPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: putShortStrike, premium: putShortPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: callShortStrike, premium: callShortPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: callLongStrike, premium: callLongPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Bull Call Spread Strategy
export const createBullCallSpread = (
  lowerStrike: number,
  upperStrike: number,
  lowerPremium: number,
  upperPremium: number
): StrategyDefinition => {
  return {
    name: 'Bull Call Spread',
    description: 'Buy lower strike call, sell higher strike call. Moderately bullish with limited risk.',
    marketOutlook: 'bullish',
    legs: [
      { type: 'call', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'buy' },
      { type: 'call', strike: upperStrike, premium: upperPremium, quantity: 1, action: 'sell' }
    ]
  };
};

// Bear Put Spread Strategy
export const createBearPutSpread = (
  higherStrike: number,
  lowerStrike: number,
  higherPremium: number,
  lowerPremium: number
): StrategyDefinition => {
  return {
    name: 'Bear Put Spread',
    description: 'Buy higher strike put, sell lower strike put. Moderately bearish with limited risk.',
    marketOutlook: 'bearish',
    legs: [
      { type: 'put', strike: higherStrike, premium: higherPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'sell' }
    ]
  };
};

// Iron Butterfly Strategy
export const createIronButterfly = (
  lowerStrike: number,
  middleStrike: number,
  upperStrike: number,
  lowerPremium: number,
  middleCallPremium: number,
  middlePutPremium: number,
  upperPremium: number
): StrategyDefinition => {
  return {
    name: 'Iron Butterfly',
    description: 'Sell ATM Straddle, Buy OTM Wings. Limited risk, neutral strategy.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'put', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: middleStrike, premium: middlePutPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: middleStrike, premium: middleCallPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: upperStrike, premium: upperPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Call Ratio Spread Strategy
export const createCallRatioSpread = (
  buyStrike: number,
  sellStrike: number,
  buyPremium: number,
  sellPremium: number
): StrategyDefinition => {
  return {
    name: 'Call Ratio Spread',
    description: 'Buy 1 ATM Call, Sell 2 OTM Calls. Profitable if price rises moderately.',
    marketOutlook: 'bullish',
    legs: [
      { type: 'call', strike: buyStrike, premium: buyPremium, quantity: 1, action: 'buy' },
      { type: 'call', strike: sellStrike, premium: sellPremium, quantity: 2, action: 'sell' }
    ]
  };
};

// Put Ratio Spread Strategy
export const createPutRatioSpread = (
  buyStrike: number,
  sellStrike: number,
  buyPremium: number,
  sellPremium: number
): StrategyDefinition => {
  return {
    name: 'Put Ratio Spread',
    description: 'Buy 1 ATM Put, Sell 2 OTM Puts. Profitable if price falls moderately.',
    marketOutlook: 'bearish',
    legs: [
      { type: 'put', strike: buyStrike, premium: buyPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: sellStrike, premium: sellPremium, quantity: 2, action: 'sell' }
    ]
  };
};

// Naked Call Strategy
export const createNakedCall = (strike: number, premium: number): StrategyDefinition => {
  return {
    name: 'Naked Call',
    description: 'Sell a call option without owning the underlying. High risk.',
    marketOutlook: 'bearish',
    legs: [
      { type: 'call', strike: strike, premium: premium, quantity: 1, action: 'sell' }
    ]
  };
};

// Naked Put Strategy
export const createNakedPut = (strike: number, premium: number): StrategyDefinition => {
  return {
    name: 'Naked Put',
    description: 'Sell a put option without shorting the underlying. Bullish.',
    marketOutlook: 'bullish',
    legs: [
      { type: 'put', strike: strike, premium: premium, quantity: 1, action: 'sell' }
    ]
  };
};

// Short Guts Strategy
export const createShortGuts = (
  callStrike: number,
  putStrike: number,
  callPremium: number,
  putPremium: number
): StrategyDefinition => {
  return {
    name: 'Short Guts',
    description: 'Sell ITM Call and ITM Put. Profits if price stays between strikes.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: callStrike, premium: callPremium, quantity: 1, action: 'sell' },
      { type: 'put', strike: putStrike, premium: putPremium, quantity: 1, action: 'sell' }
    ]
  };
};

// Long Put Butterfly Strategy
export const createLongPutButterfly = (
  lowerStrike: number,
  middleStrike: number,
  upperStrike: number,
  lowerPremium: number,
  middlePremium: number,
  upperPremium: number
): StrategyDefinition => {
  return {
    name: 'Long Put Butterfly',
    description: 'Buy wings, sell body (Puts). Limited risk/return.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'put', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: middleStrike, premium: middlePremium, quantity: 2, action: 'sell' },
      { type: 'put', strike: upperStrike, premium: upperPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Long Call Condor Strategy
export const createLongCallCondor = (
  strike1: number,
  strike2: number,
  strike3: number,
  strike4: number,
  prem1: number,
  prem2: number,
  prem3: number,
  prem4: number
): StrategyDefinition => {
  return {
    name: 'Long Call Condor',
    description: 'Buy OTM/ITM Call Spreads. Range bound strategy.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: strike1, premium: prem1, quantity: 1, action: 'buy' },
      { type: 'call', strike: strike2, premium: prem2, quantity: 1, action: 'sell' },
      { type: 'call', strike: strike3, premium: prem3, quantity: 1, action: 'sell' },
      { type: 'call', strike: strike4, premium: prem4, quantity: 1, action: 'buy' }
    ]
  };
};

// Long Put Condor Strategy
export const createLongPutCondor = (
  strike1: number,
  strike2: number,
  strike3: number,
  strike4: number,
  prem1: number,
  prem2: number,
  prem3: number,
  prem4: number
): StrategyDefinition => {
  return {
    name: 'Long Put Condor',
    description: 'Buy OTM/ITM Put Spreads. Range bound strategy.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'put', strike: strike1, premium: prem1, quantity: 1, action: 'buy' },
      { type: 'put', strike: strike2, premium: prem2, quantity: 1, action: 'sell' },
      { type: 'put', strike: strike3, premium: prem3, quantity: 1, action: 'sell' },
      { type: 'put', strike: strike4, premium: prem4, quantity: 1, action: 'buy' }
    ]
  };
};

// Bull Put Spread Strategy (Credit Spread)
export const createBullPutSpread = (
  higherStrike: number,
  lowerStrike: number,
  higherPremium: number,
  lowerPremium: number
): StrategyDefinition => {
  return {
    name: 'Bull Put Spread',
    description: 'Sell Higher Strike Put, Buy Lower Strike Put. Bullish credit spread.',
    marketOutlook: 'bullish',
    legs: [
      { type: 'put', strike: higherStrike, premium: higherPremium, quantity: 1, action: 'sell' },
      { type: 'put', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Bear Call Spread Strategy (Credit Spread)
export const createBearCallSpread = (
  lowerStrike: number,
  higherStrike: number,
  lowerPremium: number,
  higherPremium: number
): StrategyDefinition => {
  return {
    name: 'Bear Call Spread',
    description: 'Sell Lower Strike Call, Buy Higher Strike Call. Bearish credit spread.',
    marketOutlook: 'bearish',
    legs: [
      { type: 'call', strike: lowerStrike, premium: lowerPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: higherStrike, premium: higherPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Strip Strategy (Bearish Bias)
export const createStrip = (
  atmStrike: number,
  callPremium: number,
  putPremium: number
): StrategyDefinition => {
  return {
    name: 'Strip',
    description: 'Buy 1 ATM Call + Buy 2 ATM Puts. Bearish volatility strategy.',
    marketOutlook: 'bearish',
    legs: [
      { type: 'call', strike: atmStrike, premium: callPremium, quantity: 1, action: 'buy' },
      { type: 'put', strike: atmStrike, premium: putPremium, quantity: 2, action: 'buy' }
    ]
  };
};

// Strap Strategy (Bullish Bias)
export const createStrap = (
  atmStrike: number,
  callPremium: number,
  putPremium: number
): StrategyDefinition => {
  return {
    name: 'Strap',
    description: 'Buy 2 ATM Calls + Buy 1 ATM Put. Bullish volatility strategy.',
    marketOutlook: 'bullish',
    legs: [
      { type: 'call', strike: atmStrike, premium: callPremium, quantity: 2, action: 'buy' },
      { type: 'put', strike: atmStrike, premium: putPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Calendar Spread (Time Spread)
export const createCalendarSpread = (
  atmStrike: number,
  nearPremium: number,
  farPremium: number
): StrategyDefinition => {
  return {
    name: 'Calendar Spread',
    description: 'Sell Near Month, Buy Far Month. (Note: Payoff chart requires multi-expiry support)',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: atmStrike, premium: nearPremium, quantity: 1, action: 'sell' },
      { type: 'call', strike: atmStrike, premium: farPremium, quantity: 1, action: 'buy' }
    ]
  };
};

// Available strategies list
export const AVAILABLE_STRATEGIES = [
  {
    id: 'custom',
    name: 'Custom Strategy',
    description: 'Build your own strategy by adding legs manually.',
    outlook: 'neutral'
  },
  {
    id: 'long-straddle',
    name: 'Long Straddle',
    description: 'Buy ATM call and put. Profits from volatility.',
    outlook: 'volatile'
  },
  {
    id: 'short-straddle',
    name: 'Short Straddle',
    description: 'Sell ATM call and put. Profits from stability.',
    outlook: 'neutral'
  },
  {
    id: 'long-strangle',
    name: 'Long Strangle',
    description: 'Buy OTM call and put. Cheaper volatility play.',
    outlook: 'volatile'
  },
  {
    id: 'short-strangle',
    name: 'Short Strangle',
    description: 'Sell OTM call and put. Wider profit range than straddle.',
    outlook: 'neutral'
  },
  {
    id: 'short-guts',
    name: 'Short Guts',
    description: 'Sell ITM Call and Put. High premium collection.',
    outlook: 'neutral'
  },
  {
    id: 'long-call-butterfly',
    name: 'Long Call Butterfly',
    description: 'Limited risk/return strategy using Calls.',
    outlook: 'neutral'
  },
  {
    id: 'long-put-butterfly',
    name: 'Long Put Butterfly',
    description: 'Limited risk/return strategy using Puts.',
    outlook: 'neutral'
  },
  {
    id: 'iron-condor',
    name: 'Iron Condor',
    description: 'Combine spreads for range-bound profit.',
    outlook: 'neutral'
  },
  {
    id: 'long-call-condor',
    name: 'Long Call Condor',
    description: 'Condor strategy using only Calls.',
    outlook: 'neutral'
  },
  {
    id: 'long-put-condor',
    name: 'Long Put Condor',
    description: 'Condor strategy using only Puts.',
    outlook: 'neutral'
  },
  {
    id: 'bull-call-spread',
    name: 'Bull Call Spread',
    description: 'Moderately bullish with limited risk.',
    outlook: 'bullish'
  },
  {
    id: 'bear-put-spread',
    name: 'Bear Put Spread',
    description: 'Moderately bearish with limited risk.',
    outlook: 'bearish'
  },
  {
    id: 'iron-butterfly',
    name: 'Iron Butterfly',
    description: 'Sell Straddle + Buy Wings. Lower risk neutral strategy.',
    outlook: 'neutral'
  },
  {
    id: 'call-ratio-spread',
    name: 'Call Ratio Spread',
    description: 'Bullish strategy funded by selling extra OTM calls.',
    outlook: 'bullish'
  },
  {
    id: 'put-ratio-spread',
    name: 'Put Ratio Spread',
    description: 'Bearish strategy funded by selling extra OTM puts.',
    outlook: 'bearish'
  },
  {
    id: 'naked-call',
    name: 'Naked Call',
    description: 'Sell a Call option (uncovered).',
    outlook: 'bearish'
  },
  {
    id: 'naked-put',
    name: 'Naked Put',
    description: 'Sell a Put option (uncovered).',
    outlook: 'bullish'
  },
  {
    id: 'bull-put-spread',
    name: 'Bull Put Spread',
    description: 'Bullish credit spread using Puts.',
    outlook: 'bullish'
  },
  {
    id: 'bear-call-spread',
    name: 'Bear Call Spread',
    description: 'Bearish credit spread using Calls.',
    outlook: 'bearish'
  },
  {
    id: 'strip',
    name: 'Strip',
    description: 'Bearish volatility (1 Call + 2 Puts).',
    outlook: 'bearish'
  },
  {
    id: 'strap',
    name: 'Strap',
    description: 'Bullish volatility (2 Calls + 1 Put).',
    outlook: 'bullish'
  },
  {
    id: 'calendar-spread',
    name: 'Calendar Spread',
    description: 'Time spread (Sell Near / Buy Far).',
    outlook: 'neutral'
  },
] as const;

export type StrategyType = typeof AVAILABLE_STRATEGIES[number]['id'];
