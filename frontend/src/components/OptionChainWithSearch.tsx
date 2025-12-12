import React, { useState, useEffect, useRef } from 'react';
import { Search, X, TrendingUp, TrendingDown, Minus, BarChart3, RefreshCw, ArrowUpRight, ArrowDownRight, Activity, Zap } from 'lucide-react';
import { useJwtToken } from '../hooks/useJwtToken';
import { apiClient } from '../utils/apiClient';
import { toast } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';


import StrategyBuilder from './StrategyBuilder';
import StrategyExecutionModal from './StrategyExecutionModal';

import {
  OptionLeg
} from '../utils/optionStrategyCalculations';
const formatNumber = (num: number): string => {
  if (num >= 10000000) return (num / 10000000).toFixed(2) + 'Cr';
  if (num >= 100000) return (num / 100000).toFixed(2) + 'L';
  if (num >= 1000) return (num / 1000).toFixed(2) + 'k';
  return new Intl.NumberFormat('en-IN').format(num);
};

const formatPrice = (price: number, decimals: number = 2): string => {
  return `₹${price.toFixed(decimals)}`;
};

interface Instrument {
  security_id: number;
  symbol_name: string;
  display_name: string;
  exchange_segment: string;
  segment?: string;
  instrument_classification?: string;
  option_chain_type?: string;
  display_badge?: string;
  search_display_name?: string;
}

interface OptionData {
  strike: number;
  call: {
    last_price: number;
    oi: number;
    previous_oi: number;
    volume: number;
    previous_volume: number;
    bid_price: number;
    ask_price: number;
    implied_volatility: number;
    iv?: number;
    delta?: number;
    theta?: number;
    gamma?: number;
    vega?: number;
    rho?: number;
    oi_change: number;
    volume_change: number;
    price_change: number;
    price_change_pct: number;
  };
  put: {
    last_price: number;
    oi: number;
    previous_oi: number;
    volume: number;
    previous_volume: number;
    bid_price: number;
    ask_price: number;
    implied_volatility: number;
    iv?: number;
    delta?: number;
    theta?: number;
    gamma?: number;
    vega?: number;
    rho?: number;
    oi_change: number;
    volume_change: number;
    price_change: number;
    price_change_pct: number;
  };
}

interface OptionChainResponse {
  underlying_scrip: number;
  underlying_seg: string;
  expiry: string;
  last_price: number;
  data_source: string;
  market_status: string;
  timestamp: string;
  strikes: OptionData[];
  metrics?: {
    pcr_ratio: number;
    market_sentiment: string;
    total_call_oi: number;
    total_put_oi: number;
    max_pain: number;
  };
  greeks?: {
    total_delta: number;
    total_theta: number;
    total_gamma: number;
    total_vega: number;
  };
  summary?: {
    total_oi: number;
    total_volume: number;
    total_strikes: number;
  };
  // cache_info removed
  performance_info?: {
    request_time: number;
    data_source: string;
  };
}

interface OptionChainSummary {
  total_oi: number;
  total_call_oi: number;
  total_put_oi: number;
  total_volume: number;
  total_call_volume: number;
  total_put_volume: number;
  pcr_oi: number;
  pcr_volume: number;
  atm_strike: number;
  atm_call_price: number;
  atm_put_price: number;
  max_pain: number;
  total_strikes: number;
}

