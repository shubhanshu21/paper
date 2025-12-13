import React, { useState, useEffect, useMemo, useRef } from 'react';
import { ChevronDown, Minus, Trash2, ChevronsRight } from 'lucide-react';
import PayoffChart from './PayoffChart';
import { strategyCalculatorAPI } from '../api/strategyCalculatorAPI';
import { portfolioAPI } from '../api/portfolioAPI';
import {
  AVAILABLE_STRATEGIES,
  StrategyType,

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
  symbolName?: string; // Symbol name for display (e.g., NIFTY, RELIANCE)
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
    lotSize = 75,  // Updated to match NIFTY's lot size (changed Nov 20, 2024)
    symbolName = 'NIFTY' // Default to NIFTY if not provided
  } = props;


  const [selectedStrategy, setSelectedStrategy] = useState<StrategyType>('long-straddle');
  const [strategyLegs, setStrategyLegs] = useState<OptionLeg[]>([]);
  const [payoffData, setPayoffData] = useState<StrategyPayoffPoint[]>([]);
  const [strategySummary, setStrategySummary] = useState<StrategySummary | null>(null);
  const [daysToExpiry, setDaysToExpiry] = useState<number>(initialDaysToExpiry);
  const [iv] = useState<number>(0.15); // Default IV 15%
  const [isConfiguring, setIsConfiguring] = useState(false);
  const [sdLevels, setSdLevels] = useState<Record<string, number> | undefined>(undefined);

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
  // FIXED: Calculate the most common interval to handle stocks correctly
  const strikeStep = useMemo(() => {
    if (defaultStrikes.length > 1) {
      // Calculate all intervals between consecutive strikes
      const intervals: number[] = [];
      for (let i = 1; i < defaultStrikes.length; i++) {
        const diff = Math.abs(defaultStrikes[i] - defaultStrikes[i - 1]);
        if (diff > 0) {
          intervals.push(diff);
        }
      }

      if (intervals.length === 0) {
        return 50; // Default to NIFTY step if no valid intervals
      }

      // Find the most common interval (mode)
      const freq: Record<number, number> = {};
      let maxCount = 0;
      let mostCommon = intervals[0];

      for (const interval of intervals) {
        freq[interval] = (freq[interval] || 0) + 1;
        if (freq[interval] > maxCount) {
          maxCount = freq[interval];
          mostCommon = interval;
        }
      }

      return mostCommon;
    }
    return 50; // Default for NIFTY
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

          // Store SD levels from backend
          setSdLevels(result.payoff.sd_levels || undefined);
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
  }, [selectedStrategy, currentPrice, lotSize]);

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
            marginBreakdown: payoffResponse.margin_breakdown,
            pop: payoffResponse.pop // Use backend calculated POP
          };

          setPayoffData(payoff);
          setStrategySummary(summary);
          setSdLevels(payoffResponse.sd_levels || undefined);  // Store SD levels from backend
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
  }, [strategyLegs, currentPrice, daysToExpiry, iv, lotSize]); // Added lotSize dependency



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
                {strategySummary.maxProfit === Infinity
                  ? 'Unlimited'
                  : (
                    <span className="flex flex-col items-end leading-none">
                      <span>₹{Math.abs(strategySummary.maxProfit).toFixed(2)}</span>
                      <span className="text-xs font-medium opacity-80 mt-0.5">
                        {(() => {
                          // Dhan convention: Percentage = Max Profit / Required Margin
                          const capital = strategySummary.requiredMargin || 0;
                          if (capital <= 0) return '';
                          const pct = (Math.abs(strategySummary.maxProfit) / capital) * 100;
                          return `(${pct.toFixed(2)}%)`;
                        })()}
                      </span>
                    </span>
                  )
                }
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Max Loss</div>
              <div className={`text-lg font-bold ${strategySummary.maxLoss <= 0 ? 'text-rose-600' : 'text-slate-900'}`}>
                {strategySummary.maxLoss === -Infinity
                  ? 'Unlimited'
                  : (
                    <span className="flex flex-col items-end leading-none">
                      <span>₹{Math.abs(strategySummary.maxLoss).toFixed(2)}</span>
                      <span className="text-xs font-medium opacity-80 mt-0.5">
                        {(() => {
                          // Dhan convention: Percentage = Max Loss / Required Margin
                          const capital = strategySummary.requiredMargin || 0;
                          if (capital <= 0) return '';
                          const pct = (Math.abs(strategySummary.maxLoss) / capital) * 100;
                          return `(${pct.toFixed(2)}%)`;
                        })()}
                      </span>
                    </span>
                  )
                }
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
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Breakeven at</div>
              <div className="text-sm font-bold text-slate-800">
                {strategySummary.breakEvenPoints.length > 0
                  ? (
                    <div className="flex flex-col items-end leading-tight">
                      {strategySummary.breakEvenPoints.sort((a, b) => a - b).map((point, idx) => {
                        const percentChange = ((point - currentPrice) / currentPrice) * 100;
                        const sign = percentChange > 0 ? '+' : '';
                        return (
                          <div key={idx} className="whitespace-nowrap">
                            <span className="text-slate-700 mr-1">
                              {point.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                            </span>
                            <span className="text-slate-500 font-medium text-xs">
                              ({sign}{percentChange.toFixed(2)}%)
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  )
                  : 'N/A'
                }
              </div>
            </div>
            <div className="h-8 w-px bg-slate-200"></div>
            <div className="text-right">
              <div className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">POP</div>
              <div className="text-lg font-bold text-indigo-600">
                {strategySummary.pop !== undefined
                  ? `${strategySummary.pop.toFixed(1)}%`
                  : 'N/A'
                }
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
                    <th className="px-4 py-3 text-left font-bold text-slate-500 text-[11px] uppercase tracking-wider">Instrument</th>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">Side</th>
                    <th className="px-2 py-3 text-center font-bold text-slate-500 text-[11px] uppercase tracking-wider">Lot</th>
                    <th className="px-3 py-3 text-right font-bold text-slate-500 text-[11px] uppercase tracking-wider">Price</th>
                    <th className="px-2 py-3 w-10"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {strategyLegs.map((leg, index) => (
                    <tr key={index} className="hover:bg-slate-50 transition-colors group">

                      {/* Unified Instrument Column */}
                      <td className="px-4 py-3">
                        <div className="flex flex-col gap-1">
                          {/* Instrument Name (Simulated) */}
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-slate-800 text-sm">
                              {symbolName} {leg.expiry ? new Date(leg.expiry).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }).toUpperCase() : 'Wk'} {leg.strike} {leg.type === 'call' ? 'CE' : 'PE'}
                            </span>
                            <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${leg.type === 'call'
                              ? 'bg-orange-50 text-orange-600 border-orange-100'
                              : 'bg-purple-50 text-purple-600 border-purple-100'}`}>
                              {leg.type === 'call' ? 'CE' : 'PE'}
                            </span>
                          </div>

                          {/* Edit Controls (Expiry & Strike) */}
                          <div className="flex items-center gap-3 mt-0.5">
                            {/* Expiry Select */}
                            <div className="relative inline-block">
                              <select
                                value={leg.expiry || 'current'}
                                onChange={(e) => {
                                  const newExpiry = e.target.value;
                                  if (onExpiryChange) onExpiryChange(newExpiry);
                                  const newLegs = [...strategyLegs];
                                  newLegs[index] = { ...newLegs[index], expiry: newExpiry };
                                  setStrategyLegs(newLegs);
                                }}
                                className="appearance-none bg-slate-100 border-none rounded px-1.5 py-0.5 pr-5 text-[10px] font-medium text-slate-600 hover:bg-slate-200 focus:outline-none cursor-pointer"
                              >
                                {props.optionData?.expiries?.length > 0 ? (
                                  props.optionData.expiries.map((exp: string) => (
                                    <option key={exp} value={exp}>
                                      {new Date(exp).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}
                                    </option>
                                  ))
                                ) : (
                                  <option value="current">Current Exp</option>
                                )}
                              </select>
                              <ChevronDown className="absolute right-1 top-1/2 transform -translate-y-1/2 w-2.5 h-2.5 text-slate-400 pointer-events-none" />
                            </div>

                            {/* Strike Controls */}
                            <div className="flex items-center gap-1 bg-slate-100 rounded px-1 py-0.5">
                              <button
                                onClick={() => {
                                  const newLegs = [...strategyLegs];
                                  const newStrike = newLegs[index].strike - strikeStep;
                                  const newPremium = getRealPremium(newStrike, newLegs[index].type);
                                  newLegs[index] = { ...newLegs[index], strike: newStrike, premium: newPremium };
                                  setStrategyLegs(newLegs);
                                }}
                                className="w-4 h-4 flex items-center justify-center text-slate-400 hover:text-slate-700 transition-colors"
                              >
                                <Minus className="w-2 h-2" />
                              </button>
                              <span className="text-[10px] font-semibold text-slate-700 min-w-[32px] text-center">{leg.strike}</span>
                              <button
                                onClick={() => {
                                  const newLegs = [...strategyLegs];
                                  const newStrike = newLegs[index].strike + strikeStep;
                                  const newPremium = getRealPremium(newStrike, newLegs[index].type);
                                  newLegs[index] = { ...newLegs[index], strike: newStrike, premium: newPremium };
                                  setStrategyLegs(newLegs);
                                }}
                                className="w-4 h-4 flex items-center justify-center text-slate-400 hover:text-slate-700 transition-colors"
                              >
                                <ChevronDown className="w-2 h-2 transform rotate-180" />
                              </button>
                            </div>
                          </div>
                        </div>
                      </td>

                      {/* B/S Badge */}
                      <td className="px-2 py-3 text-center align-top">
                        <div className={`mt-1 inline-flex items-center justify-center w-6 h-6 rounded shadow-sm font-bold text-[10px] transition-transform group-hover:scale-105 ${leg.action === 'buy'
                          ? 'bg-emerald-500 text-white shadow-emerald-200'
                          : 'bg-rose-500 text-white shadow-rose-200'
                          }`}>
                          {leg.action === 'buy' ? 'B' : 'S'}
                        </div>
                      </td>

                      {/* Log (Qty) */}
                      <td className="px-2 py-3 text-center align-top">
                        <div className="mt-1 relative inline-block w-12 mx-auto">
                          <select
                            value={leg.quantity}
                            onChange={(e) => {
                              const newLegs = [...strategyLegs];
                              newLegs[index] = { ...newLegs[index], quantity: parseInt(e.target.value) };
                              setStrategyLegs(newLegs);
                            }}
                            className="appearance-none w-full bg-white border border-slate-200 rounded px-1 py-0.5 text-xs font-semibold text-slate-700 hover:border-indigo-300 focus:outline-none cursor-pointer text-center"
                          >
                            {[1, 2, 3, 4, 5, 10, 15, 20, 25, 50].map(qty => (
                              <option key={qty} value={qty}>{qty}</option>
                            ))}
                          </select>
                        </div>
                      </td>

                      {/* Premium/Price with Market Button */}
                      <td className="px-3 py-2.5 text-right">
                        <div className="flex items-center justify-end gap-1">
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
                          <button
                            onClick={() => {
                              const marketPrice = getRealPremium(leg.strike, leg.type);
                              if (marketPrice > 0) {
                                const newLegs = [...strategyLegs];
                                newLegs[index] = { ...newLegs[index], premium: marketPrice };
                                setStrategyLegs(newLegs);
                              }
                            }}
                            className="px-1.5 py-0.5 text-[9px] font-bold bg-indigo-50 text-indigo-600 rounded border border-indigo-100 hover:bg-indigo-100 transition-colors"
                            title="Fetch market price (LTP)"
                          >
                            MKT
                          </button>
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

          {/* Funds & Margins Footer inside Strategy Legs Card */}
          {strategySummary && (
            <div className="flex-shrink-0 px-4 py-3 border-t border-slate-100 bg-slate-50/30">
              <h3 className="text-xs font-bold text-slate-800 mb-2">Funds & Margins:</h3>

              {/* Margin Grid */}
              <div className="grid grid-cols-3 gap-4 mb-2">
                <div>
                  <div className="text-[10px] text-slate-500 mb-0.5 uppercase tracking-wide">Overall Margin</div>
                  <div className="text-sm font-bold text-slate-900">
                    ₹{strategySummary.marginBreakdown?.overall_margin.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) || '0.00'}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 mb-0.5 uppercase tracking-wide">Final Margin</div>
                  <div className="text-sm font-bold text-slate-900">
                    ₹{strategySummary.marginBreakdown?.final_margin.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) || '0.00'}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 mb-0.5 uppercase tracking-wide">Net Premium</div>
                  <div className={`text-sm font-bold ${strategySummary.netCost < 0 ? 'text-emerald-600' : 'text-slate-900'}`}>
                    {strategySummary.netCost < 0 ? '+' : ''}₹{Math.abs(strategySummary.netCost).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                </div>
              </div>

              {/* Funds Available Row */}
              <div className="flex items-center justify-between pt-2 border-t border-slate-200">
                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wide">Funds Available:</span>
                  <span className="text-sm font-bold text-slate-900">
                    ₹{fundsAvailable !== null ? fundsAvailable.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '0.00'}
                  </span>
                </div>

                <button
                  onClick={onExecute}
                  disabled={isExecuting}
                  className={`px-4 py-1.5 font-bold rounded shadow-sm transition-all text-white text-xs flex items-center gap-1 ${isExecuting
                    ? 'bg-slate-400 cursor-not-allowed'
                    : 'bg-indigo-600 hover:bg-indigo-700 shadow-indigo-100'
                    }`}
                >
                  {isExecuting ? 'EXECUTING...' : (
                    <>
                      Execute <ChevronsRight className="w-4 h-4" />
                    </>
                  )}
                </button>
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
            <div className="flex-1 p-0 overflow-auto relative">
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
                  height={480}
                  iv={iv}
                  daysToExpiry={daysToExpiry}
                  breakEvenPoints={strategySummary?.breakEvenPoints || []}
                  onUpdateExpiry={setDaysToExpiry}
                  legs={strategyLegs}
                  sdLevels={sdLevels}
                />
              )}
            </div>
          </div>
        )}
      </div>

    </div >
  );
};

export default StrategyBuilder;
