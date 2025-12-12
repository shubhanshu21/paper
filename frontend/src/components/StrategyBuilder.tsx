import React, { useState, useEffect, useMemo, useRef } from 'react';
import { ChevronDown, TrendingUp, TrendingDown, Minus, Trash2 } from 'lucide-react';
import PayoffChart from './PayoffChart';
import { strategyCalculatorAPI } from '../api/strategyCalculatorAPI';
import { portfolioAPI } from '../api/portfolioAPI';
import {
  AVAILABLE_STRATEGIES,
  StrategyType,
  createLongStraddle,
  createShortStraddle,
  createLongStrangle,
  createShortStrangle,
  createLongCallButterfly,
  createIronCondor,
  createBullCallSpread,
  createBearPutSpread,
  createIronButterfly,
  createCallRatioSpread,
  createPutRatioSpread,
  createShortGuts,
  createLongPutButterfly,
  createNakedCall,
  createNakedPut,
  createBullPutSpread,
  createBearCallSpread,
  createStrip,
  createStrap,
  createCalendarSpread,
  OptionLeg,
  StrategyPayoffPoint,
  StrategySummary
} from '../utils/optionStrategyCalculations';

interface StrategyBuilderProps {
  currentPrice?: number;
  availableStrikes?: number[];
  optionData?: any; // Accept full option chain data
  externalLegs?: OptionLeg[];
  onLegsChange?: (legs: OptionLeg[]) => void;
  onExecute?: () => void;
  isExecuting?: boolean;
  onStrategySummaryChange?: (summary: StrategySummary | null) => void;
  onExpiryChange?: (expiry: string) => void; // Callback when expiry changes
  initialDaysToExpiry?: number;
  lotSize?: number; // Lot size for the underlying instrument
}