const OptionChainWithSearch: React.FC = () => {
  const [optionData, setOptionData] = useState<OptionChainResponse | null>(null);
  const [expiryDates, setExpiryDates] = useState<string[]>([]);
  const [selectedExpiry, setSelectedExpiry] = useState<string>('');
  const [summary, setSummary] = useState<OptionChainSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [searchLoading, setSearchLoading] = useState(false);
  const [atmStrike, setAtmStrike] = useState<number | null>(null);
  const [activeView, setActiveView] = useState<'option-chain' | 'strategy-builder'>('option-chain');

  // Strategy Builder State (Lifted)
  const [strategyLegs, setStrategyLegs] = useState<OptionLeg[]>([]);
  const [executionSummary, setExecutionSummary] = useState<any>(null); // Using any to avoid import issues, or import StrategySummary

  const handleAddLeg = (strike: number, type: 'call' | 'put', action: 'buy' | 'sell', price: number) => {
    const newLeg: OptionLeg = {
      strike,
      type,
      action,
      quantity: 1,
      premium: price
    };
    setStrategyLegs(prev => [...prev, newLeg]);
    toast.success(`Added ${action.toUpperCase()} ${type.toUpperCase()} ${strike} to Strategy Builder`);
  };

  const [showExecutionModal, setShowExecutionModal] = useState(false);

  const handleExecuteStrategy = () => {
    if (strategyLegs.length === 0) {
      toast.error('No legs to execute');
      return;
    }

    if (!selectedInstrument) {
      toast.error('No instrument selected');
      return;
    }

    setShowExecutionModal(true);
  };

  // Enhanced features state
  const [dataSource, setDataSource] = useState<string>('');
  const [marketStatus, setMarketStatus] = useState<string>('');
  // cacheHit state removed
  const [requestTime, setRequestTime] = useState<number>(0);
  const [pcrRatio, setPcrRatio] = useState<number>(0);
  const [marketSentiment, setMarketSentiment] = useState<string>('');
  const [error, setError] = useState<string | null>(null);

  // JWT token management
  const { token, isTokenExpired } = useJwtToken();

  // Search states
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Instrument[]>([]);
  const [selectedInstrument, setSelectedInstrument] = useState<Instrument | null>(null);
  const [showSearchResults, setShowSearchResults] = useState(false);

  const searchRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Check authentication on mount
  useEffect(() => {
    if (isTokenExpired || !token) {
      // User will be automatically logged out by useJwtToken hook
      return;
    }
  }, [token, isTokenExpired]);


  // Mock data for demo
  useEffect(() => {
    // Set default instrument (NIFTY)
    const defaultInstrument: Instrument = {
      security_id: 13,
      symbol_name: 'NIFTY',
      display_name: 'NIFTY',
      exchange_segment: 'IDX_I'
    };
    setSelectedInstrument(defaultInstrument);
    setSearchQuery('NIFTY');
  }, []);

  // Search instruments for option chain
  const searchInstruments = async (query: string) => {
    if (query.length < 2) {
      setSearchResults([]);
      return;
    }

    setSearchLoading(true);
    try {
      // Use the new option chain specific search endpoint
      const data = await apiClient.post('/option-chain/search', {
        query: query,
        limit: 10
      }) as any;

      setSearchResults(data.results || []);
    } catch (error) {
      console.error('Error searching option chain instruments:', error);
      setSearchResults([]);
    } finally {
      setSearchLoading(false);
    }
  };

  // Handle search input change
  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    setShowSearchResults(true);
    searchInstruments(value);
  };

  // Handle instrument selection
  const handleInstrumentSelect = (instrument: Instrument) => {
    setSelectedInstrument(instrument);
    setSearchQuery(instrument.symbol_name);
    setShowSearchResults(false);
    setOptionData(null);
    setSummary(null);
    setExpiryDates([]);
    setSelectedExpiry('');
  };

  // Clear search
  const clearSearch = () => {
    setSearchQuery('');
    setSelectedInstrument(null);
    setSearchResults([]);
    setShowSearchResults(false);
    setOptionData(null);
    setSummary(null);
    setExpiryDates([]);
    setSelectedExpiry('');
    inputRef.current?.focus();
  };

  // Fetch option chain data for selected instrument
  useEffect(() => {
    if (!selectedInstrument) return;

    const fetchOptionChainData = async () => {
      setLoading(true);
      try {
        // Step 1: Fetch Expiry Dates first if we don't have them or to refresh
        let currentExpiries = expiryDates;
        let activeExpiry = selectedExpiry;

        // Always fetch latest expiries to ensure sync
        const expiryResponse = await apiClient.post('/option-chain/expiry-list', {
          underlying_scrip: selectedInstrument.security_id,
          underlying_seg: selectedInstrument.exchange_segment,
          symbol: selectedInstrument.symbol_name
        });

        const newExpiries = (expiryResponse as any).expiries || [];
        setExpiryDates(newExpiries);
        currentExpiries = newExpiries;

        // Auto-select first expiry if none selected
        if (!activeExpiry && currentExpiries.length > 0) {
          activeExpiry = currentExpiries[0];
          setSelectedExpiry(activeExpiry);
        }

        // Step 2: Fetch Option Chain Data if we have a valid expiry
        if (activeExpiry) {
          const chainResponse = await apiClient.post('/option-chain/data', {
            underlying_scrip: selectedInstrument.security_id,
            underlying_seg: selectedInstrument.exchange_segment,
            expiry: activeExpiry,
            symbol: selectedInstrument.symbol_name
          });

          // Handle enhanced option chain response
          const chainData = (chainResponse as any) || null;
          setOptionData(chainData);
          setSummary(chainData?.summary || null);
          setAtmStrike(chainData?.last_price || null);

          // Set enhanced features
          if (chainData) {
            setDataSource(chainData.data_source || 'original');
            setMarketStatus(chainData.market_status || 'unknown');
            setRequestTime(chainData.performance_info?.request_time || 0);
            setPcrRatio(chainData.metrics?.pcr_ratio || 0);
            setMarketSentiment(chainData.metrics?.market_sentiment || 'neutral');
          }
        } else {
          console.warn("No expiry available to fetch chain data");
        }

      } catch (error: any) {
        console.error('Error fetching option chain:', error);
        setError(error.message || 'Unknown error');

        // Enhanced error handling for different error types
        if (error.response?.status === 429) {
          console.warn('Rate limit exceeded, using cached data if available');
        } else if (error.response?.status === 503) {
          console.warn('Enhanced service unavailable, falling back to original service');
        } else if (error.code === 'ECONNABORTED') {
          console.warn('Request timeout, service may be overloaded');
        }

        // Set error state - no mock data as per project rules
        setOptionData(null);
        setSummary(null);
        setAtmStrike(null);

        // Don't clear dates on error so dropdown persists
        // setExpiryDates([]); 

        // Reset enhanced features on error
        setDataSource('original');
        setMarketStatus('unknown');
        setRequestTime(0);
        setPcrRatio(0);
        setMarketSentiment('neutral');
      } finally {
        setLoading(false);
      }
    };

    fetchOptionChainData();
  }, [selectedInstrument, selectedExpiry]);

  // Memoize available strikes to prevent infinite loops in StrategyBuilder
  const availableStrikes = React.useMemo(() => optionData?.strikes?.map(s => s.strike) || [], [optionData?.strikes]);

  // Close search results when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setShowSearchResults(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const renderChangeIndicator = (value: number) => {
    if (value > 0) {
      return (
        <div className="flex items-center text-emerald-500 font-medium">
          <ArrowUpRight className="w-3 h-3 mr-0.5" />
          {formatNumber(Math.abs(value))}
        </div>
      );
    } else if (value < 0) {
      return (
        <div className="flex items-center text-rose-500 font-medium">
          <ArrowDownRight className="w-3 h-3 mr-0.5" />
          {formatNumber(Math.abs(value))}
        </div>
      );
    } else {
      return (
        <div className="flex items-center text-slate-400">
          <Minus className="w-3 h-3 mr-0.5" />
          {formatNumber(0)}
        </div>
      );
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 font-sans">
      {/* Top Navigation Bar */}
      <div className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-sm backdrop-blur-md bg-white/90">
        <div className="max-w-[1920px] mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center gap-4">

              {/* View Toggle */}
              <div className="flex bg-slate-100 p-1 rounded-lg">
                <button
                  onClick={() => setActiveView('option-chain')}
                  className={`flex items-center px-3 py-1.5 rounded-md text-sm font-medium transition-all duration-200 ${activeView === 'option-chain'
                    ? 'bg-white text-indigo-600 shadow-sm ring-1 ring-black/5'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
                    }`}
                >
                  <Search className="w-4 h-4 mr-2" />
                  Option Chain
                </button>
                <button
                  onClick={() => setActiveView('strategy-builder')}
                  className={`flex items-center px-3 py-1.5 rounded-md text-sm font-medium transition-all duration-200 ${activeView === 'strategy-builder'
                    ? 'bg-white text-indigo-600 shadow-sm ring-1 ring-black/5'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
                    }`}
                >
                  <BarChart3 className="w-4 h-4 mr-2" />
                  Strategy Builder
                </button>
              </div>
            </div >

            {/* Search Bar - Only visible in Option Chain view */}
            {activeView === 'option-chain' && (
              < div className="flex-1 max-w-lg mx-4" ref={searchRef} >
                <div className="relative group">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                    <Search className="h-4 w-4 text-slate-400 group-focus-within:text-indigo-500 transition-colors" />
                  </div>
                  <input
                    ref={inputRef}
                    type="text"
                    value={searchQuery}
                    onChange={(e) => handleSearchChange(e.target.value)}
                    onFocus={() => setShowSearchResults(true)}
                    placeholder="Search NIFTY, BANKNIFTY..."
                    className="block w-full pl-10 pr-10 py-2 border border-slate-200 rounded-lg leading-5 bg-slate-50 placeholder-slate-400 focus:outline-none focus:bg-white focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 transition-all duration-200 sm:text-sm"
                  />
                  {searchQuery && (
                    <button
                      onClick={clearSearch}
                      className="absolute inset-y-0 right-0 pr-3 flex items-center"
                    >
                      <X className="h-4 w-4 text-slate-400 hover:text-slate-600" />
                    </button>
                  )}

                  {/* Search Results Dropdown */}
                  {showSearchResults && searchResults.length > 0 && (
                    <div className="absolute z-50 w-full mt-2 bg-white border border-slate-200 rounded-xl shadow-xl max-h-80 overflow-auto ring-1 ring-black/5">
                      {searchLoading ? (
                        <div className="p-4 text-center text-slate-500">
                          <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-indigo-500 mx-auto mb-2"></div>
                          Searching...
                        </div>
                      ) : (
                        searchResults.map((instrument) => (
                          <div
                            key={instrument.security_id}
                            onClick={() => handleInstrumentSelect(instrument)}
                            className="px-4 py-3 hover:bg-slate-50 cursor-pointer border-b border-slate-100 last:border-b-0 transition-colors"
                          >
                            <div className="flex justify-between items-center">
                              <div>
                                <div className="flex items-center gap-2">
                                  <span className="font-semibold text-slate-900">
                                    {instrument.symbol_name}
                                  </span>
                                  {instrument.instrument_classification && (
                                    <span className="text-[10px] uppercase tracking-wider font-bold text-indigo-600 bg-indigo-50 px-1.5 py-0.5 rounded">
                                      {instrument.instrument_classification}
                                    </span>
                                  )}
                                </div>
                                <div className="text-xs text-slate-500 mt-0.5">
                                  {instrument.display_name}
                                </div>
                              </div>
                              <div className="text-right">
                                <div className="text-[10px] font-medium text-slate-500 bg-slate-100 px-1.5 py-0.5 rounded inline-block">
                                  {instrument.exchange_segment}
                                </div>
                              </div>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>
              </div >
            )}

            {/* Right Actions - Only visible in Option Chain view */}
            {activeView === 'option-chain' && (
              < div className="flex items-center gap-3" >
                {
                  expiryDates.length > 0 && (
                    <select
                      value={selectedExpiry}
                      onChange={(e) => setSelectedExpiry(e.target.value)}
                      className="block w-32 pl-3 pr-8 py-2 text-sm border-slate-200 focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm rounded-lg bg-slate-50"
                    >
                      {expiryDates.map((date) => (
                        <option key={date} value={date}>
                          {new Date(date).toLocaleDateString('en-IN', {
                            day: 'numeric',
                            month: 'short'
                          })}
                        </option>
                      ))}
                    </select>
                  )
                }

                {/* Indian Market Indicators */}
                <div className="flex items-center gap-2">
                </div>

                <button
                  onClick={() => {
                    if (selectedInstrument) {
                      // Trigger refresh
                      const current = selectedExpiry;
                      setSelectedExpiry('');
                      setTimeout(() => setSelectedExpiry(current), 10);
                    }
                  }}
                  className="p-2 text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
                  title="Refresh Data"
                >
                  <RefreshCw className={`w-5 h-5 ${loading ? 'animate-spin' : ''}`} />
                </button>
              </div >
            )}
          </div >
        </div >
      </div>

      {/* Error Alert */}
      {error && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 flex items-center gap-3 text-rose-700 animate-in fade-in slide-in-from-top-2">
            <div className="bg-rose-100 p-2 rounded-full">
              <X className="w-5 h-5 text-rose-600" />
            </div>
            <div>
              <p className="font-bold">Error loading data</p>
              <p className="text-sm text-rose-600">{error}</p>
            </div>
            <button
              onClick={() => setError(null)}
              className="ml-auto p-2 hover:bg-rose-100 rounded-lg transition-colors text-rose-500 hover:text-rose-700"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      <div className="max-w-[1920px] mx-auto px-4 sm:px-6 lg:px-8 py-4">
        {/* Selected Instrument Header */}
        {selectedInstrument && (
          <div className="mb-8">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div>
                <div className="flex items-baseline gap-3">
                  <h2 className="text-3xl font-bold text-slate-900 tracking-tight">
                    {selectedInstrument.symbol_name}
                  </h2>
                  <span className="text-2xl font-semibold text-slate-700">
                    {formatPrice((optionData as any)?.spot_price || 0)}
                  </span>
                  <span className={`text-sm font-medium px-2 py-0.5 rounded-full ${marketStatus === 'open'
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-slate-100 text-slate-700'
                    }`}>
                    {marketStatus === 'open' ? 'Live' : 'Close'}
                  </span>
                </div>
                <div className="flex items-center gap-4 mt-2 text-sm text-slate-500">
                  <span>{selectedInstrument.display_name}</span>
                  <span>•</span>
                  <span>{selectedInstrument.exchange_segment}</span>
                  {marketStatus && (
                    <>
                      <span>•</span>
                      <span className={`flex items-center gap-1.5 ${marketStatus === 'open' ? 'text-emerald-600' : 'text-rose-600'
                        }`}>
                        <span className="relative flex h-2 w-2">
                          <span className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${marketStatus === 'open' ? 'bg-emerald-400' : 'bg-rose-400'
                            }`}></span>
                          <span className={`relative inline-flex rounded-full h-2 w-2 ${marketStatus === 'open' ? 'bg-emerald-500' : 'bg-rose-500'
                            }`}></span>
                        </span>
                        Market {marketStatus === 'open' ? 'Open' : 'Closed'}
                      </span>
                    </>
                  )}
                </div>
              </div>

              {/* Quick Metrics */}
              {summary && (
                <div className="flex gap-6">
                  <div className="text-right">
                    <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">PCR</div>
                    <div className={`text-xl font-bold ${pcrRatio > 1 ? 'text-emerald-600' : pcrRatio < 0.7 ? 'text-rose-600' : 'text-slate-700'
                      }`}>
                      {pcrRatio.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">Max Pain</div>
                    <div className="text-xl font-bold text-slate-700">
                      {formatPrice(optionData?.metrics?.max_pain || 0, 0)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">Sentiment</div>
                    <div className={`text-xl font-bold capitalize ${marketSentiment === 'bullish' ? 'text-emerald-600' :
                      marketSentiment === 'bearish' ? 'text-rose-600' : 'text-amber-600'
                      }`}>
                      {marketSentiment}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {activeView === 'option-chain' ? (
          <>
            {/* Stats Cards */}
            {loading && !optionData ? (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm animate-pulse">
                    <div className="h-4 bg-slate-100 rounded w-1/2 mb-3"></div>
                    <div className="h-8 bg-slate-100 rounded w-3/4"></div>
                  </div>
                ))}
              </div>
            ) : summary && (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm hover:shadow-md transition-shadow">
                  <div className="flex justify-between items-start mb-2">
                    <div className="text-sm font-medium text-slate-500">Total Call OI</div>
                    <div className="p-1.5 bg-rose-50 rounded-lg">
                      <TrendingDown className="w-4 h-4 text-rose-600" />
                    </div>
                  </div>
                  <div className="text-2xl font-bold text-slate-900">{formatNumber(summary.total_call_oi)}</div>
                  <div className="mt-2 w-full bg-slate-100 rounded-full h-1.5">
                    <div
                      className="bg-rose-500 h-1.5 rounded-full"
                      style={{ width: `${summary.total_call_oi + summary.total_put_oi > 0 ? (summary.total_call_oi / (summary.total_call_oi + summary.total_put_oi)) * 100 : 0}%` }}
                    ></div>
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm hover:shadow-md transition-shadow">
                  <div className="flex justify-between items-start mb-2">
                    <div className="text-sm font-medium text-slate-500">Total Put OI</div>
                    <div className="p-1.5 bg-emerald-50 rounded-lg">
                      <TrendingUp className="w-4 h-4 text-emerald-600" />
                    </div>
                  </div>
                  <div className="text-2xl font-bold text-slate-900">{formatNumber(summary.total_put_oi)}</div>
                  <div className="mt-2 w-full bg-slate-100 rounded-full h-1.5">
                    <div
                      className="bg-emerald-500 h-1.5 rounded-full"
                      style={{ width: `${summary.total_call_oi + summary.total_put_oi > 0 ? (summary.total_put_oi / (summary.total_call_oi + summary.total_put_oi)) * 100 : 0}%` }}
                    ></div>
                  </div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm hover:shadow-md transition-shadow">
                  <div className="flex justify-between items-start mb-2">
                    <div className="text-sm font-medium text-slate-500">Total Volume</div>
                    <div className="p-1.5 bg-indigo-50 rounded-lg">
                      <Activity className="w-4 h-4 text-indigo-600" />
                    </div>
                  </div>
                  <div className="text-2xl font-bold text-slate-900">{formatNumber(summary.total_volume)}</div>
                  <div className="text-xs text-slate-500 mt-1">Across all strikes</div>
                </div>

                <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm hover:shadow-md transition-shadow">
                  <div className="flex justify-between items-start mb-2">
                    <div className="text-sm font-medium text-slate-500">System Status</div>
                    <div className="p-1.5 bg-amber-50 rounded-lg">
                      <Zap className="w-4 h-4 text-amber-600" />
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-1 rounded text-xs font-bold ${dataSource === 'enhanced' ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-100 text-slate-700'
                      }`}>
                      {dataSource === 'enhanced' ? 'ENHANCED' : 'BASIC'}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-2 font-mono">
                    Latency: {requestTime.toFixed(0)}ms
                  </div>
                </div>
              </div>
            )}

            {/* Option Chain Table */}
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              {loading ? (
                <div className="space-y-4 p-6">
                  {/* Skeleton for header row */}
                  <div className="flex items-center justify-between animate-pulse">
                    <div className="h-8 bg-slate-200 rounded w-1/4"></div>
                    <div className="h-6 bg-slate-200 rounded w-20"></div>
                  </div>
                  {/* Skeleton for table */}
                  <div className="space-y-2">
                    {[...Array(10)].map((_, i) => (
                      <div key={`skeleton-row-${i}`} className="flex gap-2 animate-pulse">
                        <div className="h-10 bg-slate-100 rounded flex-1"></div>
                        <div className="h-10 bg-slate-200 rounded w-16"></div>
                        <div className="h-10 bg-slate-100 rounded flex-1"></div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : optionData ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200">
                        <th colSpan={7} className="px-4 py-3 text-center text-xs font-bold text-emerald-700 uppercase tracking-wider border-r border-slate-200 bg-emerald-50/50">
                          CALLS
                        </th>
                        <th className="px-4 py-3 text-center text-xs font-bold text-slate-700 uppercase tracking-wider bg-slate-100">
                          STRIKE
                        </th>
                        <th colSpan={7} className="px-4 py-3 text-center text-xs font-bold text-rose-700 uppercase tracking-wider border-l border-slate-200 bg-rose-50/50">
                          PUTS
                        </th>
                      </tr>
                      <tr className="bg-slate-50 border-b border-slate-200 text-xs text-slate-500">
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">IV</th>
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">Delta</th>
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">Theta</th>
                        <th className="px-3 py-2 font-medium text-right w-[10%]">OI</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%]">CHG</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%]">VOL</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%] border-r border-slate-200">LTP</th>

                        <th className="px-3 py-2 font-medium text-center w-[8%] bg-slate-100">STRIKE</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%] border-l border-slate-200">LTP</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%]">VOL</th>
                        <th className="px-3 py-2 font-medium text-right w-[8%]">CHG</th>
                        <th className="px-3 py-2 font-medium text-right w-[10%]">OI</th>
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">Theta</th>
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">Delta</th>
                        <th className="px-3 py-2 font-medium text-right w-[5%] text-slate-400">IV</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {optionData.strikes.map((strike, index) => {
                        const currentSpot = (optionData as any)?.spot_price || 0;
                        const isCallITM = strike.strike < currentSpot;
                        const isPutITM = strike.strike > currentSpot;

                        // Spot price indicator logic
                        const prevStrike = optionData.strikes[index - 1]?.strike || 0;
                        const showSpotIndicator = currentSpot &&
                          currentSpot > prevStrike &&
                          currentSpot <= strike.strike;

                        return (
                          <React.Fragment key={strike.strike}>
                            {showSpotIndicator && (
                              <tr className="bg-indigo-50/50 border-y border-indigo-100">
                                <td colSpan={15} className="px-4 py-1.5 text-center">
                                  <div className="inline-flex items-center gap-2 px-3 py-0.5 rounded-full bg-indigo-100 text-indigo-700 text-xs font-bold border border-indigo-200 shadow-sm">
                                    <span className="w-2 h-2 rounded-full bg-indigo-500 animate-pulse"></span>
                                    Spot Price: {formatPrice((optionData as any)?.spot_price || 0)}
                                  </div>
                                </td>
                              </tr>
                            )}
                            <tr className="hover:bg-slate-50 transition-colors group/row">
                              {/* CALLS SIDE */}
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono border-l-4 ${isCallITM ? 'bg-yellow-50/40 border-l-yellow-400' : 'bg-white border-l-transparent'}`}>
                                {strike.call.iv ? strike.call.iv.toFixed(1) : '-'}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono ${isCallITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {strike.call.delta ? strike.call.delta.toFixed(2) : '-'}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono ${isCallITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {strike.call.theta ? strike.call.theta.toFixed(1) : '-'}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-600 ${isCallITM ? 'bg-yellow-50/40 border-l-yellow-400' : 'bg-white border-l-transparent'}`}>
                                {formatNumber(strike.call.oi)}
                              </td>
                              <td className={`px-3 py-2 text-right ${isCallITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {renderChangeIndicator(strike.call.price_change)}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-600 ${isCallITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {formatNumber(strike.call.volume)}
                              </td>
                              <td className={`px-3 py-2 text-right font-medium text-slate-900 border-r border-slate-200 relative ${isCallITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {formatPrice(strike.call.last_price)}
                                <div className="absolute inset-0 bg-white/95 hidden group-hover/row:flex items-center justify-center gap-1 z-10">
                                  <button
                                    onClick={(e) => { e.stopPropagation(); handleAddLeg(strike.strike, 'call', 'buy', strike.call.last_price); }}
                                    className="px-2 py-0.5 text-[10px] font-bold bg-emerald-100 text-emerald-700 rounded border border-emerald-200 hover:bg-emerald-200 transition-colors"
                                  >
                                    B
                                  </button>
                                  <button
                                    onClick={(e) => { e.stopPropagation(); handleAddLeg(strike.strike, 'call', 'sell', strike.call.last_price); }}
                                    className="px-2 py-0.5 text-[10px] font-bold bg-rose-100 text-rose-700 rounded border border-rose-200 hover:bg-rose-200 transition-colors"
                                  >
                                    S
                                  </button>
                                </div>
                              </td>

                              {/* STRIKE */}
                              <td className="px-3 py-2 text-center font-bold text-slate-800 bg-slate-100/50 border-x border-slate-200">
                                {strike.strike}
                              </td>

                              {/* PUTS SIDE */}
                              <td className={`px-3 py-2 text-right font-medium text-slate-900 border-l border-slate-200 relative ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {formatPrice(strike.put.last_price)}
                                <div className="absolute inset-0 bg-white/95 hidden group-hover/row:flex items-center justify-center gap-1 z-10">
                                  <button
                                    onClick={(e) => { e.stopPropagation(); handleAddLeg(strike.strike, 'put', 'buy', strike.put.last_price); }}
                                    className="px-2 py-0.5 text-[10px] font-bold bg-emerald-100 text-emerald-700 rounded border border-emerald-200 hover:bg-emerald-200 transition-colors"
                                  >
                                    B
                                  </button>
                                  <button
                                    onClick={(e) => { e.stopPropagation(); handleAddLeg(strike.strike, 'put', 'sell', strike.put.last_price); }}
                                    className="px-2 py-0.5 text-[10px] font-bold bg-rose-100 text-rose-700 rounded border border-rose-200 hover:bg-rose-200 transition-colors"
                                  >
                                    S
                                  </button>
                                </div>
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-600 ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {formatNumber(strike.put.volume)}
                              </td>
                              <td className={`px-3 py-2 text-right ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {renderChangeIndicator(strike.put.price_change)}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-600 ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {formatNumber(strike.put.oi)}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {strike.put.theta ? strike.put.theta.toFixed(1) : '-'}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono ${isPutITM ? 'bg-yellow-50/40' : 'bg-white'}`}>
                                {strike.put.delta ? strike.put.delta.toFixed(2) : '-'}
                              </td>
                              <td className={`px-3 py-2 text-right text-slate-500 text-xs font-mono border-r-4 ${isPutITM ? 'bg-yellow-50/40 border-r-yellow-400' : 'bg-white border-r-transparent'}`}>
                                {strike.put.iv ? strike.put.iv.toFixed(1) : '-'}
                              </td>
                            </tr>
                          </React.Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-12 text-center">
                  <p className="text-slate-500">No option chain data available</p>
                </div>
              )}
            </div>
          </>
        ) : (
          /* Strategy Builder View */
          <>
            <StrategyBuilder
              currentPrice={(optionData as any)?.spot_price || atmStrike || 100}
              availableStrikes={availableStrikes}
              optionData={{
                ...optionData,
                expiries: expiryDates // Add expiries array
              }}
              externalLegs={strategyLegs}
              onLegsChange={setStrategyLegs}
              onExecute={handleExecuteStrategy}
              isExecuting={false} // Modal handles execution state now
              onStrategySummaryChange={setExecutionSummary}
              onExpiryChange={(newExpiry) => {
                // Change the global expiry which will trigger data refetch
                setSelectedExpiry(newExpiry);
              }}
              lotSize={(() => {
                // Lot size lookup based on symbol
                const symbol = selectedInstrument?.symbol_name?.toUpperCase() || '';
                const lotSizeMap: Record<string, number> = {
                  'NIFTY': 25,
                  'BANKNIFTY': 15,
                  'FINNIFTY': 25,
                  'MIDCPNIFTY': 50,
                  'SENSEX': 10,
                  'BANKEX': 15
                };
                return lotSizeMap[symbol] || 1; // Default to 1 for stocks/unknown
              })()}
            />
          </>
        )}
      </div>

      <StrategyExecutionModal
        isOpen={showExecutionModal}
        onClose={() => setShowExecutionModal(false)}
        strategyLegs={strategyLegs}
        strategySummary={executionSummary}
        selectedInstrument={selectedInstrument}
        selectedExpiry={selectedExpiry}
      />

    </div >
  );
};

export default OptionChainWithSearch;
