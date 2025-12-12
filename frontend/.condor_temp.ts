// Long Call Condor
export const createLongCallCondor = (
  strike1: number, // Lowest strike (Buy)
  strike2: number, // Lower-middle strike (Sell)
  strike3: number, // Higher-middle strike (Sell)
  strike4: number, // Highest strike (Buy)
  premium1: number,
  premium2: number,
  premium3: number,
  premium4: number
): StrategyDefinition => {
  return {
    name: 'Long Call Condor',
    description: 'Buy Call (lowest), Sell Call (lower-mid), Sell Call (higher-mid), Buy Call (highest). Limited risk/reward, profits from low volatility.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'call', strike: strike1, premium: premium1, quantity: 1, action: 'buy' },
      { type: 'call', strike: strike2, premium: premium2, quantity: 1, action: 'sell' },
      { type: 'call', strike: strike3, premium: premium3, quantity: 1, action: 'sell' },
      { type: 'call', strike: strike4, premium: premium4, quantity: 1, action: 'buy' }
    ]
  };
};

// Long Put Condor
export const createLongPutCondor = (
  strike1: number, // Lowest strike (Buy)
  strike2: number, // Lower-middle strike (Sell)
  strike3: number, // Higher-middle strike (Sell)
  strike4: number, // Highest strike (Buy)
  premium1: number,
  premium2: number,
  premium3: number,
  premium4: number
): StrategyDefinition => {
  return {
    name: 'Long Put Condor',
    description: 'Buy Put (lowest), Sell Put (lower-mid), Sell Put (higher-mid), Buy Put (highest). Limited risk/reward, profits from low volatility.',
    marketOutlook: 'neutral',
    legs: [
      { type: 'put', strike: strike1, premium: premium1, quantity: 1, action: 'buy' },
      { type: 'put', strike: strike2, premium: premium2, quantity: 1, action: 'sell' },
      { type: 'put', strike: strike3, premium: premium3, quantity: 1, action: 'sell' },
      { type: 'put', strike: strike4, premium: premium4, quantity: 1, action: 'buy' }
    ]
  };
};
