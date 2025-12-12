import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router";
import { instrumentsAPI, watchlistAPI } from "../services/api";
import { marketAPI } from "../services/marketAPI";
import { showSuccessToast, showErrorToast, showInfoToast } from "../utils/toastManager";
import StockChart from "../components/charts/StockChart";

interface InstrumentDetails {
  id: number;
  symbol: string;
  name: string;
  exchange: string;
  segment: string;
  security_id: number;
  lot_size: number;
  tick_size: number;
  isin: string;
  underlying_symbol: string; // Required for trading operations
  description?: string;
}

interface RealTimeData {
  last_price: number;
  average_price: number;
  buy_quantity: number;
  sell_quantity: number;
  volume: number;
  lower_circuit_limit: number;
  upper_circuit_limit: number;
  net_change: number;
  change: number;
  change_percent: number;
  direction: string;
  ohlc: {
    open: number;
    high: number;
    low: number;
    close: number;
  };
  oi: number;
  oi_day_high: number;
  oi_day_low: number;
  depth: {
    buy: Array<{ price: number; quantity: number; orders: number }>;
    sell: Array<{ price: number; quantity: number; orders: number }>;
  };
  last_trade_time: string;
  timestamp: string;
  // Add missing fields
  '52_week_high': number;
  '52_week_low': number;
  last_quantity: number;
}