const StrategyBuilder: React.FC<StrategyBuilderProps> = (props) => {
  const {
    currentPrice = 100,
    availableStrikes = [],
    externalLegs,
    onLegsChange,
    onExecute,
    isExecuting = false,
    onStrategySummaryChange,
    onExpiryChange,
    initialDaysToExpiry = 1,
    lotSize = 1
  } = props;


  const [selectedStrategy, setSelectedStrategy] = useState<StrategyType>('long-straddle');
  const [strategyLegs, setStrategyLegs] = useState<OptionLeg[]>([]);
  const [payoffData, setPayoffData] = useState<StrategyPayoffPoint[]>([]);
  const [strategySummary, setStrategySummary] = useState<StrategySummary | null>(null);
  const [daysToExpiry, setDaysToExpiry] = useState<number>(initialDaysToExpiry);
  const [iv, setIv] = useState<number>(0.15); // Default IV 15%
  const [isConfiguring, setIsConfiguring] = useState(false);

  // New State for Funds
  const [fundsAvailable, setFundsAvailable] = useState<number | null>(null);

  // Fetch funds on mount
  useEffect(() => {
    const fetchFunds = async () => {
      try {
        const summary = await portfolioAPI.getSummary();
        setFundsAvailable(summary.cash);
      } catch (err) {
        console.error('Failed to fetch available funds:', err);
      }
    };
    fetchFunds();
  }, []);

  // Update days when prop changes
  useEffect(() => {
    setDaysToExpiry(initialDaysToExpiry);
  }, [initialDaysToExpiry]);

  // ... (existing code)



  // Generate default strikes if not provided
  const defaultStrikes = useMemo(() => {
    if (availableStrikes && availableStrikes.length > 0) return availableStrikes.slice().sort((a, b) => a - b);

    const strikes: number[] = [];
    const step = 5;
    const range = 50;
    for (let i = -range; i <= range; i += step) {
      strikes.push(Math.round((currentPrice + i) * 100) / 100);
    }
    return strikes;
  }, [availableStrikes, currentPrice]);

  // Derived strike step (used by +/- controllers)
  const strikeStep = useMemo(() => {
    if (defaultStrikes.length > 1) {
      const s = Math.abs(defaultStrikes[1] - defaultStrikes[0]);
      return s === 0 ? 50 : s;
    }
    return 50;
  }, [defaultStrikes]);

  // Get real premium from option data
  const getRealPremium = (strike: number, type: 'call' | 'put'): number => {
    // If we have real option data, look up the LTP
    if (props.optionData?.strikes) {
      const strikeData = props.optionData.strikes.find((s: any) => s.strike === strike);
      if (strikeData) {
        const premium = type === 'call' ? strikeData.call?.ltp || strikeData.call?.last_price : strikeData.put?.ltp || strikeData.put?.last_price;
        if (premium && premium > 0) {
          return premium;
        }
      }
    }

    // Fallback to 0 if real data is missing - DO NOT use synthetic data
    return 0;
  };

  // Get Greeks from option data
  const getGreeks = (strike: number, type: 'call' | 'put') => {
    if (props.optionData?.strikes) {
      const strikeData = props.optionData.strikes.find((s: any) => s.strike === strike);
      if (strikeData) {
        const opt = type === 'call' ? strikeData.call : strikeData.put;
        if (opt) {
          return {
            delta: opt.delta,
            gamma: opt.gamma,
            theta: opt.theta,
            vega: opt.vega,
            rho: opt.rho
          };
        }
      }
    }
    return undefined;
  };

  // Strategy configuration templates
  const configureStrategy = (strategyType: StrategyType): OptionLeg[] => {
    // Safety check: ensure we have valid data
    if (!currentPrice || currentPrice <= 0 || defaultStrikes.length === 0) {
      console.warn('[StrategyBuilder] Invalid data:', { currentPrice, defaultStrikesLength: defaultStrikes.length });
      return [];
    }

    // Helper to find nearest strike
    const findStrike = (target: number) => {
      if (!defaultStrikes || defaultStrikes.length === 0) return Math.round(target);
      return defaultStrikes.reduce((prev, curr) =>
        Math.abs(curr - target) < Math.abs(prev - target) ? curr : prev
      );
    };

    // Derived strikes
    const atmStrike = findStrike(currentPrice);

    // Determine step robustly (use strikeStep)
    const step = strikeStep || 50;

    // Standard OTM Distance: 3 steps (~150pts for Nifty) as requested to match Dhan
    const distance = 3;

    // Helper to get index
    const getStrikeIndex = (strike: number) => defaultStrikes.indexOf(strike);
    const atmIndex = getStrikeIndex(atmStrike);

    // SAFE Strike Finder: using index math if possible to guarantee distinctness
    const findStrikeByIndexOffset = (offset: number) => {
      if (atmIndex === -1) {
        // fallback to price-based
        return findStrike(atmStrike + Math.round(offset) * step);
      }

      let targetIndex = Math.round(atmIndex + offset);
      // Clamp to bounds
      if (targetIndex < 0) targetIndex = 0;
      if (targetIndex >= defaultStrikes.length) targetIndex = defaultStrikes.length - 1;

      return defaultStrikes[targetIndex];
    };

    // Use Index-based logic for spreads to ensure separation
    let lowerStrike = findStrikeByIndexOffset(-distance);
    let higherStrike = findStrikeByIndexOffset(distance);
    let deepLowerStrike = findStrikeByIndexOffset(-distance * 2);
    let deepHigherStrike = findStrikeByIndexOffset(distance * 2);

    // Safety Force Diff: If lower == higher, push them apart (price-based)
    if (lowerStrike === higherStrike) {
      lowerStrike = findStrike(atmStrike - (step * distance));
      higherStrike = findStrike(atmStrike + (step * distance));
    }

    // Ensure deep strikes are also distinct from main strikes
    if (deepLowerStrike >= lowerStrike) deepLowerStrike = findStrike(lowerStrike - (step * distance));
    if (deepHigherStrike <= higherStrike) deepHigherStrike = findStrike(higherStrike + (step * distance));

    try {
      switch (strategyType) {
        // 1. Long Straddle
        case 'long-straddle':
          return createLongStraddle(atmStrike, getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'put')).legs;

        // 2. Short Straddle
        case 'short-straddle':
          return createShortStraddle(atmStrike, getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'put')).legs;

        // 3. Short Strangle
        case 'short-strangle': {
          const strangleDistance = Math.round(step * distance);
          const callStrike = findStrike(atmStrike + strangleDistance);
          const putStrike = findStrike(atmStrike - strangleDistance);
          return createShortStrangle(callStrike, putStrike, getRealPremium(callStrike, 'call'), getRealPremium(putStrike, 'put')).legs;
        }

        // 4. Long Strangle
        case 'long-strangle': {
          const longStrangleDistance = Math.round(step * distance);
          const longCallStrike = findStrike(atmStrike + longStrangleDistance);
          const longPutStrike = findStrike(atmStrike - longStrangleDistance);
          return createLongStrangle(longCallStrike, longPutStrike, getRealPremium(longCallStrike, 'call'), getRealPremium(longPutStrike, 'put')).legs;
        }

        // 5. Bull Call Spread (Buy Call Lower, Sell Call Higher)
        case 'bull-call-spread':
          return createBullCallSpread(lowerStrike, higherStrike,
            getRealPremium(lowerStrike, 'call'), getRealPremium(higherStrike, 'call')).legs;

        // 6. Bear Put Spread (Buy Put Higher, Sell Put Lower)
        case 'bear-put-spread':
          return createBearPutSpread(higherStrike, lowerStrike,
            getRealPremium(higherStrike, 'put'), getRealPremium(lowerStrike, 'put')).legs;

        // 7. Iron Condor
        case 'iron-condor':
          return createIronCondor(lowerStrike, deepLowerStrike, higherStrike, deepHigherStrike,
            getRealPremium(lowerStrike, 'put'), getRealPremium(deepLowerStrike, 'put'),
            getRealPremium(higherStrike, 'call'), getRealPremium(deepHigherStrike, 'call')).legs;

        // 8. Long Call Butterfly
        case 'long-call-butterfly':
          return createLongCallButterfly(lowerStrike, atmStrike, higherStrike,
            getRealPremium(lowerStrike, 'call'), getRealPremium(atmStrike, 'call'), getRealPremium(higherStrike, 'call')).legs;

        // 9. Long Put Butterfly
        case 'long-put-butterfly':
          return createLongPutButterfly(lowerStrike, atmStrike, higherStrike,
            getRealPremium(lowerStrike, 'put'), getRealPremium(atmStrike, 'put'), getRealPremium(higherStrike, 'put')).legs;

        // 10. Bull Put Spread (Sell Closer OTM (higher), Buy Further OTM (deepLowerStrike?))
        case 'bull-put-spread':
          // Convention: sell the nearer put (closer to spot) and buy the further put (further OTM)
          // We'll treat 'lowerStrike' as nearer OTM put (closer to spot), and 'deepLowerStrike' as the further put (more OTM).
          return createBullPutSpread(lowerStrike, deepLowerStrike,
            getRealPremium(lowerStrike, 'put'), getRealPremium(deepLowerStrike, 'put')).legs;

        // 11. Bear Call Spread (Sell Lower Call, Buy Higher Call) -> Credit
        case 'bear-call-spread':
          return createBearCallSpread(higherStrike, deepHigherStrike,
            getRealPremium(higherStrike, 'call'), getRealPremium(deepHigherStrike, 'call')).legs;

        // 12. Calendar Spread (placeholder - same strike, different expiries ideally)
        case 'calendar-spread':
          return createCalendarSpread(atmStrike, getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'call')).legs;

        // 13. Call Ratio Spread
        case 'call-ratio-spread':
          return createCallRatioSpread(findStrike(atmStrike - 2 * step), findStrike(atmStrike + 4 * step),
            getRealPremium(findStrike(atmStrike - 2 * step), 'call'), getRealPremium(findStrike(atmStrike + 4 * step), 'call')).legs;

        // 14. Put Ratio Spread
        case 'put-ratio-spread':
          // Fixed ordering: put ratio should use strikes on the PUT side (lower strikes)
          // Buy 1 put (closer to ATM/ITM), Sell 2 further OTM puts (lower strikes)
          const putBuy = findStrike(atmStrike - 2 * step);   // closer to ATM/ITM
          const putSell = findStrike(atmStrike - 4 * step);  // further OTM (lower)
          return createPutRatioSpread(putBuy, putSell,
            getRealPremium(putBuy, 'put'), getRealPremium(putSell, 'put')).legs;

        // 15. Strip (1 Call + 2 Puts) - ATM
        case 'strip':
          return createStrip(atmStrike, getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'put')).legs;

        // 16. Strap (2 Calls + 1 Put) - ATM
        case 'strap':
          return createStrap(atmStrike, getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'put')).legs;

        case 'short-guts':
          return createShortGuts(findStrike(atmStrike - 2 * step), findStrike(atmStrike + 2 * step),
            getRealPremium(findStrike(atmStrike - 2 * step), 'call'), getRealPremium(findStrike(atmStrike + 2 * step), 'put')).legs;

        case 'naked-call':
          return createNakedCall(higherStrike, getRealPremium(higherStrike, 'call')).legs;
        case 'naked-put':
          return createNakedPut(lowerStrike, getRealPremium(lowerStrike, 'put')).legs;

        // Iron Butterfly (sell ATM straddle, buy wings)
        case 'iron-butterfly':
          return createIronButterfly(findStrike(atmStrike - 4 * step), atmStrike, findStrike(atmStrike + 4 * step),
            getRealPremium(findStrike(atmStrike - 4 * step), 'put'), getRealPremium(atmStrike, 'call'), getRealPremium(atmStrike, 'put'), getRealPremium(findStrike(atmStrike + 4 * step), 'call')).legs;

        case 'long-call-condor':
        case 'long-put-condor':
          // not implemented
          return [];

        default:
          return [];
      }
    } catch (e) {
      console.error('Error configuring strategy:', e);
      return [];
    }
  };

  // Update strategy when selection changes - NOW USING PYTHON BACKEND
  useEffect(() => {
    if (selectedStrategy === 'custom' && externalLegs) {
      return;
    }

    // Call Python backend to build complete strategy
    const buildStrategyFromBackend = async () => {
      try {
        setIsConfiguring(true);

        // Prepare option chain data from props
        const optionChain = props.optionData?.strikes || [];
        if (optionChain.length === 0) return;


        const result = await strategyCalculatorAPI.buildStrategy(
          selectedStrategy,
          currentPrice,
          optionChain,
          strikeStep,
          3, // distance (3 steps ~ 150pts)\n          iv,
          daysToExpiry,
          lotSize
        );

        // Set legs from backend response
        setStrategyLegs(result.legs as any);

        // Set payoff data
        if (result.payoff?.prices && result.payoff?.pnl) {
          setPayoffData(result.payoff.prices.map((price: number, i: number) => ({
            price,
            payoff: result.payoff.pnl[i],
            payoffToday: result.payoff.pnl_today ? result.payoff.pnl_today[i] : undefined
          })));
        }

        // Set summary
        const summary: StrategySummary = {
          maxProfit: result.summary.max_profit === 'Unlimited' ? Infinity : (typeof result.summary.max_profit === 'number' ? result.summary.max_profit : 0),
          maxLoss: result.summary.max_loss === 'Unlimited' ? -Infinity : (typeof result.summary.max_loss === 'number' ? result.summary.max_loss : 0),
          breakEvenPoints: result.summary.breakeven_points,
          netCost: result.summary.net_cost,
          requiredMargin: result.summary.required_margin || 0,
          strategy: selectedStrategy
        };

        setStrategySummary(summary);
        if (onStrategySummaryChange) onStrategySummaryChange(summary);

        setIsConfiguring(false);
      } catch (error) {
        console.error('Error building strategy from backend:', error);
        setStrategyLegs([]);
        setPayoffData([]);
        setStrategySummary(null);
        if (onStrategySummaryChange) onStrategySummaryChange(null);
        setIsConfiguring(false);
      }
    };

    buildStrategyFromBackend();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedStrategy, currentPrice]);

  // Keep track of current legs for comparison without triggering effects
  const strategyLegsRef = useRef(strategyLegs);
  const isUpdatingFromExternal = useRef(false);

  useEffect(() => {
    strategyLegsRef.current = strategyLegs;
  }, [strategyLegs]);

  // Sync with external legs
  useEffect(() => {
    if (externalLegs) {
      const isDifferent = JSON.stringify(externalLegs) !== JSON.stringify(strategyLegsRef.current);

      if (isDifferent) {
        isUpdatingFromExternal.current = true;
        setStrategyLegs(externalLegs);
        if (externalLegs.length > 0) {
          setSelectedStrategy('custom');
        }
      }
    }
  }, [externalLegs]);

  // Notify parent of changes
  useEffect(() => {
    if (onLegsChange) {
      if (isUpdatingFromExternal.current) {
        isUpdatingFromExternal.current = false;
        return;
      }
      onLegsChange(strategyLegs);
    }
  }, [strategyLegs, onLegsChange]);

  // Track last fetched configuration to prevent infinite loops
  const lastFetchedConfig = useRef<string>('');
  const isFetching = useRef<boolean>(false);

  // Auto-update premiums when option data loads (refreshes 0s)
  useEffect(() => {
    if (props.optionData?.strikes && strategyLegs.length > 0) {
      let hasUpdates = false;
      const updatedLegs = strategyLegs.map(leg => {
        // Only try to update if premium is 0 or missing
        if (!leg.premium || leg.premium === 0) {
          const realPrice = getRealPremium(leg.strike, leg.type);
          if (realPrice > 0) {
            hasUpdates = true;
            return { ...leg, premium: realPrice };
          }
        }
        return leg;
      });

      if (hasUpdates) {
        setStrategyLegs(updatedLegs);
      }
    }
  }, [props.optionData]);

  // Calculate payoff when legs change - NOW USING PYTHON BACKEND
  useEffect(() => {

    if (strategyLegs.length > 0 && currentPrice) {
      // Create a unique key for this configuration
      const configKey = JSON.stringify({ legs: strategyLegs, price: currentPrice, strategy: selectedStrategy, days: daysToExpiry });

      // Only fetch if configuration has changed AND not currently fetching
      if (lastFetchedConfig.current === configKey || isFetching.current) {
        return; // Skip if we've already fetched for this exact configuration or if fetch is in progress
      }

      // Mark as fetching
      isFetching.current = true;

      // Call Python backend for calculations
      const fetchPayoff = async () => {
        try {
          const payoffResponse = await strategyCalculatorAPI.calculatePayoff(
            strategyLegs.map(leg => ({
              action: leg.action,
              type: leg.type,
              strike: leg.strike,
              premium: leg.premium,
              quantity: leg.quantity
            })),
            currentPrice,
            iv,
            daysToExpiry,
            lotSize
          );

          // Transform backend response to frontend format
          const payoff: StrategyPayoffPoint[] = payoffResponse.prices.map((price: number, i: number) => ({
            price,
            payoff: payoffResponse.pnl[i],
            payoffToday: payoffResponse.pnl_today ? payoffResponse.pnl_today[i] : undefined
          }));

          const summary: StrategySummary = {
            maxProfit: payoffResponse.max_profit === 'Unlimited' ? Infinity : (typeof payoffResponse.max_profit === 'number' ? payoffResponse.max_profit : 0),
            maxLoss: payoffResponse.max_loss === 'Unlimited' ? -Infinity : (typeof payoffResponse.max_loss === 'number' ? payoffResponse.max_loss : 0),
            breakEvenPoints: payoffResponse.breakeven_points,
            netCost: payoffResponse.net_cost,
            requiredMargin: payoffResponse.required_margin || 0,
            strategy: selectedStrategy,
            marginBreakdown: payoffResponse.margin_breakdown
          };

          setPayoffData(payoff);
          setStrategySummary(summary);
          if (onStrategySummaryChange) onStrategySummaryChange(summary);

          // Mark this configuration as fetched
          lastFetchedConfig.current = configKey;
        } catch (error) {
          console.error('Error calculating payoff from backend:', error);
          // Still set empty to prevent UI issues
          setPayoffData([]);
          setStrategySummary(null);
          if (onStrategySummaryChange) onStrategySummaryChange(null);
        } finally {
          // Always reset fetching flag
          isFetching.current = false;
        }
      };

      fetchPayoff();
    } else {
      setPayoffData([]);
      setStrategySummary(null);
      if (onStrategySummaryChange) onStrategySummaryChange(null);
      lastFetchedConfig.current = '';
      isFetching.current = false;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [strategyLegs, currentPrice, daysToExpiry, iv]); // Added iv dependency

  const getStrategyInfo = (strategyType: StrategyType) => {
    return AVAILABLE_STRATEGIES.find(s => s.id === strategyType);
  };

  const getOutlookIcon = (outlook: string) => {
    switch (outlook) {
      case 'bullish':
        return <TrendingUp className="w-5 h-5 text-emerald-600" />;
      case 'bearish':
        return <TrendingDown className="w-5 h-5 text-rose-600" />;
      case 'neutral':
        return <Minus className="w-5 h-5 text-slate-600" />;
      case 'volatile':
        return <div className="w-5 h-5 bg-violet-600 rounded-full" />;
      default:
        return null;
    }
  };

  const getOutlookColor = (outlook: string) => {
    switch (outlook) {
      case 'bullish':
        return 'text-emerald-700 bg-emerald-50 border-emerald-200';
      case 'bearish':
        return 'text-rose-700 bg-rose-50 border-rose-200';
      case 'neutral':
        return 'text-slate-700 bg-slate-50 border-slate-200';
      case 'volatile':
        return 'text-violet-700 bg-violet-50 border-violet-200';
      default:
        return 'text-slate-700 bg-slate-50 border-slate-200';
    }
  };

  return (
    <div className="w-full h-[calc(100vh-8rem)] flex flex-col gap-4">
      {/* Compact Header with Strategy Selector */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm px-4 py-3 flex items-center justify-between flex-shrink-0">
        <div className="flex items-center gap-4">
          <h2 className="text-xl font-bold text-slate-900">Strategy Builder</h2>
          <div className="h-6 w-px bg-slate-200"></div>
          <div className="relative min-w-[200px]">
            <select
              value={selectedStrategy}
              onChange={(e) => setSelectedStrategy(e.target.value as StrategyType)}
              className="appearance-none w-full bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 pr-8 text-sm font-medium text-slate-900 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 cursor-pointer transition-colors"
            >
              {AVAILABLE_STRATEGIES.map((strategy) => (
                <option key={strategy.id} value={strategy.id}>
                  {strategy.name}
                </option>
              ))}
            </select>
            <ChevronDown className="absolute right-2 top-1/2 transform -translate-y-1/2 w-3 h-3 text-slate-400 pointer-events-none" />
          </div>
        </div>

        {/* Inline Summary Metrics */}
        {strategySummary && (
          <div className="flex items-center gap-6">
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Max Profit</div>
              <div className={`text-lg font-bold ${strategySummary.maxProfit >= 0 ? 'text-emerald-600' : 'text-slate-900'}`}>
                {strategySummary.maxProfit === Infinity ? 'Unlimited' : `₹${Math.abs(strategySummary.maxProfit).toFixed(2)}`}
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Max Loss</div>
              <div className={`text-lg font-bold ${strategySummary.maxLoss <= 0 ? 'text-rose-600' : 'text-slate-900'}`}>
                {strategySummary.maxLoss === -Infinity ? 'Unlimited' : `₹${Math.abs(strategySummary.maxLoss).toFixed(2)}`}
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Risk:Reward</div>
              <div className="text-lg font-bold text-indigo-600">
                {(() => {
                  const profit = strategySummary.maxProfit === Infinity ? 0 : Math.abs(strategySummary.maxProfit);
                  const loss = strategySummary.maxLoss === -Infinity ? 0 : Math.abs(strategySummary.maxLoss);
                  const ratio = loss > 0 ? (profit / loss) : 0;
                  return ratio > 0 ? `1:${ratio.toFixed(2)}` : 'N/A';
                })()}
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Net Premium</div>
              <div className={`text-lg font-bold ${strategySummary.netCost <= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
                {strategySummary.netCost <= 0 ? '+' : '-'}₹{Math.abs(strategySummary.netCost).toFixed(2)}
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Break Even</div>
              <div className="text-sm font-bold text-indigo-600">
                {strategySummary.breakEvenPoints.length > 0
                  ? strategySummary.breakEvenPoints.map(p => p.toFixed(2)).join(', ')
                  : 'N/A'
                }
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">POP</div>
              <div className="text-lg font-bold text-indigo-600">
                {(() => {
                  // Simple POP estimation based on breakeven points and current price
                  if (strategySummary.breakEvenPoints.length === 0) return 'N/A';
                  if (strategySummary.breakEvenPoints.length === 2) {
                    const [lower, upper] = strategySummary.breakEvenPoints.sort((a, b) => a - b);
                    const range = upper - lower;
                    const spotInRange = currentPrice >= lower && currentPrice <= upper;
                    // Credit spread (profit inside range)
                    if (strategySummary.netCost < 0) {
                      return spotInRange ? `${((range / currentPrice) * 100 * 0.68).toFixed(1)}%` : `52.0%`;
                    }
                    // Debit spread (profit outside range)
                    return spotInRange ? `48.0%` : `${(100 - (range / currentPrice) * 100 * 0.68).toFixed(1)}%`;
                  }
                  return '52.0%';
                })()}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Main Content: Legs + Chart Side by Side */}
      <div className="flex flex-col lg:flex-row gap-4 flex-1 min-h-0 overflow-hidden">
        {/* Strategy Legs Configuration - widened to prevent horizontal overflow */}
        <div className="w-full lg:w-[40%] lg:flex-none bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden flex flex-col max-h-full">
          <div className="px-4 py-2.5 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between flex-shrink-0">
            <h3 className="text-base font-bold text-slate-900">Strategy Legs</h3>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-600 border border-indigo-100">
              {strategyLegs.length} Legs
            </span>
          </div>

          {isConfiguring ? (
            <div className="flex-1 p-4 space-y-4 animate-pulse">
              <div className="h-10 bg-slate-100 rounded w-full mb-2"></div>
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="flex gap-4">
                  <div className="h-12 bg-slate-100 rounded w-16"></div>
                  <div className="h-12 bg-slate-100 rounded flex-1"></div>
                  <div className="h-12 bg-slate-100 rounded w-20"></div>
                </div>
              ))}
            </div>
          ) : strategyLegs.length > 0 ? (
            <div className="flex-1 overflow-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 sticky top-0 z-10">
                  <tr>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">B/S</th>
                    <th className="px-3 py-3 text-left font-bold text-slate-500 text-[11px] uppercase tracking-wider">Expiry</th>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">Strike</th>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">Type</th>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">Lot</th>
                    <th className="px-3 py-3 text-right font-bold text-slate-500 text-[11px] uppercase tracking-wider">Price</th>
                    <th className="px-2 py-3 w-10"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {strategyLegs.map((leg, index) => (
                    <tr key={index} className="hover:bg-slate-50 transition-colors group">

                      {/* B/S Badge */}
                      <td className="px-2 py-2 text-center">
                        <div className={`inline-flex items-center justify-center w-6 h-6 rounded shadow-sm font-bold text-[10px] transition-transform group-hover:scale-105 ${leg.action === 'buy'
                          ? 'bg-emerald-500 text-white shadow-emerald-200'
                          : 'bg-rose-500 text-white shadow-rose-200'
                          }`}>
                          {leg.action === 'buy' ? 'B' : 'S'}
                        </div>
                      </td>

                      {/* Expiry Dropdown */}
                      <td className="px-3 py-2.5">
                        <div className="relative inline-block">
                          <select
                            value={leg.expiry || 'current'}
                            onChange={(e) => {
                              const newExpiry = e.target.value;
                              if (onExpiryChange) {
                                onExpiryChange(newExpiry);
                              }
                              const newLegs = [...strategyLegs];
                              newLegs[index] = {
                                ...newLegs[index],
                                expiry: newExpiry
                              };
                              setStrategyLegs(newLegs); // This should trigger the effect
                            }}
                            className="appearance-none bg-white border border-slate-200 rounded px-2 py-1 pr-6 text-[11px] font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer transition-colors"
                          >
                            {props.optionData?.expiries && props.optionData.expiries.length > 0 ? (
                              props.optionData.expiries.map((exp: string) => (
                                <option key={exp} value={exp}>
                                  {new Date(exp).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: '2-digit' })}
                                </option>
                              ))
                            ) : (
                              <option value="current">
                                {new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: '2-digit' })}
                              </option>
                            )}
                          </select>
                          <ChevronDown className="absolute right-2 top-1/2 transform -translate-y-1/2 w-3 h-3 text-slate-400 pointer-events-none" />
                        </div>
                      </td>

                      {/* Strike with +/- buttons */}
                      <td className="px-3 py-2.5">
                        <div className="flex items-center justify-center gap-0.5">
                          <button
                            onClick={() => {
                              const newLegs = [...strategyLegs];
                              const newStrike = newLegs[index].strike - strikeStep;
                              const newPremium = getRealPremium(newStrike, newLegs[index].type);
                              newLegs[index] = { ...newLegs[index], strike: newStrike, premium: newPremium };
                              setStrategyLegs(newLegs);
                            }}
                            className="w-5 h-5 flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded transition-colors"
                            title="Decrease Strike"
                          >
                            <Minus className="w-2.5 h-2.5" />
                          </button>
                          <span className="font-bold text-slate-900 min-w-[50px] text-center text-sm">{leg.strike}</span>
                          <button
                            onClick={() => {
                              const newLegs = [...strategyLegs];
                              const newStrike = newLegs[index].strike + strikeStep;
                              const newPremium = getRealPremium(newStrike, newLegs[index].type);
                              newLegs[index] = { ...newLegs[index], strike: newStrike, premium: newPremium };
                              setStrategyLegs(newLegs);
                            }}
                            className="w-5 h-5 flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded transition-colors"
                            title="Increase Strike"
                          >
                            <ChevronDown className="w-2.5 h-2.5 transform rotate-180" />
                          </button>
                        </div>
                      </td>

                      {/* CE/PE Badge */}
                      <td className="px-3 py-2.5 text-center">
                        <span className={`inline-flex items-center justify-center px-2 py-0.5 rounded-md font-bold text-[10px] border ${leg.type === 'call'
                          ? 'border-transparent bg-orange-100 text-orange-700'
                          : 'border-transparent bg-purple-100 text-purple-700'
                          }`}>
                          {leg.type === 'call' ? 'CE' : 'PE'}
                        </span>
                      </td>

                      {/* Lot Quantity (Editable Dropdown) */}
                      <td className="px-3 py-2.5 text-center">
                        <div className="relative inline-block w-14 mx-auto">
                          <select
                            value={leg.quantity}
                            onChange={(e) => {
                              const newLegs = [...strategyLegs];
                              newLegs[index] = { ...newLegs[index], quantity: parseInt(e.target.value) };
                              setStrategyLegs(newLegs);
                            }}
                            className="appearance-none w-full bg-white border border-slate-200 rounded-md px-1.5 py-0.5 text-xs font-semibold text-slate-700 hover:border-indigo-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 cursor-pointer transition-all text-center"
                          >
                            {[1, 2, 3, 4, 5, 10, 15, 20, 25, 50].map(qty => (
                              <option key={qty} value={qty}>{qty}</option>
                            ))}
                          </select>
                        </div>
                      </td>

                      {/* Premium/Price */}
                      <td className="px-3 py-2.5 text-right">
                        <div className="relative">
                          <span className="absolute left-0 top-1/2 -translate-y-1/2 text-slate-400 text-[10px] font-medium">₹</span>
                          <input
                            type="number"
                            value={leg.premium}
                            onChange={(e) => {
                              const val = e.target.value;
                              const newPremium = val === '' ? 0 : parseFloat(val);
                              const newLegs = [...strategyLegs];
                              newLegs[index] = { ...newLegs[index], premium: newPremium };
                              setStrategyLegs(newLegs);
                            }}
                            className="w-16 bg-transparent border-b border-transparent hover:border-slate-300 focus:border-indigo-500 px-0.5 py-0.5 pl-3 text-right font-bold text-slate-700 text-xs focus:outline-none transition-colors"
                            step="0.05"
                          />
                        </div>
                      </td>

                      {/* Delete/Menu Button */}
                      <td className="px-2 py-2.5 text-center">
                        <button
                          onClick={() => {
                            const newLegs = strategyLegs.filter((_, i) => i !== index);
                            setStrategyLegs(newLegs);
                            if (selectedStrategy !== 'custom') {
                              setSelectedStrategy('custom');
                            }
                          }}
                          className="w-6 h-6 flex items-center justify-center text-slate-300 hover:text-red-500 hover:bg-red-50 rounded transition-colors opacity-0 group-hover:opacity-100"
                          title="Remove Leg"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center bg-slate-50/30">
              <div className="text-center">
                <p className="text-slate-500 font-medium text-sm">No legs added yet.</p>
                <p className="text-xs text-slate-400 mt-1">Select a strategy or add from Option Chain</p>
              </div>
            </div>
          )}
        </div>

        {/* Payoff Chart - Side by Side */}
        {(isConfiguring || (payoffData.length > 0 && strategySummary)) && (
          <div className="w-full lg:flex-1 bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden flex flex-col min-w-0">
            <div className="px-4 py-2.5 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between flex-shrink-0">
              <h3 className="text-base font-bold text-slate-900">Pay Off</h3>
            </div>
            <div className="flex-1 p-0 overflow-hidden relative">
              {isConfiguring ? (
                <div className="absolute inset-0 p-6 flex flex-col gap-4 animate-pulse bg-white z-10">
                  <div className="flex justify-end gap-2 mb-4">
                    <div className="h-8 w-24 bg-slate-100 rounded"></div>
                    <div className="h-8 w-24 bg-slate-100 rounded"></div>
                  </div>
                  <div className="flex-1 bg-slate-100 rounded-lg w-full"></div>
                  <div className="h-4 w-48 bg-slate-100 rounded mx-auto mt-2"></div>
                </div>
              ) : (
                <PayoffChart
                  data={payoffData}
                  currentPrice={currentPrice}
                  height={400}
                  iv={iv}
                  daysToExpiry={daysToExpiry}
                  breakEvenPoints={strategySummary?.breakEvenPoints || []}
                  onUpdateExpiry={setDaysToExpiry}
                  legs={strategyLegs}
                />
              )}
            </div>
          </div>
        )}
      </div>

      {/* Funds Section - Compact Single Line */}
      {strategySummary && (
        <div className="bg-white border border-slate-200 rounded-lg shadow-sm px-3 py-2 flex-shrink-0 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 text-xs">
            <div className="group relative cursor-help">
              <div className="flex items-center gap-1">
                <span className="text-slate-400 font-medium">Margin: </span>
                <span className="font-bold text-slate-700 decoration-dotted underline decoration-slate-300 underline-offset-4">
                  ₹{strategySummary.requiredMargin ? strategySummary.requiredMargin.toLocaleString(undefined, { maximumFractionDigits: 0 }) : '0'}
                </span>
              </div>

              {/* Margin Breakdown Tooltip */}
              {strategySummary.marginBreakdown && (
                <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-64 bg-slate-800 text-white text-xs rounded-lg p-3 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-50 shadow-xl">
                  <div className="font-bold mb-2 text-slate-200 border-b border-slate-700 pb-1">Margin Analysis</div>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">Total Margin (Naked):</span>
                    <span>₹{strategySummary.marginBreakdown.overall_margin.toLocaleString(undefined, { maximumFractionDigits: 0 })}</span>
                  </div>
                  <div className="flex justify-between mb-1 text-emerald-400">
                    <span>Hedge Benefit:</span>
                    <span>-₹{strategySummary.marginBreakdown.hedge_benefit.toLocaleString(undefined, { maximumFractionDigits: 0 })}</span>
                  </div>
                  <div className="flex justify-between pt-1 border-t border-slate-700 font-bold">
                    <span>Final Required:</span>
                    <span>₹{strategySummary.marginBreakdown.final_margin.toLocaleString(undefined, { maximumFractionDigits: 0 })}</span>
                  </div>
                  <div className="mt-2 text-[10px] text-slate-500 italic">
                    *Estimates based on NSE rules
                  </div>
                </div>
              )}
            </div>
            <div className="h-4 w-px bg-slate-200"></div>
            <div>
              <span className="text-slate-400 font-medium">Funds: </span>
              <span className="font-bold text-slate-700">
                {fundsAvailable !== null ? `₹${fundsAvailable.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 })}` : '--'}
              </span>
            </div>
            <div className="h-4 w-px bg-slate-200"></div>
            <div>
              <span className="text-slate-400 font-medium">Total Req: </span>
              <span className="font-bold text-indigo-700">
                ₹{((strategySummary.requiredMargin || 0) + (strategySummary.netCost > 0 ? strategySummary.netCost : 0)).toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </span>
            </div>
          </div>
          <button
            onClick={onExecute}
            className="px-4 py-1.5 bg-emerald-500 text-white font-bold rounded-lg hover:bg-emerald-600 transition-colors text-sm"
          >
            Execute Strategy
          </button>
        </div>
      )}
    </div>
  );
};

export default StrategyBuilder;