const InstrumentDetails: React.FC = () => {
  const { symbol } = useParams<{ symbol: string }>();
  const navigate = useNavigate();
  const [instrument, setInstrument] = useState<InstrumentDetails | null>(null);
  const [realTimeData, setRealTimeData] = useState<RealTimeData | null>(null);
  const [loading, setLoading] = useState(true);
  const [realTimeLoading, setRealTimeLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [realTimeError, setRealTimeError] = useState<string | null>(null);
  const [addingToWatchlist, setAddingToWatchlist] = useState(false);

  // Chart modal state
  const [chartModal, setChartModal] = useState<{
    isOpen: boolean;
    stock: { symbol: string; name: string; price: number } | null;
    chartData: Array<{ timestamp: string; price: number; volume?: number }>;
  }>({
    isOpen: false,
    stock: null,
    chartData: [],
  });

  useEffect(() => {
    console.log('🚀 useEffect triggered for symbol:', symbol);

    const fetchInstrumentDetails = async () => {
      if (!symbol) {
        console.log('❌ No symbol provided');
        setError("No symbol provided");
        setLoading(false);
        return;
      }

      console.log('🔄 Starting fetchInstrumentDetails for:', symbol);
      try {
        setLoading(true);

        // First try to get by symbol (if it's already a symbol)
        let response = await instrumentsAPI.getBySymbol(symbol);
        console.log('📊 Instrument details response (by symbol):', response);

        // If not found, try searching by company name
        if (!response.data) {
          response = await instrumentsAPI.publicSearch(symbol, 1);
          console.log('📊 Instrument search response:', response);
          if (response.data && response.data.length > 0) {
            response.data = response.data[0]; // Take first result
          }
        }

        if (response.data) {
          console.log('✅ Instrument data loaded:', response.data);
          setInstrument(response.data);
          setError(null);
        } else {
          console.log('❌ Instrument not found in response');
          setError("Instrument not found");
        }
      } catch (err) {
        console.error("❌ Error fetching instrument details:", err);
        setError("Failed to load instrument details");
      } finally {
        setLoading(false);
      }
    };

    fetchInstrumentDetails();
  }, [symbol]);

  // Separate useEffect to fetch real-time data when instrument is set
  useEffect(() => {
    if (instrument) {
      console.log('🔄 Instrument changed, fetching real-time data for:', instrument.symbol);
      fetchRealTimeData(instrument);
    }
  }, [instrument]);

  const fetchRealTimeData = async (instrument: InstrumentDetails) => {
    if (!instrument.underlying_symbol) {
      console.error('❌ No underlying symbol available for market data');
      setRealTimeError('Trading symbol not available for this instrument');
      return;
    }

    console.log('🔄 Fetching real-time data for:', instrument.symbol);

    try {
      setRealTimeLoading(true);
      setRealTimeError(null);

      // Try to get stock quote data
      console.log('📡 Calling marketAPI.getStockQuote for:', instrument.underlying_symbol);
      const quoteResponse = await marketAPI.getStockQuote(instrument.underlying_symbol);
      console.log('📊 Quote API response:', quoteResponse);

      if (quoteResponse.data) {
        console.log('✅ Quote data received:', quoteResponse.data);
        console.log('🔍 Data structure analysis:');
        console.log('   - currentPrice:', quoteResponse.data.currentPrice);
        console.log('   - changePercent:', quoteResponse.data.changePercent);
        console.log('   - All keys:', Object.keys(quoteResponse.data));

        // Check if we're getting zero data (backend issue)
        if (quoteResponse.data.currentPrice === 0 && quoteResponse.data.changePercent === 0) {
          console.warn('⚠️ Backend is returning zero data - MarketService may not be initialized');
        }

        // Map the response data to match our RealTimeData interface
        const mappedData = {
          ...quoteResponse.data,
          last_price: quoteResponse.data.currentPrice || quoteResponse.data.last_price || 0,
          change: quoteResponse.data.change || 0,
          change_percent: quoteResponse.data.changePercent || quoteResponse.data.change_percent || 0,
          average_price: quoteResponse.data.averagePrice || quoteResponse.data.average_price || 0,
          buy_quantity: quoteResponse.data.buyQuantity || quoteResponse.data.buy_quantity || 0,
          sell_quantity: quoteResponse.data.sellQuantity || quoteResponse.data.sell_quantity || 0,
          volume: quoteResponse.data.volume || 0,
          lower_circuit_limit: quoteResponse.data.lowerCircuitLimit || quoteResponse.data.lower_circuit_limit || 0,
          upper_circuit_limit: quoteResponse.data.upperCircuitLimit || quoteResponse.data.upper_circuit_limit || 0,
          net_change: quoteResponse.data.netChange || quoteResponse.data.net_change || 0,
          direction: quoteResponse.data.direction || 'same',
          ohlc: quoteResponse.data.ohlc || { open: 0, high: 0, low: 0, close: 0 },
          oi: quoteResponse.data.oi || 0,
          oi_day_high: quoteResponse.data.oiDayHigh || quoteResponse.data.oi_day_high || 0,
          oi_day_low: quoteResponse.data.oiDayLow || quoteResponse.data.oi_day_low || 0,
          depth: quoteResponse.data.depth || { buy: [], sell: [] },
          last_trade_time: quoteResponse.data.lastTradeTime || quoteResponse.data.last_trade_time || '',
          timestamp: quoteResponse.data.timestamp || '',
          // Add 52-week fields
          '52_week_high': quoteResponse.data['52_week_high'] || quoteResponse.data['52_week_high'] || 0,
          '52_week_low': quoteResponse.data['52_week_low'] || quoteResponse.data['52_week_low'] || 0,
          last_quantity: quoteResponse.data.lastQuantity || quoteResponse.data.last_quantity || 0,
        };
        setRealTimeData(mappedData);
      } else {
        console.log('⚠️ No quote data from primary API, trying fallback...');
        // Fallback - try direct API call
        try {
          const fallbackUrl = `/api/v1/market/stocks/${encodeURIComponent(instrument.underlying_symbol)}/quote`;
          console.log('🔄 Trying fallback API:', fallbackUrl);
          const altResponse = await fetch(fallbackUrl);
          console.log('📊 Fallback API response:', altResponse);

          if (altResponse.ok) {
            const data = await altResponse.json();
            console.log('✅ Fallback data received:', data);
            // Map the response data to match our RealTimeData interface
            const mappedData = {
              ...data,
              last_price: data.currentPrice || data.last_price || 0,
              change: data.change || 0,
              change_percent: data.changePercent || data.change_percent || 0,
              average_price: data.averagePrice || data.average_price || 0,
              buy_quantity: data.buyQuantity || data.buy_quantity || 0,
              sell_quantity: data.sellQuantity || data.sell_quantity || 0,
              volume: data.volume || 0,
              lower_circuit_limit: data.lowerCircuitLimit || data.lower_circuit_limit || 0,
              upper_circuit_limit: data.upperCircuitLimit || data.upper_circuit_limit || 0,
              net_change: data.netChange || data.net_change || 0,
              direction: data.direction || 'same',
              ohlc: data.ohlc || { open: 0, high: 0, low: 0, close: 0 },
              oi: data.oi || 0,
              oi_day_high: data.oiDayHigh || data.oi_day_high || 0,
              oi_day_low: data.oiDayLow || data.oi_day_low || 0,
              depth: data.depth || { buy: [], sell: [] },
              last_trade_time: data.lastTradeTime || data.last_trade_time || '',
              timestamp: data.timestamp || '',
              '52_week_high': data['52_week_high'] || 0,
              '52_week_low': data['52_week_low'] || 0,
              last_quantity: data.lastQuantity || data.last_quantity || 0,
            };
            setRealTimeData(mappedData);
          } else {
            console.log('❌ Fallback API failed with status:', altResponse.status);
            throw new Error('Quote API failed');
          }
        } catch (altError) {
          console.error('❌ Fallback quote API also failed:', altError);
          // Don't set fallback data - let the error state handle it
          setRealTimeError('Failed to fetch real-time data');
        }
      }
    } catch (error) {
      console.error('❌ Error fetching real-time data:', error);
      setRealTimeError('Failed to fetch real-time data');
      // Don't set fallback data - let the error state handle it
    } finally {
      setRealTimeLoading(false);
    }
  };

  const handleGoBack = () => {
    navigate(-1);
  };

  const handleRefreshData = () => {
    if (instrument) {
      fetchRealTimeData(instrument);
    }
  };

  const handleAddToWatchlist = async () => {
    if (!instrument) return;

    try {
      setAddingToWatchlist(true);

      // Directly add to the user's watchlist (backend handles single watchlist per user)
      await watchlistAPI.add(instrument.symbol);
      showSuccessToast(`Added ${instrument.symbol} to Watchlist`);

    } catch (err: any) {
      console.error("Error adding to watchlist:", err);
      // Check if it's an "already exists" error (400)
      if (err.response?.status === 400 && err.response?.data?.message?.includes('already')) {
        showInfoToast(`${instrument.symbol} is already in your watchlist`);
      } else {
        const message = err.response?.data?.message || "Failed to add to watchlist";
        showErrorToast(message);
      }
    } finally {
      setAddingToWatchlist(false);
    }
  };

  const formatPrice = (price: number | undefined | null) => {
    if (price === undefined || price === null || isNaN(price)) {
      return '0.00';
    }
    return price.toLocaleString('en-IN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
  };

  const formatNumber = (num: number) => {
    if (num >= 10000000) return `${(num / 10000000).toFixed(2)}Cr`;
    if (num >= 100000) return `${(num / 100000).toFixed(2)}L`;
    if (num >= 1000) return `${(num / 1000).toFixed(2)}K`;
    return num.toLocaleString('en-IN');
  };

  // Fetch real historical chart data
  const fetchHistoricalData = async (symbol: string) => {
    try {
      console.log('🔄 Fetching historical data for:', symbol);
      const response = await marketAPI.getHistoricalData(symbol, '30d');
      console.log('📊 Historical data response:', response);

      if (response.data && Array.isArray(response.data.data)) {
        console.log('✅ Using new chart API format');
        // New format: {data: [{timestamp, price, volume, open, high, low}]}
        return response.data.data.map((item: any) => ({
          timestamp: item.timestamp,
          price: item.price,
          volume: item.volume || 0,
        }));
      } else if (response.data && Array.isArray(response.data)) {
        console.log('🔄 Using fallback format');
        // Fallback format: [{date, close, volume}]
        return response.data.map((item: any) => ({
          timestamp: item.date,
          price: item.close,
          volume: item.volume || 0,
        }));
      }
    } catch (error) {
      console.error('❌ Error fetching historical data:', error);
      // Try alternative endpoint with correct path
      try {
        console.log('🔄 Trying alternative endpoint...');
        const altResponse = await fetch(`/api/v1/market/stocks/${encodeURIComponent(symbol)}/historical?days=30`);
        if (altResponse.ok) {
          const data = await altResponse.json();
          return data.map((item: any) => ({
            timestamp: item.date,
            price: item.close,
            volume: item.volume || 0,
          }));
        }
      } catch (altError) {
        console.error('❌ Alternative endpoint also failed:', altError);
      }
    }
    return [];
  };

  // Open chart modal for the current instrument
  const openChartModal = async () => {
    if (!instrument || !instrument.underlying_symbol) {
      showErrorToast('Trading symbol not available for this instrument');
      return;
    }

    console.log('Fetching historical data for instrument:', instrument.underlying_symbol);
    const chartData = await fetchHistoricalData(instrument.underlying_symbol);
    console.log('Historical data received:', chartData.length, 'points');

    if (chartData.length === 0) {
      showErrorToast('No historical data available for this instrument');
      return;
    }

    setChartModal({
      isOpen: true,
      stock: {
        symbol: instrument.underlying_symbol,
        name: instrument.name,
        price: chartData[chartData.length - 1]?.price || 0,
      },
      chartData,
    });
    console.log('Chart modal state updated with real data');
  };

  // Close chart modal
  const closeChartModal = () => {
    setChartModal({
      isOpen: false,
      stock: null,
      chartData: [],
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-gray-300 border-t-brand-500 mx-auto mb-4"></div>
          <p className="text-gray-600 dark:text-gray-400">Loading instrument details...</p>
        </div>
      </div>
    );
  }

  // Calculate change and percentage with fallback logic
  let change = realTimeData?.change || 0;
  let changePercent = realTimeData?.change_percent || 0;
  let direction = realTimeData?.direction || 'same';

  // Always calculate direction based on change value
  if (change > 0) direction = 'up';
  else if (change < 0) direction = 'down';
  else direction = 'same';

  // If backend returns 0 or invalid for change_percent, try to calculate from OHLC
  if (realTimeData && (changePercent === 0 || isNaN(changePercent))) {
    const lastPrice = realTimeData.last_price || 0;
    const netChange = realTimeData.net_change || 0;

    // Priority 1: Calculate from net_change if available
    if (netChange !== 0) {
      change = netChange;
      const previousClose = lastPrice - netChange;
      changePercent = previousClose !== 0 ? (netChange / previousClose) * 100 : 0;
    }
    // Priority 2: Calculate from OHLC (fallback)
    else if (realTimeData.ohlc) {
      const closePrice = realTimeData.ohlc.close || 0;
      const openPrice = realTimeData.ohlc.open || 0;

      // If Close is different from Last Price, use Close (Standard)
      if (closePrice > 0 && lastPrice !== closePrice) {
        change = lastPrice - closePrice;
        changePercent = (change / closePrice) * 100;
      }
      // If Close equals Last Price (e.g. market closed), use Open (Intraday Change)
      else if (openPrice > 0) {
        change = lastPrice - openPrice;
        changePercent = (change / openPrice) * 100;
      }
    }

    // Update direction based on calculated change
    if (change > 0) direction = 'up';
    else if (change < 0) direction = 'down';
    else direction = 'same';
  }

  // If no realTimeData, show loading or error state
  if (!realTimeData) {
    change = 0;
    changePercent = 0;
    direction = 'same';
  }

  if (error || !instrument) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <div className="mb-6">
            <svg
              className="h-16 w-16 text-gray-400 mx-auto"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
              />
            </svg>
          </div>
          <h2 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
            {error || "Instrument Not Found"}
          </h2>
          <p className="text-gray-600 dark:text-gray-400 mb-6">
            The instrument you're looking for doesn't exist or couldn't be loaded.
          </p>
          <button
            onClick={handleGoBack}
            className="px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 transition-colors"
          >
            Go Back
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <div className="max-w-6xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="mb-8">
          <button
            onClick={handleGoBack}
            className="mb-4 flex items-center text-gray-600 hover:text-gray-900 dark:text-gray-400 dark:hover:text-white transition-colors"
          >
            <svg
              className="h-5 w-5 mr-2"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M15 19l-7-7 7-7"
              />
            </svg>
            Back to Search
          </button>

          <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6">
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <h1 className="text-3xl font-bold text-gray-900 dark:text-white mb-2">
                  {instrument.symbol}
                </h1>
                <h2 className="text-xl text-gray-600 dark:text-gray-400 mb-4">
                  {instrument.name}
                </h2>
                <div className="flex flex-wrap gap-2">
                  <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-blue-100 text-blue-800 dark:bg-blue-900/20 dark:text-blue-100">
                    {instrument.exchange}
                  </span>
                  <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-green-100 text-green-800 dark:bg-green-900/20 dark:text-green-100">
                    {instrument.segment}
                  </span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center space-x-2 ml-4">
                <button
                  onClick={() => window.location.href = `/place-order/${instrument?.underlying_symbol}?side=BUY`}
                  className="p-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors group"
                  title="Buy"
                  disabled={!instrument?.underlying_symbol}
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                  </svg>
                </button>
                <button
                  onClick={() => window.location.href = `/place-order/${instrument?.underlying_symbol}?side=SELL`}
                  className="p-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors group"
                  title="Sell"
                  disabled={!instrument?.underlying_symbol}
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6" />
                  </svg>
                </button>
                <button
                  onClick={handleAddToWatchlist}
                  disabled={addingToWatchlist}
                  className="p-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed group"
                  title="Add to Watchlist"
                >
                  {addingToWatchlist ? (
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                  ) : (
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z" />
                    </svg>
                  )}
                </button>
                <button
                  onClick={openChartModal}
                  className="p-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors group"
                  title="View Chart"
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                  </svg>
                </button>
              </div>

              {/* Real-time Price Display */}
              {realTimeData ? (
                <div className="text-right">
                  <div className="text-3xl font-bold text-gray-900 dark:text-white">
                    {formatPrice(realTimeData.last_price)}
                  </div>
                  <div className={`flex items-center justify-end mt-1 ${direction === 'up' ? 'text-green-600' :
                    direction === 'down' ? 'text-red-600' : 'text-gray-600'
                    }`}>
                    <svg
                      className={`h-4 w-4 mr-1 ${direction === 'up' ? 'rotate-0' :
                        direction === 'down' ? 'rotate-180' : ''
                        }`}
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M7 11l5-5m0 0l5 5m-5-5v12"
                      />
                    </svg>
                    <span className="font-medium">
                      {change >= 0 ? '+' : ''}{formatPrice(Math.abs(change))} ({changePercent.toFixed(2)}%)
                    </span>
                  </div>
                  <button
                    onClick={handleRefreshData}
                    className="mt-2 text-sm text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200"
                  >
                    Refresh
                  </button>
                </div>
              ) : realTimeLoading ? (
                <div className="text-right">
                  <div className="h-8 w-32 animate-pulse bg-gray-200 dark:bg-gray-700 rounded mb-2"></div>
                  <div className="h-4 w-24 animate-pulse bg-gray-200 dark:bg-gray-700 rounded"></div>
                </div>
              ) : (
                <div className="text-right">
                  <div className="text-gray-500 dark:text-gray-400">
                    {realTimeError || "Real-time data unavailable"}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Basic Information */}
          <div className="lg:col-span-1">
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                Basic Information
              </h3>
              <dl className="space-y-3">
                <div>
                  <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">Symbol</dt>
                  <dd className="text-sm text-gray-900 dark:text-white">{instrument.symbol}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">Name</dt>
                  <dd className="text-sm text-gray-900 dark:text-white">{instrument.name}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">Exchange</dt>
                  <dd className="text-sm text-gray-900 dark:text-white">{instrument.exchange}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">Segment</dt>
                  <dd className="text-sm text-gray-900 dark:text-white">{instrument.segment}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">Security ID</dt>
                  <dd className="text-sm text-gray-900 dark:text-white">{instrument.security_id}</dd>
                </div>
                {instrument.isin && (
                  <div>
                    <dt className="text-sm font-medium text-gray-500 dark:text-gray-400">ISIN</dt>
                    <dd className="text-sm text-gray-900 dark:text-white font-mono">{instrument.isin}</dd>
                  </div>
                )}
              </dl>
            </div>
          </div>

          {/* Real-time Market Data */}
          <div className="lg:col-span-2">
            <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6">
              <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
                Real-time Market Data
              </h3>

              {realTimeData ? (
                <div className="space-y-6">
                  {/* Key Metrics */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Price Information</h4>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Last Price</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.last_price)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Average Price</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.average_price)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Volume</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatNumber(realTimeData.volume)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Open Interest</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatNumber(realTimeData.oi)}
                          </dd>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* OHLC */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">OHLC</h4>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Open</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.ohlc.open)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">High</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.ohlc.high)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Low</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.ohlc.low)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Close</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatPrice(realTimeData.ohlc.close)}
                          </dd>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Circuit Limits */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Circuit Limits</h4>
                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Lower Circuit</dt>
                          <dd className="text-sm font-medium text-red-600 dark:text-red-400">
                            {formatPrice(realTimeData.lower_circuit_limit)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Upper Circuit</dt>
                          <dd className="text-sm font-medium text-green-600 dark:text-green-400">
                            {formatPrice(realTimeData.upper_circuit_limit)}
                          </dd>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Market Depth */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Market Depth</h4>
                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Buy Quantity</dt>
                          <dd className="text-sm font-medium text-green-600 dark:text-green-400">
                            {formatNumber(realTimeData.buy_quantity)}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Sell Quantity</dt>
                          <dd className="text-sm font-medium text-red-600 dark:text-red-400">
                            {formatNumber(realTimeData.sell_quantity)}
                          </dd>
                        </div>
                      </div>

                      {/* Order Book */}
                      {realTimeData.depth && (realTimeData.depth.buy?.length > 0 || realTimeData.depth.sell?.length > 0) && (
                        <div className="mt-4">
                          <h5 className="text-xs font-medium text-gray-600 dark:text-gray-400 mb-2">Order Book</h5>
                          <div className="grid grid-cols-2 gap-4">
                            <div>
                              <dt className="text-xs text-gray-500 dark:text-gray-400 mb-1">Buy Orders</dt>
                              {realTimeData.depth.buy.slice(0, 3).map((order, index) => (
                                <div key={`buy-${index}`} className="flex justify-between text-xs text-green-600 dark:text-green-400">
                                  <span>{formatPrice(order.price)}</span>
                                  <span>{formatNumber(order.quantity)}</span>
                                </div>
                              ))}
                            </div>
                            <div>
                              <dt className="text-xs text-gray-500 dark:text-gray-400 mb-1">Sell Orders</dt>
                              {realTimeData.depth.sell.slice(0, 3).map((order, index) => (
                                <div key={`sell-${index}`} className="flex justify-between text-xs text-red-600 dark:text-red-400">
                                  <span>{formatPrice(order.price)}</span>
                                  <span>{formatNumber(order.quantity)}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Trading Information */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">Trading Information</h4>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Last Trade Time</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {realTimeData.last_trade_time || 'N/A'}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">Last Trade Quantity</dt>
                          <dd className="text-sm font-medium text-gray-900 dark:text-white">
                            {formatNumber(realTimeData.last_quantity)}
                          </dd>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* 52-Week Range */}
                  {realTimeData && (
                    <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
                      <h4 className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-3">52-Week Range</h4>
                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">52-Week High</dt>
                          <dd className="text-sm font-medium text-green-600 dark:text-green-400">
                            {formatPrice(realTimeData['52_week_high'])}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-xs text-gray-500 dark:text-gray-400">52-Week Low</dt>
                          <dd className="text-sm font-medium text-red-600 dark:text-red-400">
                            {formatPrice(realTimeData['52_week_low'])}
                          </dd>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ) : realTimeLoading ? (
                <div className="space-y-4">
                  <div className="h-4 w-32 animate-pulse bg-gray-200 dark:bg-gray-700 rounded"></div>
                  <div className="h-4 w-48 animate-pulse bg-gray-200 dark:bg-gray-700 rounded"></div>
                  <div className="h-4 w-40 animate-pulse bg-gray-200 dark:bg-gray-700 rounded"></div>
                </div>
              ) : (
                <div className="text-gray-500 dark:text-gray-400">
                  {realTimeError || "Real-time market data is currently unavailable"}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Chart Modal */}
      {chartModal.isOpen && chartModal.stock && (
        <>
          {console.log('Rendering chart modal for:', chartModal.stock.symbol)}
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
            <div className="bg-white dark:bg-gray-800 rounded-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto">
              <div className="p-6 border-b border-gray-200 dark:border-gray-700">
                <div className="flex items-center justify-between">
                  <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                    {chartModal.stock.symbol} - {chartModal.stock.name}
                  </h2>
                  <button
                    onClick={closeChartModal}
                    className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
                  >
                    <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
              </div>
              <div className="p-6">
                <StockChart
                  symbol={chartModal.stock.symbol}
                  name={chartModal.stock.name}
                  data={chartModal.chartData}
                  type="line"
                  height={400}
                  showVolume={true}
                />
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};

export default InstrumentDetails;
